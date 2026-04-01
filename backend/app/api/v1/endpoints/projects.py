import uuid
from fastapi import APIRouter, Query

from app.dependencies import CurrentUser, DB, Cache
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectDetailResponse,
    MemberResponse,
    InviteMemberRequest,
)
from app.schemas.activity_log import ActivityLogResponse
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.project_service import ProjectService
from app.repositories.activity_log_repository import ActivityLogRepository

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=list[ProjectResponse])
async def list_projects(db: DB, cache: Cache, current_user: CurrentUser):
    """List all projects the current user owns or is a member of."""
    service = ProjectService(db, cache)
    return await service.list_projects(current_user)


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(data: ProjectCreate, db: DB, cache: Cache, current_user: CurrentUser):
    """Create a new project. The creator is automatically added as owner."""
    service = ProjectService(db, cache)
    return await service.create_project(data, current_user)


@router.get("/{project_id}", response_model=ProjectDetailResponse)
async def get_project(project_id: uuid.UUID, db: DB, cache: Cache, current_user: CurrentUser):
    """Get project details including members."""
    service = ProjectService(db, cache)
    return await service.get_project(project_id, current_user)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: uuid.UUID, data: ProjectUpdate, db: DB, cache: Cache, current_user: CurrentUser
):
    """Update project name, description, or color. Requires Owner or Admin role."""
    service = ProjectService(db, cache)
    return await service.update_project(project_id, data, current_user)


@router.delete("/{project_id}", response_model=MessageResponse)
async def archive_project(project_id: uuid.UUID, db: DB, cache: Cache, current_user: CurrentUser):
    """Archive a project. Only the project owner can do this."""
    service = ProjectService(db, cache)
    await service.archive_project(project_id, current_user)
    return MessageResponse(message="Project archived successfully")


@router.post("/{project_id}/members", response_model=MemberResponse, status_code=201)
async def invite_member(
    project_id: uuid.UUID,
    data: InviteMemberRequest,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Invite a user to the project by email. Requires Owner or Admin role."""
    service = ProjectService(db, cache)
    member = await service.invite_member(project_id, data.email, data.role, current_user)
    return member


@router.delete("/{project_id}/members/{user_id}", response_model=MessageResponse)
async def remove_member(
    project_id: uuid.UUID,
    user_id: uuid.UUID,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
):
    """Remove a member from the project. Requires Owner or Admin role."""
    service = ProjectService(db, cache)
    await service.remove_member(project_id, user_id, current_user)
    return MessageResponse(message="Member removed successfully")


@router.get(
    "/{project_id}/activity",
    response_model=PaginatedResponse[ActivityLogResponse],
)
async def get_project_activity(
    project_id: uuid.UUID,
    db: DB,
    cache: Cache,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
):
    """Get paginated activity log for a project."""
    # Verify membership
    service = ProjectService(db, cache)
    await service.get_project(project_id, current_user)

    log_repo = ActivityLogRepository(db)
    logs, total = await log_repo.list_for_project(project_id, page, page_size)
    pages = -(-total // page_size)
    return PaginatedResponse(
        items=[ActivityLogResponse.model_validate(log) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )
