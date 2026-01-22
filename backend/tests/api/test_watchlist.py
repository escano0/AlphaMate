"""Tests for watchlist API endpoints."""
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import get_engine, Base


@pytest.fixture(autouse=True)
async def setup_db():
    """Setup test database."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def auth_headers():
    """Get auth headers for a test user."""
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
        return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_add_to_watchlist(auth_headers):
    """POST /api/watchlist should add stock to watchlist."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/watchlist",
            json={"ticker": "000001.SZ"},
            headers=auth_headers
        )
        assert response.status_code == 201
        data = response.json()
        assert data["ticker"] == "000001.SZ"


@pytest.mark.asyncio
async def test_get_watchlist(auth_headers):
    """GET /api/watchlist should return user's watchlist."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Add stock first
        await client.post(
            "/api/watchlist",
            json={"ticker": "000001.SZ"},
            headers=auth_headers
        )

        response = await client.get("/api/watchlist", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["ticker"] == "000001.SZ"


@pytest.mark.asyncio
async def test_remove_from_watchlist(auth_headers):
    """DELETE /api/watchlist/{ticker} should remove stock."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Add stock first
        await client.post(
            "/api/watchlist",
            json={"ticker": "000001.SZ"},
            headers=auth_headers
        )

        # Remove
        response = await client.delete(
            "/api/watchlist/000001.SZ",
            headers=auth_headers
        )
        assert response.status_code == 200

        # Verify removed
        list_resp = await client.get("/api/watchlist", headers=auth_headers)
        assert len(list_resp.json()["items"]) == 0
