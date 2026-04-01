import uuid
from datetime import datetime
from pydantic import BaseModel
from app.models.activity_log import EntityType
from app.schemas.user import UserPublicResponse


class ActivityLogResponse(BaseModel):
    id: uuid.UUID
    entity_type: EntityType
    entity_id: uuid.UUID
    project_id: uuid.UUID
    actor_id: uuid.UUID
    action: str
    payload: dict | None = None
    created_at: datetime
    actor: UserPublicResponse | None = None

    model_config = {"from_attributes": True}
