import uuid
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.client import CacheClient
from app.cache.keys import project_task_counts_key, TTL_TASK_COUNTS
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.project import ProjectMember, ProjectRole
from app.models.task import Task, TaskStatus
from app.models.user import User
from app.models.activity_log import EntityType
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.user_repository import UserRepository
from app.repositories.activity_log_repository import ActivityLogRepository
from app.schemas.task import TaskCreate, TaskUpdate, TaskFilters, TaskReorderRequest
from app.schemas.common import PaginatedResponse
from app.schemas.task import TaskResponse

logger = logging.getLogger("taskflow.task")


class TaskService:
    def __init__(self, db: AsyncSession, cache: CacheClient):
        self.repo = TaskRepository(db)
        self.project_repo = ProjectRepository(db)
        self.user_repo = UserRepository(db)
        self.activity_repo = ActivityLogRepository(db)
        self.cache = cache
        self._connection_manager = None  # Set by dependency injection

    def set_connection_manager(self, manager) -> None:
        self._connection_manager = manager

    async def _require_member(self, project_id: uuid.UUID, user_id: uuid.UUID) -> ProjectMember:
        member = await self.project_repo.get_member(project_id, user_id)
        if not member:
            raise ForbiddenError("You are not a member of this project")
        return member

    async def _invalidate_task_cache(self, project_id: uuid.UUID) -> None:
        await self.cache.delete(project_task_counts_key(str(project_id)))

    async def _broadcast(self, project_id: uuid.UUID, event: str, payload: dict) -> None:
        if self._connection_manager:
            await self._connection_manager.broadcast_to_project(
                str(project_id), {"event": event, "data": payload}
            )

    async def create_task(
        self, project_id: uuid.UUID, data: TaskCreate, creator: User
    ) -> Task:
        await self._require_member(project_id, creator.id)

        if data.assignee_id:
            assignee_member = await self.project_repo.get_member(project_id, data.assignee_id)
            if not assignee_member:
                raise ForbiddenError("Assignee must be a project member")

        task = await self.repo.create(
            title=data.title,
            description=data.description,
            status=data.status,
            priority=data.priority,
            project_id=project_id,
            creator_id=creator.id,
            assignee_id=data.assignee_id,
            due_date=data.due_date,
        )

        await self.activity_repo.log(
            entity_type=EntityType.task,
            entity_id=task.id,
            project_id=project_id,
            actor_id=creator.id,
            action="task.created",
            payload={"title": task.title},
        )
        await self._invalidate_task_cache(project_id)

        task_with_assignee = await self.repo.get_with_assignee(task.id)
        await self._broadcast(
            project_id,
            "task.created",
            {"task_id": str(task.id), "actor": {"id": str(creator.id), "username": creator.username}},
        )

        if data.assignee_id and data.assignee_id != creator.id:
            self._trigger_assignment_notification(task, str(data.assignee_id))

        return task_with_assignee or task

    async def list_tasks(
        self, project_id: uuid.UUID, filters: TaskFilters, user: User
    ) -> PaginatedResponse[TaskResponse]:
        await self._require_member(project_id, user.id)

        tasks, total = await self.repo.list_for_project(project_id, filters)
        pages = -(-total // filters.page_size)  # Ceiling division
        return PaginatedResponse(
            items=[TaskResponse.model_validate(t) for t in tasks],
            total=total,
            page=filters.page,
            page_size=filters.page_size,
            pages=pages,
        )

    async def get_task(self, project_id: uuid.UUID, task_id: uuid.UUID, user: User) -> Task:
        await self._require_member(project_id, user.id)
        task = await self.repo.get_with_assignee(task_id)
        if not task or task.project_id != project_id:
            raise NotFoundError("Task not found")
        return task

    async def update_task(
        self, project_id: uuid.UUID, task_id: uuid.UUID, data: TaskUpdate, user: User
    ) -> Task:
        await self._require_member(project_id, user.id)
        task = await self.repo.get_or_raise(task_id)
        if task.project_id != project_id:
            raise NotFoundError("Task not found")

        update_data = data.model_dump(exclude_unset=True)
        task = await self.repo.update(task, **update_data)

        await self.activity_repo.log(
            entity_type=EntityType.task,
            entity_id=task.id,
            project_id=project_id,
            actor_id=user.id,
            action="task.updated",
            payload=update_data,
        )
        await self._broadcast(
            project_id,
            "task.updated",
            {"task_id": str(task.id), "actor": {"id": str(user.id), "username": user.username}, "payload": update_data},
        )
        return task

    async def update_status(
        self, project_id: uuid.UUID, task_id: uuid.UUID, status: TaskStatus, user: User
    ) -> Task:
        await self._require_member(project_id, user.id)
        task = await self.repo.get_or_raise(task_id)
        if task.project_id != project_id:
            raise NotFoundError("Task not found")

        old_status = task.status
        task = await self.repo.update(task, status=status)

        await self.activity_repo.log(
            entity_type=EntityType.task,
            entity_id=task.id,
            project_id=project_id,
            actor_id=user.id,
            action="task.status_changed",
            payload={"from": old_status.value, "to": status.value},
        )
        await self._invalidate_task_cache(project_id)
        await self._broadcast(
            project_id,
            "task.status_changed",
            {
                "task_id": str(task.id),
                "actor": {"id": str(user.id), "username": user.username},
                "payload": {"from": old_status.value, "to": status.value},
            },
        )
        return task

    async def assign_task(
        self, project_id: uuid.UUID, task_id: uuid.UUID, assignee_id: uuid.UUID | None, user: User
    ) -> Task:
        await self._require_member(project_id, user.id)

        if assignee_id:
            assignee_member = await self.project_repo.get_member(project_id, assignee_id)
            if not assignee_member:
                raise ForbiddenError("Assignee must be a project member")

        task = await self.repo.get_or_raise(task_id)
        if task.project_id != project_id:
            raise NotFoundError("Task not found")

        old_assignee = task.assignee_id
        task = await self.repo.update(task, assignee_id=assignee_id)

        await self.activity_repo.log(
            entity_type=EntityType.task,
            entity_id=task.id,
            project_id=project_id,
            actor_id=user.id,
            action="task.assigned",
            payload={"assignee_id": str(assignee_id) if assignee_id else None},
        )

        if assignee_id and assignee_id != user.id:
            self._trigger_assignment_notification(task, str(assignee_id))

        return task

    def _trigger_assignment_notification(self, task: Task, assignee_id: str) -> None:
        try:
            from app.workers.tasks.email_tasks import send_task_assignment_email
            send_task_assignment_email.delay(
                task_id=str(task.id),
                task_title=task.title,
                assignee_id=assignee_id,
            )
        except Exception as exc:
            logger.warning(f"Could not queue assignment notification: {exc}")

    async def delete_task(
        self, project_id: uuid.UUID, task_id: uuid.UUID, user: User
    ) -> None:
        member = await self._require_member(project_id, user.id)
        task = await self.repo.get_or_raise(task_id)
        if task.project_id != project_id:
            raise NotFoundError("Task not found")

        is_creator = task.creator_id == user.id
        is_admin = member.role in (ProjectRole.owner, ProjectRole.admin)
        if not (is_creator or is_admin):
            raise ForbiddenError("Only the task creator or a project admin can delete tasks")

        await self.activity_repo.log(
            entity_type=EntityType.task,
            entity_id=task.id,
            project_id=project_id,
            actor_id=user.id,
            action="task.deleted",
            payload={"title": task.title},
        )
        await self.repo.delete(task)
        await self._invalidate_task_cache(project_id)
        await self._broadcast(
            project_id,
            "task.deleted",
            {"task_id": str(task_id), "actor": {"id": str(user.id), "username": user.username}},
        )

    async def reorder_tasks(
        self, project_id: uuid.UUID, data: TaskReorderRequest, user: User
    ) -> None:
        await self._require_member(project_id, user.id)
        updates = [{"task_id": item.task_id, "position": item.position} for item in data.tasks]
        await self.repo.bulk_update_positions(updates)
