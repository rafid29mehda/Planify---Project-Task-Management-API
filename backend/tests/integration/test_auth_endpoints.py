import pytest
import pytest_asyncio
from httpx import AsyncClient


@pytest.mark.asyncio
class TestRegister:
    async def test_register_success_returns_201_and_tokens(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "email": "newuser@test.com",
            "username": "newuser",
            "password": "password123",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["user"]["email"] == "newuser@test.com"

    async def test_register_duplicate_email_returns_409(self, client: AsyncClient):
        payload = {
            "email": "dup@test.com",
            "username": "dupuser1",
            "password": "password123",
        }
        await client.post("/api/v1/auth/register", json=payload)
        payload["username"] = "dupuser2"
        resp = await client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 409

    async def test_register_duplicate_username_returns_409(self, client: AsyncClient):
        await client.post("/api/v1/auth/register", json={
            "email": "uq1@test.com", "username": "uniqueuser", "password": "password123"
        })
        resp = await client.post("/api/v1/auth/register", json={
            "email": "uq2@test.com", "username": "uniqueuser", "password": "password123"
        })
        assert resp.status_code == 409

    async def test_register_invalid_email_returns_422(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "email": "not-an-email",
            "username": "testuser",
            "password": "password123",
        })
        assert resp.status_code == 422

    async def test_register_short_password_returns_422(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "email": "shortpw@test.com",
            "username": "shortpwuser",
            "password": "abc",
        })
        assert resp.status_code == 422


@pytest.mark.asyncio
class TestLogin:
    async def test_login_success_returns_tokens(self, client: AsyncClient):
        await client.post("/api/v1/auth/register", json={
            "email": "login@test.com",
            "username": "loginuser",
            "password": "password123",
        })
        resp = await client.post("/api/v1/auth/login", json={
            "email": "login@test.com",
            "password": "password123",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data

    async def test_login_wrong_password_returns_401(self, client: AsyncClient):
        await client.post("/api/v1/auth/register", json={
            "email": "wrongpw@test.com",
            "username": "wrongpwuser",
            "password": "password123",
        })
        resp = await client.post("/api/v1/auth/login", json={
            "email": "wrongpw@test.com",
            "password": "wrongpassword",
        })
        assert resp.status_code == 401

    async def test_login_unknown_email_returns_401(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "nobody@test.com",
            "password": "password123",
        })
        assert resp.status_code == 401


@pytest.mark.asyncio
class TestAuthMe:
    async def test_get_me_without_token_returns_401(self, client: AsyncClient):
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    async def test_get_me_with_valid_token_returns_user(self, client: AsyncClient):
        await client.post("/api/v1/auth/register", json={
            "email": "meuser@test.com",
            "username": "meuser",
            "password": "password123",
        })
        login_resp = await client.post("/api/v1/auth/login", json={
            "email": "meuser@test.com",
            "password": "password123",
        })
        token = login_resp.json()["access_token"]
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
        assert resp.json()["email"] == "meuser@test.com"

    async def test_get_me_with_invalid_token_returns_401(self, client: AsyncClient):
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalidtoken"}
        )
        assert resp.status_code == 401


@pytest.mark.asyncio
class TestRefreshAndLogout:
    async def test_refresh_token_returns_new_access_token(self, client: AsyncClient, mock_cache):
        reg_resp = await client.post("/api/v1/auth/register", json={
            "email": "refresh@test.com",
            "username": "refreshuser",
            "password": "password123",
        })
        refresh_token = reg_resp.json()["refresh_token"]
        resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    async def test_logout_returns_success(self, client: AsyncClient, mock_cache):
        reg_resp = await client.post("/api/v1/auth/register", json={
            "email": "logout@test.com",
            "username": "logoutuser",
            "password": "password123",
        })
        tokens = reg_resp.json()
        resp = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": tokens["refresh_token"]},
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert resp.status_code == 200
        assert "logged out" in resp.json()["message"].lower()
