import pytest
from httpx import AsyncClient


async def register_and_login(client: AsyncClient, email: str, username: str) -> dict:
    await client.post("/api/v1/auth/register", json={
        "email": email, "username": username, "password": "password123"
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": email, "password": "password123"
    })
    return resp.json()


@pytest.mark.asyncio
class TestProjectCRUD:
    async def test_create_project_returns_201(self, client: AsyncClient):
        tokens = await register_and_login(client, "proj1@test.com", "projuser1")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        resp = await client.post("/api/v1/projects", json={"name": "My Project"}, headers=headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "My Project"
        assert "slug" in data

    async def test_create_project_generates_slug(self, client: AsyncClient):
        tokens = await register_and_login(client, "proj2@test.com", "projuser2")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        resp = await client.post(
            "/api/v1/projects", json={"name": "Slug Test Project"}, headers=headers
        )
        assert resp.status_code == 201
        assert resp.json()["slug"] == "slug-test-project"

    async def test_list_projects_returns_own_projects(self, client: AsyncClient):
        tokens = await register_and_login(client, "proj3@test.com", "projuser3")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        await client.post("/api/v1/projects", json={"name": "Project A"}, headers=headers)
        await client.post("/api/v1/projects", json={"name": "Project B"}, headers=headers)
        resp = await client.get("/api/v1/projects", headers=headers)
        assert resp.status_code == 200
        assert len(resp.json()) >= 2

    async def test_get_project_returns_detail(self, client: AsyncClient):
        tokens = await register_and_login(client, "proj4@test.com", "projuser4")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        create_resp = await client.post(
            "/api/v1/projects", json={"name": "Detail Project"}, headers=headers
        )
        project_id = create_resp.json()["id"]
        resp = await client.get(f"/api/v1/projects/{project_id}", headers=headers)
        assert resp.status_code == 200
        assert "members" in resp.json()

    async def test_update_project_name(self, client: AsyncClient):
        tokens = await register_and_login(client, "proj5@test.com", "projuser5")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        create_resp = await client.post(
            "/api/v1/projects", json={"name": "Old Name"}, headers=headers
        )
        project_id = create_resp.json()["id"]
        resp = await client.patch(
            f"/api/v1/projects/{project_id}",
            json={"name": "New Name"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "New Name"

    async def test_non_member_cannot_access_project(self, client: AsyncClient):
        owner = await register_and_login(client, "owner@test.com", "owneruser")
        stranger = await register_and_login(client, "stranger@test.com", "strangeruser")

        create_resp = await client.post(
            "/api/v1/projects",
            json={"name": "Private Project"},
            headers={"Authorization": f"Bearer {owner['access_token']}"},
        )
        project_id = create_resp.json()["id"]
        resp = await client.get(
            f"/api/v1/projects/{project_id}",
            headers={"Authorization": f"Bearer {stranger['access_token']}"},
        )
        assert resp.status_code == 403

    async def test_archive_project(self, client: AsyncClient):
        tokens = await register_and_login(client, "archive@test.com", "archiveuser")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        create_resp = await client.post(
            "/api/v1/projects", json={"name": "To Archive"}, headers=headers
        )
        project_id = create_resp.json()["id"]
        resp = await client.delete(f"/api/v1/projects/{project_id}", headers=headers)
        assert resp.status_code == 200
        assert "archived" in resp.json()["message"].lower()
