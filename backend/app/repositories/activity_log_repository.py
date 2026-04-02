import uuid
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.activity_log import ActivityLog, EntityType
from app.repositories.base import BaseRepository


class ActivityLogRepository(BaseRepository[ActivityLog]):
    def __init__(self, db: AsyncSession):
        super().__init__(ActivityLog, db)

    async def list_for_project(
        self, project_id: uuid.UUID, page: int = 1, page_size: int = 30
    ) -> tuple[list[ActivityLog], int]:
        count_stmt = (
            select(func.count()).select_from(ActivityLog)
            .where(ActivityLog.project_id == project_id)
        )
        total = (await self.db.execute(count_stmt)).scalar_one()

        offset = (page - 1) * page_size
        stmt = (
            select(ActivityLog)
            .options(selectinload(ActivityLog.actor))
            .where(ActivityLog.project_id == project_id)
            .order_by(ActivityLog.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all()), total

    async def log(
        self,
        entity_type: EntityType,
        entity_id: uuid.UUID,
        project_id: uuid.UUID,
        actor_id: uuid.UUID,
        action: str,
        payload: dict | None = None,
    ) -> ActivityLog:
        return await self.create(
            entity_type=entity_type,
            entity_id=entity_id,
            project_id=project_id,
            actor_id=actor_id,
            action=action,
            payload=payload,
        )
