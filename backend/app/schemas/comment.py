import uuid
from datetime import datetime
from pydantic import BaseModel
from app.schemas.user import UserPublicResponse


class CommentCreate(BaseModel):
    body: str


class CommentUpdate(BaseModel):
    body: str


class CommentResponse(BaseModel):
    id: uuid.UUID
    body: str
    task_id: uuid.UUID
    author_id: uuid.UUID
    is_edited: bool
    created_at: datetime
    updated_at: datetime
    author: UserPublicResponse | None = None

    model_config = {"from_attributes": True}
