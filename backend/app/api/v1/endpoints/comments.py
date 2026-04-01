import uuid
from fastapi import APIRouter, Query

from app.dependencies import CurrentUser, DB, Cache
from app.schemas.comment import CommentCreate, CommentUpdate, CommentResponse
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.comment_service import CommentService

router = APIRouter(
    prefix="/projects/{project_id}/tasks/{task_id}/comments",
    tags=["Comments"],
)


@router.get("", response_model=PaginatedResponse[CommentResponse])
async def list_comments(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
):
    """List comments for a task (paginated, oldest first)."""
    service = CommentService(db, cache)
    return await service.list_comments(project_id, task_id, page, page_size, current_user)


@router.post("", response_model=CommentResponse, status_code=201)
async def create_comment(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    data: CommentCreate,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Add a comment to a task."""
    service = CommentService(db, cache)
    return await service.create_comment(project_id, task_id, data, current_user)


@router.patch("/{comment_id}", response_model=CommentResponse)
async def update_comment(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    comment_id: uuid.UUID,
    data: CommentUpdate,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Edit a comment. Only the comment author can edit."""
    service = CommentService(db, cache)
    return await service.update_comment(project_id, task_id, comment_id, data, current_user)


@router.delete("/{comment_id}", response_model=MessageResponse)
async def delete_comment(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    comment_id: uuid.UUID,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Delete a comment. Comment author or project admin/owner can delete."""
    service = CommentService(db, cache)
    await service.delete_comment(project_id, task_id, comment_id, current_user)
    return MessageResponse(message="Comment deleted successfully")
