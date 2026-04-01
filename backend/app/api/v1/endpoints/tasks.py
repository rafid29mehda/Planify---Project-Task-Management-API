import uuid
from fastapi import APIRouter, Depends, Query, Request

from app.dependencies import CurrentUser, DB, Cache, get_connection_manager
from app.schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskStatusUpdate,
    TaskAssignUpdate,
    TaskReorderRequest,
    TaskResponse,
    TaskFilters,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.task_service import TaskService
from app.models.task import TaskStatus, TaskPriority

router = APIRouter(prefix="/projects/{project_id}/tasks", tags=["Tasks"])


def get_task_service(db: DB, cache: Cache, request: Request) -> TaskService:
    service = TaskService(db, cache)
    service.set_connection_manager(get_connection_manager(request))
    return service


@router.get("", response_model=PaginatedResponse[TaskResponse])
async def list_tasks(
    project_id: uuid.UUID,
    request: Request,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
    status: TaskStatus | None = Query(None),
    priority: TaskPriority | None = Query(None),
    assignee_id: uuid.UUID | None = Query(None),
    due_before: str | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
):
    """
    List tasks for a project with optional filtering, sorting, and pagination.

    Filter by status, priority, assignee, due date, or search in title.
    """
    from datetime import datetime

    due_before_dt = None
    if due_before:
        try:
            due_before_dt = datetime.fromisoformat(due_before)
        except ValueError:
            pass

    filters = TaskFilters(
        status=status,
        priority=priority,
        assignee_id=assignee_id,
        due_before=due_before_dt,
        search=search,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        order=order,
    )
    service = get_task_service(db, cache, request)
    return await service.list_tasks(project_id, filters, current_user)


@router.post("", response_model=TaskResponse, status_code=201)
async def create_task(
    project_id: uuid.UUID,
    data: TaskCreate,
    request: Request,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Create a new task in the project. Broadcasts a WebSocket event to project room."""
    service = get_task_service(db, cache, request)
    return await service.create_task(project_id, data, current_user)


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    request: Request,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Get task detail."""
    service = get_task_service(db, cache, request)
    return await service.get_task(project_id, task_id, current_user)


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    data: TaskUpdate,
    request: Request,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Update task fields (title, description, priority, due_date)."""
    service = get_task_service(db, cache, request)
    return await service.update_task(project_id, task_id, data, current_user)


@router.patch("/{task_id}/status", response_model=TaskResponse)
async def update_task_status(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    data: TaskStatusUpdate,
    request: Request,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """
    Update only the task status. Broadcasts a WebSocket event to all project members
    currently viewing the board.
    """
    service = get_task_service(db, cache, request)
    return await service.update_status(project_id, task_id, data.status, current_user)


@router.patch("/{task_id}/assign", response_model=TaskResponse)
async def assign_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    data: TaskAssignUpdate,
    request: Request,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """
    Assign or unassign a task. Triggers a Celery email notification to the assignee.
    Pass assignee_id=null to unassign.
    """
    service = get_task_service(db, cache, request)
    return await service.assign_task(project_id, task_id, data.assignee_id, current_user)


@router.delete("/{task_id}", response_model=MessageResponse)
async def delete_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    request: Request,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Delete a task. Only the task creator or project admin/owner can delete."""
    service = get_task_service(db, cache, request)
    await service.delete_task(project_id, task_id, current_user)
    return MessageResponse(message="Task deleted successfully")


@router.patch("/reorder", response_model=MessageResponse)
async def reorder_tasks(
    project_id: uuid.UUID,
    data: TaskReorderRequest,
    request: Request,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Bulk update task positions within their column (for drag-and-drop reordering)."""
    service = get_task_service(db, cache, request)
    await service.reorder_tasks(project_id, data, current_user)
    return MessageResponse(message="Tasks reordered successfully")
