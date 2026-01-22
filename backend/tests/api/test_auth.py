"""Tests for auth API endpoints."""
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import init_db, get_engine, Base


@pytest.fixture(autouse=True)
async def setup_db():
    """Setup test database."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.mark.asyncio
async def test_register_user():
    """POST /api/auth/register should create a new user."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.post("/api/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123"
        })
        assert response.status_code == 201
        data = response.json()
        assert data["username"] == "testuser"
        assert "id" in data


@pytest.mark.asyncio
async def test_login_user():
    """POST /api/auth/login should return access token."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Register first
        await client.post("/api/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123"
        })

        # Login
        response = await client.post("/api/auth/login", data={
            "username": "testuser",
            "password": "password123"
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_get_me():
    """GET /api/auth/me should return current user."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Register
        await client.post("/api/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123"
        })

        # Login
        login_resp = await client.post("/api/auth/login", data={
            "username": "testuser",
            "password": "password123"
        })
        token = login_resp.json()["access_token"]

        # Get me
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "testuser"
