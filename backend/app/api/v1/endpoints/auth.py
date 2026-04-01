from fastapi import APIRouter, Depends
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.cache.client import CacheClient
from app.dependencies import CurrentUser, DB, Cache
from app.schemas.auth import AuthResponse, LoginRequest, RefreshRequest, AccessTokenResponse
from app.schemas.common import MessageResponse
from app.schemas.user import UserCreate, UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])
limiter = Limiter(key_func=get_remote_address)


@router.post("/register", response_model=AuthResponse, status_code=201)
async def register(data: UserCreate, db: DB, cache: Cache):
    """Register a new user account and receive JWT tokens."""
    service = AuthService(db, cache)
    return await service.register(data)


@router.post("/login", response_model=AuthResponse)
async def login(data: LoginRequest, db: DB, cache: Cache):
    """Authenticate with email and password. Returns access + refresh tokens."""
    service = AuthService(db, cache)
    return await service.login(data.email, data.password)


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh_token(data: RefreshRequest, db: DB, cache: Cache):
    """Exchange a valid refresh token for a new access token."""
    service = AuthService(db, cache)
    return await service.refresh(data.refresh_token)


@router.post("/logout", response_model=MessageResponse)
async def logout(data: RefreshRequest, db: DB, cache: Cache, current_user: CurrentUser):
    """Invalidate the refresh token (logout)."""
    service = AuthService(db, cache)
    await service.logout(data.refresh_token)
    return MessageResponse(message="Successfully logged out")


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: CurrentUser):
    """Return the currently authenticated user."""
    return current_user
