import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestSlugGeneration:
    """Test the _slugify helper and slug uniqueness logic."""

    def test_slugify_basic(self):
        from app.services.project_service import _slugify
        assert _slugify("My Project") == "my-project"

    def test_slugify_special_chars(self):
        from app.services.project_service import _slugify
        assert _slugify("Hello World!") == "hello-world"

    def test_slugify_multiple_spaces(self):
        from app.services.project_service import _slugify
        assert _slugify("My   Project  Name") == "my-project-name"

    def test_slugify_truncates_long_name(self):
        from app.services.project_service import _slugify
        long_name = "a" * 120
        result = _slugify(long_name)
        assert len(result) <= 80


class TestProjectRoleRequirements:
    """Test the _require_role helper."""

    def test_require_role_passes_for_allowed_role(self):
        from app.services.project_service import ProjectService
        from app.models.project import ProjectMember, ProjectRole

        service = ProjectService.__new__(ProjectService)
        member = MagicMock()
        member.role = ProjectRole.owner

        # Should not raise
        service._require_role(member, ProjectRole.owner, ProjectRole.admin)

    def test_require_role_raises_for_insufficient_role(self):
        from app.services.project_service import ProjectService
        from app.models.project import ProjectRole
        from app.core.exceptions import ForbiddenError

        service = ProjectService.__new__(ProjectService)
        member = MagicMock()
        member.role = ProjectRole.member

        with pytest.raises(ForbiddenError):
            service._require_role(member, ProjectRole.owner, ProjectRole.admin)

    def test_require_role_raises_for_none_member(self):
        from app.services.project_service import ProjectService
        from app.models.project import ProjectRole
        from app.core.exceptions import ForbiddenError

        service = ProjectService.__new__(ProjectService)

        with pytest.raises(ForbiddenError):
            service._require_role(None, ProjectRole.owner)
