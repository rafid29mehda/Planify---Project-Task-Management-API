import uuid
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserUpdate, UserPasswordChange

logger = logging.getLogger("taskflow.user")


class UserService:
    def __init__(self, db: AsyncSession):
        self.repo = UserRepository(db)

    async def get_user(self, user_id: uuid.UUID) -> User:
        user = await self.repo.get(user_id)
        if not user:
            raise NotFoundError("User not found")
        return user

    async def update_profile(self, user: User, data: UserUpdate) -> User:
        update_data = data.model_dump(exclude_unset=True)
        return await self.repo.update(user, **update_data)

    async def change_password(self, user: User, data: UserPasswordChange) -> User:
        if not verify_password(data.current_password, user.hashed_password):
            raise ForbiddenError("Current password is incorrect")
        return await self.repo.update(user, hashed_password=hash_password(data.new_password))
