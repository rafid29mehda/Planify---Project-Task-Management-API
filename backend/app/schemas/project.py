import uuid
from datetime import datetime
from pydantic import BaseModel, field_validator
from app.models.project import ProjectRole
from app.schemas.user import UserPublicResponse


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None
    color: str | None = None

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Project name cannot be empty")
        return v.strip()

    @field_validator("color")
    @classmethod
    def valid_hex_color(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not v.startswith("#") or len(v) != 7:
            raise ValueError("Color must be a valid hex color like #RRGGBB")
        return v


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    color: str | None = None


class MemberResponse(BaseModel):
    user: UserPublicResponse
    role: ProjectRole
    joined_at: datetime

    model_config = {"from_attributes": True}


class ProjectResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    slug: str
    color: str | None = None
    is_archived: bool
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProjectDetailResponse(ProjectResponse):
    members: list[MemberResponse] = []


class InviteMemberRequest(BaseModel):
    email: str
    role: ProjectRole = ProjectRole.member
