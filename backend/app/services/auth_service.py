import logging
from datetime import timedelta

from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.client import CacheClient
from app.cache.keys import refresh_token_blacklist_key
from app.config import settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
    REFRESH_TOKEN_TYPE,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import AuthResponse, AccessTokenResponse
from app.schemas.user import UserCreate, UserResponse

logger = logging.getLogger("taskflow.auth")


class AuthService:
    def __init__(self, db: AsyncSession, cache: CacheClient):
        self.repo = UserRepository(db)
        self.cache = cache

    async def register(self, data: UserCreate) -> AuthResponse:
        if await self.repo.email_exists(data.email):
            raise ConflictError("An account with this email already exists")
        if await self.repo.username_exists(data.username):
            raise ConflictError("This username is already taken")

        user = await self.repo.create(
            email=data.email,
            username=data.username,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
        )
        logger.info(f"New user registered: {user.email}")

        access_token = create_access_token(str(user.id))
        refresh_token = create_refresh_token(str(user.id))
        return AuthResponse(
            user=UserResponse.model_validate(user),
            access_token=access_token,
            refresh_token=refresh_token,
        )

    async def login(self, email: str, password: str) -> AuthResponse:
        user = await self.repo.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password")
        if not user.is_active:
            raise UnauthorizedError("Account is disabled")

        access_token = create_access_token(str(user.id))
        refresh_token = create_refresh_token(str(user.id))
        return AuthResponse(
            user=UserResponse.model_validate(user),
            access_token=access_token,
            refresh_token=refresh_token,
        )

    async def refresh(self, refresh_token: str) -> AccessTokenResponse:
        try:
            payload = decode_token(refresh_token)
        except JWTError:
            raise UnauthorizedError("Invalid or expired refresh token")

        if payload.get("type") != REFRESH_TOKEN_TYPE:
            raise UnauthorizedError("Invalid token type")

        jti = payload["jti"]
        if await self.cache.exists(refresh_token_blacklist_key(jti)):
            raise UnauthorizedError("Refresh token has been revoked")

        user_id = payload["sub"]
        return AccessTokenResponse(access_token=create_access_token(user_id))

    async def logout(self, refresh_token: str) -> None:
        try:
            payload = decode_token(refresh_token)
            jti = payload["jti"]
            ttl = settings.refresh_token_expire_days * 86400
            await self.cache.setex(refresh_token_blacklist_key(jti), "revoked", ttl)
        except JWTError:
            pass  # Already invalid, nothing to blacklist

    async def get_current_user(self, user_id: str) -> User:
        from app.core.exceptions import NotFoundError
        user = await self.repo.get(user_id)  # type: ignore[arg-type]
        if not user or not user.is_active:
            raise UnauthorizedError("User not found or inactive")
        return user
