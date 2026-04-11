import uuid
import pytest
import pytest_asyncio
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from unittest.mock import AsyncMock, MagicMock

from app.main import app
from app.db.base import Base
from app.db.session import get_db
from app.dependencies import get_cache
from app.cache.client import CacheClient

# Always use SQLite for tests — no external DB required
TEST_DB_URL = "sqlite+aiosqlite:///./test_taskflow.db"

test_engine = create_async_engine(TEST_DB_URL, echo=False, connect_args={"check_same_thread": False})
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="session")
async def setup_test_db():
    """Create all tables before tests, drop them after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest_asyncio.fixture
async def db_session(setup_test_db) -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean DB session per test (rolled back after each test)."""
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


@pytest.fixture
def mock_cache() -> CacheClient:
    cache = MagicMock(spec=CacheClient)
    cache.get = AsyncMock(return_value=None)
    cache.set = AsyncMock()
    cache.delete = AsyncMock()
    cache.exists = AsyncMock(return_value=False)
    cache.setex = AsyncMock()
    return cache


@pytest_asyncio.fixture
async def client(db_session: AsyncSession, mock_cache: CacheClient) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    async def override_get_cache():
        return mock_cache

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache
    app.state.connection_manager = MagicMock()
    app.state.connection_manager.broadcast_to_project = AsyncMock()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


# ── Helper factories ──────────────────────────────────────────────────────────

async def create_test_user(db: AsyncSession, email: str = None, username: str = None):
    from app.core.security import hash_password
    from app.models.user import User

    email = email or f"user_{uuid.uuid4().hex[:8]}@test.com"
    username = username or f"user_{uuid.uuid4().hex[:8]}"
    user = User(
        email=email,
        username=username,
        hashed_password=hash_password("password123"),
        full_name="Test User",
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def get_auth_headers(client: AsyncClient, email: str, password: str = "password123") -> dict:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
