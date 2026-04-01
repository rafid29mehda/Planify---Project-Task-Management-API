import uuid
from datetime import datetime
from pydantic import BaseModel
from app.models.task import TaskStatus, TaskPriority
from app.schemas.user import UserPublicResponse


class TaskCreate(BaseModel):
    title: str
    description: str | None = None
    status: TaskStatus = TaskStatus.backlog
    priority: TaskPriority = TaskPriority.none
    assignee_id: uuid.UUID | None = None
    due_date: datetime | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    priority: TaskPriority | None = None
    due_date: datetime | None = None


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskAssignUpdate(BaseModel):
    assignee_id: uuid.UUID | None = None


class TaskReorderItem(BaseModel):
    task_id: uuid.UUID
    position: int


class TaskReorderRequest(BaseModel):
    tasks: list[TaskReorderItem]


class TaskResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None = None
    status: TaskStatus
    priority: TaskPriority
    project_id: uuid.UUID
    creator_id: uuid.UUID
    assignee_id: uuid.UUID | None = None
    due_date: datetime | None = None
    position: int
    created_at: datetime
    updated_at: datetime
    assignee: UserPublicResponse | None = None

    model_config = {"from_attributes": True}


class TaskFilters(BaseModel):
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assignee_id: uuid.UUID | None = None
    due_before: datetime | None = None
    search: str | None = None
    page: int = 1
    page_size: int = 20
    sort_by: str = "created_at"
    order: str = "desc"
