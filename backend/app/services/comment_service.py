import uuid
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.client import CacheClient
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.comment import Comment
from app.models.activity_log import EntityType
from app.models.user import User
from app.repositories.comment_repository import CommentRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.activity_log_repository import ActivityLogRepository
from app.schemas.comment import CommentCreate, CommentUpdate
from app.schemas.common import PaginatedResponse
from app.schemas.comment import CommentResponse

logger = logging.getLogger("taskflow.comment")


class CommentService:
    def __init__(self, db: AsyncSession, cache: CacheClient):
        self.repo = CommentRepository(db)
        self.project_repo = ProjectRepository(db)
        self.task_repo = TaskRepository(db)
        self.activity_repo = ActivityLogRepository(db)

    async def _require_member(self, project_id: uuid.UUID, user_id: uuid.UUID) -> None:
        member = await self.project_repo.get_member(project_id, user_id)
        if not member:
            raise ForbiddenError("You are not a member of this project")

    async def _get_task(self, project_id: uuid.UUID, task_id: uuid.UUID):
        task = await self.task_repo.get(task_id)
        if not task or task.project_id != project_id:
            raise NotFoundError("Task not found")
        return task

    async def list_comments(
        self,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        page: int,
        page_size: int,
        user: User,
    ) -> PaginatedResponse[CommentResponse]:
        await self._require_member(project_id, user.id)
        await self._get_task(project_id, task_id)

        comments, total = await self.repo.list_for_task(task_id, page, page_size)
        pages = -(-total // page_size)
        return PaginatedResponse(
            items=[CommentResponse.model_validate(c) for c in comments],
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
        )

    async def create_comment(
        self, project_id: uuid.UUID, task_id: uuid.UUID, data: CommentCreate, author: User
    ) -> Comment:
        await self._require_member(project_id, author.id)
        task = await self._get_task(project_id, task_id)

        comment = await self.repo.create(
            body=data.body,
            task_id=task_id,
            author_id=author.id,
        )
        await self.activity_repo.log(
            entity_type=EntityType.comment,
            entity_id=comment.id,
            project_id=project_id,
            actor_id=author.id,
            action="comment.created",
        )
        return comment

    async def update_comment(
        self, project_id: uuid.UUID, task_id: uuid.UUID, comment_id: uuid.UUID,
        data: CommentUpdate, user: User,
    ) -> Comment:
        await self._require_member(project_id, user.id)
        await self._get_task(project_id, task_id)

        comment = await self.repo.get_or_raise(comment_id)
        if comment.author_id != user.id:
            raise ForbiddenError("You can only edit your own comments")

        return await self.repo.update(comment, body=data.body, is_edited=True)

    async def delete_comment(
        self, project_id: uuid.UUID, task_id: uuid.UUID, comment_id: uuid.UUID, user: User
    ) -> None:
        member = await self.project_repo.get_member(project_id, user.id)
        if not member:
            raise ForbiddenError("You are not a member of this project")

        from app.models.project import ProjectRole
        comment = await self.repo.get_or_raise(comment_id)
        is_author = comment.author_id == user.id
        is_admin = member.role in (ProjectRole.owner, ProjectRole.admin)
        if not (is_author or is_admin):
            raise ForbiddenError("You cannot delete this comment")

        await self.repo.delete(comment)
