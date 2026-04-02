import uuid
from sqlalchemy import select, func, desc, asc, cast
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import TSVECTOR
from app.models.task import Task, TaskStatus
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.task import TaskFilters


SORTABLE_FIELDS = {"created_at", "updated_at", "due_date", "priority", "position", "title"}


class TaskRepository(BaseRepository[Task]):
    def __init__(self, db: AsyncSession):
        super().__init__(Task, db)

    async def get_with_assignee(self, task_id: uuid.UUID) -> Task | None:
        result = await self.db.execute(
            select(Task)
            .options(selectinload(Task.assignee))
            .where(Task.id == task_id)
        )
        return result.scalar_one_or_none()

    async def list_for_project(
        self, project_id: uuid.UUID, filters: TaskFilters
    ) -> tuple[list[Task], int]:
        where_clauses = [Task.project_id == project_id]

        if filters.status:
            where_clauses.append(Task.status == filters.status)
        if filters.priority:
            where_clauses.append(Task.priority == filters.priority)
        if filters.assignee_id:
            where_clauses.append(Task.assignee_id == filters.assignee_id)
        if filters.due_before:
            where_clauses.append(Task.due_date <= filters.due_before)
        if filters.search:
            # Full-text search on title
            where_clauses.append(
                func.to_tsvector("english", Task.title).op("@@")(
                    func.plainto_tsquery("english", filters.search)
                )
            )

        # Total count
        count_stmt = select(func.count()).select_from(Task).where(*where_clauses)
        total = (await self.db.execute(count_stmt)).scalar_one()

        # Sort
        sort_field = filters.sort_by if filters.sort_by in SORTABLE_FIELDS else "created_at"
        col = getattr(Task, sort_field)
        order_fn = desc if filters.order == "desc" else asc

        offset = (filters.page - 1) * filters.page_size
        stmt = (
            select(Task)
            .options(selectinload(Task.assignee))
            .where(*where_clauses)
            .order_by(order_fn(col))
            .offset(offset)
            .limit(filters.page_size)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all()), total

    async def get_task_counts_by_status(self, project_id: uuid.UUID) -> dict[str, int]:
        result = await self.db.execute(
            select(Task.status, func.count(Task.id))
            .where(Task.project_id == project_id)
            .group_by(Task.status)
        )
        return {status.value: count for status, count in result.all()}

    async def bulk_update_positions(self, updates: list[dict]) -> None:
        for item in updates:
            result = await self.db.execute(select(Task).where(Task.id == item["task_id"]))
            task = result.scalar_one_or_none()
            if task:
                task.position = item["position"]
        await self.db.flush()
