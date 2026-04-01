import uuid
from fastapi import APIRouter

from app.dependencies import CurrentUser, DB
from app.schemas.user import UserResponse, UserPublicResponse, UserUpdate, UserPasswordChange
from app.schemas.common import MessageResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
async def get_my_profile(current_user: CurrentUser):
    """Get the current user's full profile."""
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_my_profile(data: UserUpdate, db: DB, current_user: CurrentUser):
    """Update the current user's profile (full_name, avatar_url)."""
    service = UserService(db)
    return await service.update_profile(current_user, data)


@router.patch("/me/password", response_model=MessageResponse)
async def change_password(data: UserPasswordChange, db: DB, current_user: CurrentUser):
    """Change the current user's password."""
    service = UserService(db)
    await service.change_password(current_user, data)
    return MessageResponse(message="Password updated successfully")


@router.get("/{user_id}", response_model=UserPublicResponse)
async def get_user(user_id: uuid.UUID, db: DB, current_user: CurrentUser):
    """Get a user's public profile."""
    service = UserService(db)
    return await service.get_user(user_id)
