import uuid
import re
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.client import CacheClient
from app.cache.keys import (
    user_projects_key,
    project_detail_key,
    TTL_USER_PROJECTS,
    TTL_PROJECT_DETAIL,
)
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.project import Project, ProjectMember, ProjectRole
from app.models.user import User
from app.repositories.project_repository import ProjectRepository
from app.repositories.user_repository import UserRepository
from app.repositories.activity_log_repository import ActivityLogRepository
from app.models.activity_log import EntityType
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse, ProjectDetailResponse

logger = logging.getLogger("taskflow.project")


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text[:80]


class ProjectService:
    def __init__(self, db: AsyncSession, cache: CacheClient):
        self.repo = ProjectRepository(db)
        self.user_repo = UserRepository(db)
        self.activity_repo = ActivityLogRepository(db)
        self.cache = cache

    async def _generate_unique_slug(self, name: str) -> str:
        base_slug = _slugify(name)
        slug = base_slug
        counter = 1
        while await self.repo.slug_exists(slug):
            slug = f"{base_slug}-{counter}"
            counter += 1
        return slug

    def _require_role(self, member: ProjectMember | None, *allowed_roles: ProjectRole) -> None:
        if member is None or member.role not in allowed_roles:
            raise ForbiddenError("You do not have permission to perform this action")

    async def create_project(self, data: ProjectCreate, owner: User) -> Project:
        slug = await self._generate_unique_slug(data.name)
        project = await self.repo.create(
            name=data.name,
            description=data.description,
            slug=slug,
            owner_id=owner.id,
            color=data.color,
        )
        await self.repo.add_member(project.id, owner.id, ProjectRole.owner)
        await self.cache.delete(user_projects_key(str(owner.id)))
        logger.info(f"Project created: {project.id} by user {owner.id}")
        return project

    async def list_projects(self, user: User) -> list[Project]:
        cache_key = user_projects_key(str(user.id))
        cached = await self.cache.get(cache_key)
        if cached:
            return cached  # type: ignore[return-value]

        projects = await self.repo.list_for_user(user.id)
        serialized = [ProjectResponse.model_validate(p).model_dump(mode="json") for p in projects]
        await self.cache.set(cache_key, serialized, TTL_USER_PROJECTS)
        return projects

    async def get_project(self, project_id: uuid.UUID, user: User) -> Project:
        member = await self.repo.get_member(project_id, user.id)
        if not member:
            raise ForbiddenError("You are not a member of this project")

        cache_key = project_detail_key(str(project_id))
        cached = await self.cache.get(cache_key)
        if cached:
            return cached  # type: ignore[return-value]

        project = await self.repo.get_with_members(project_id)
        if not project:
            raise NotFoundError("Project not found")

        serialized = ProjectDetailResponse.model_validate(project).model_dump(mode="json")
        await self.cache.set(cache_key, serialized, TTL_PROJECT_DETAIL)
        return project

    async def update_project(
        self, project_id: uuid.UUID, data: ProjectUpdate, user: User
    ) -> Project:
        member = await self.repo.get_member(project_id, user.id)
        self._require_role(member, ProjectRole.owner, ProjectRole.admin)

        project = await self.repo.get_or_raise(project_id)
        update_data = data.model_dump(exclude_unset=True)
        project = await self.repo.update(project, **update_data)

        await self.cache.delete(
            project_detail_key(str(project_id)),
            user_projects_key(str(user.id)),
        )
        return project

    async def archive_project(self, project_id: uuid.UUID, user: User) -> Project:
        member = await self.repo.get_member(project_id, user.id)
        self._require_role(member, ProjectRole.owner)

        project = await self.repo.get_or_raise(project_id)
        project = await self.repo.update(project, is_archived=True)

        await self.cache.delete(
            project_detail_key(str(project_id)),
            user_projects_key(str(user.id)),
        )
        return project

    async def invite_member(
        self, project_id: uuid.UUID, email: str, role: ProjectRole, actor: User
    ) -> ProjectMember:
        member = await self.repo.get_member(project_id, actor.id)
        self._require_role(member, ProjectRole.owner, ProjectRole.admin)

        target_user = await self.user_repo.get_by_email(email)
        if not target_user:
            raise NotFoundError(f"No user found with email {email}")

        existing = await self.repo.get_member(project_id, target_user.id)
        if existing:
            raise ConflictError("User is already a member of this project")

        new_member = await self.repo.add_member(project_id, target_user.id, role)
        await self.cache.delete(
            project_detail_key(str(project_id)),
            user_projects_key(str(target_user.id)),
        )
        return new_member

    async def remove_member(
        self, project_id: uuid.UUID, target_user_id: uuid.UUID, actor: User
    ) -> None:
        actor_member = await self.repo.get_member(project_id, actor.id)
        self._require_role(actor_member, ProjectRole.owner, ProjectRole.admin)

        target_member = await self.repo.get_member(project_id, target_user_id)
        if not target_member:
            raise NotFoundError("User is not a member of this project")
        if target_member.role == ProjectRole.owner:
            raise ForbiddenError("Cannot remove the project owner")

        await self.repo.remove_member(target_member)
        await self.cache.delete(
            project_detail_key(str(project_id)),
            user_projects_key(str(target_user_id)),
        )
