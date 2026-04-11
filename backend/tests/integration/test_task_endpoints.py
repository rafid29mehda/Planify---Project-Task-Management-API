import pytest
from httpx import AsyncClient


async def setup_project(client: AsyncClient, email_suffix: str) -> tuple[dict, str]:
    """Helper: register user and create a project. Returns (tokens, project_id)."""
    email = f"task{email_suffix}@test.com"
    username = f"taskuser{email_suffix}"
    await client.post("/api/v1/auth/register", json={
        "email": email, "username": username, "password": "password123"
    })
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": "password123"})
    tokens = resp.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    proj_resp = await client.post("/api/v1/projects", json={"name": "Test Project"}, headers=headers)
    return tokens, proj_resp.json()["id"]


@pytest.mark.asyncio
class TestTaskCRUD:
    async def test_create_task_returns_201(self, client: AsyncClient):
        tokens, project_id = await setup_project(client, "create1")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        resp = await client.post(
            f"/api/v1/projects/{project_id}/tasks",
            json={"title": "My First Task"},
            headers=headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "My First Task"
        assert data["status"] == "backlog"

    async def test_list_tasks_returns_paginated_result(self, client: AsyncClient):
        tokens, project_id = await setup_project(client, "list1")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        for i in range(3):
            await client.post(
                f"/api/v1/projects/{project_id}/tasks",
                json={"title": f"Task {i}"},
                headers=headers,
            )
        resp = await client.get(f"/api/v1/projects/{project_id}/tasks", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "total" in data
        assert data["total"] == 3

    async def test_filter_tasks_by_status(self, client: AsyncClient):
        tokens, project_id = await setup_project(client, "filter1")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        # Create tasks with different statuses
        t_resp = await client.post(
            f"/api/v1/projects/{project_id}/tasks",
            json={"title": "Todo Task", "status": "todo"},
            headers=headers,
        )
        task_id = t_resp.json()["id"]
        await client.patch(
            f"/api/v1/projects/{project_id}/tasks/{task_id}/status",
            json={"status": "todo"},
            headers=headers,
        )
        await client.post(
            f"/api/v1/projects/{project_id}/tasks",
            json={"title": "Backlog Task", "status": "backlog"},
            headers=headers,
        )

        resp = await client.get(
            f"/api/v1/projects/{project_id}/tasks?status=todo",
            headers=headers,
        )
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert all(t["status"] == "todo" for t in items)

    async def test_update_task_status(self, client: AsyncClient):
        tokens, project_id = await setup_project(client, "status1")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        create_resp = await client.post(
            f"/api/v1/projects/{project_id}/tasks",
            json={"title": "Status Test"},
            headers=headers,
        )
        task_id = create_resp.json()["id"]
        resp = await client.patch(
            f"/api/v1/projects/{project_id}/tasks/{task_id}/status",
            json={"status": "in_progress"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    async def test_delete_task_by_creator(self, client: AsyncClient):
        tokens, project_id = await setup_project(client, "delete1")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        create_resp = await client.post(
            f"/api/v1/projects/{project_id}/tasks",
            json={"title": "Delete Me"},
            headers=headers,
        )
        task_id = create_resp.json()["id"]
        resp = await client.delete(
            f"/api/v1/projects/{project_id}/tasks/{task_id}",
            headers=headers,
        )
        assert resp.status_code == 200

    async def test_non_member_cannot_create_task(self, client: AsyncClient):
        tokens, project_id = await setup_project(client, "nonmember1")
        # Register a second user
        await client.post("/api/v1/auth/register", json={
            "email": "stranger2@test.com", "username": "stranger2", "password": "password123"
        })
        login_resp = await client.post("/api/v1/auth/login", json={
            "email": "stranger2@test.com", "password": "password123"
        })
        stranger_headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}
        resp = await client.post(
            f"/api/v1/projects/{project_id}/tasks",
            json={"title": "Sneaky Task"},
            headers=stranger_headers,
        )
        assert resp.status_code == 403
