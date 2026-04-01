from typing import Annotated
from fastapi import Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.client import CacheClient, get_redis_pool
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_token, ACCESS_TOKEN_TYPE
from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository

security = HTTPBearer(auto_error=False)


async def get_cache() -> CacheClient:
    return CacheClient(get_redis_pool())


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: AsyncSession = Depends(get_db),
    cache: CacheClient = Depends(get_cache),
) -> User:
    if credentials is None:
        raise UnauthorizedError("Authentication required")

    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise UnauthorizedError("Invalid or expired token")

    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise UnauthorizedError("Invalid token type")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token payload")

    import uuid as _uuid
    try:
        user_uuid = _uuid.UUID(user_id)
    except (ValueError, AttributeError):
        raise UnauthorizedError("Invalid token payload")

    user_repo = UserRepository(db)
    user = await user_repo.get(user_uuid)
    if not user or not user.is_active:
        raise UnauthorizedError("User not found or inactive")

    return user


def get_connection_manager(request: Request):
    return request.app.state.connection_manager


CurrentUser = Annotated[User, Depends(get_current_user)]
DB = Annotated[AsyncSession, Depends(get_db)]
Cache = Annotated[CacheClient, Depends(get_cache)]
