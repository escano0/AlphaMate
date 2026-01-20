"""Tests for AlphaMate base repository."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Market
from app.repositories import BaseRepository


class TestBaseRepository:
    """Tests for BaseRepository CRUD operations."""

    @pytest.mark.asyncio
    async def test_repository_crud_operations(self, db_session: AsyncSession):
        """Test complete CRUD cycle using BaseRepository."""
        # Initialize repository
        repo = BaseRepository(Market, db_session)

        # CREATE
        market_data = {
            "id": "CN_BSE",
            "name": "Beijing Stock Exchange",
            "currency": "CNY",
            "settlement": "T+1",
            "has_price_limit": True,
            "price_limit_pct": 30.0,
            "min_lot_size": 100,
        }
        market = await repo.create(market_data)
        assert market.id == "CN_BSE"
        assert market.name == "Beijing Stock Exchange"
        assert market.price_limit_pct == 30.0

        # READ - get
        retrieved = await repo.get("CN_BSE")
        assert retrieved is not None
        assert retrieved.id == "CN_BSE"
        assert retrieved.name == "Beijing Stock Exchange"

        # READ - get_all
        all_markets = await repo.get_all()
        assert len(all_markets) >= 1
        assert any(m.id == "CN_BSE" for m in all_markets)

        # UPDATE
        updated = await repo.update("CN_BSE", {"price_limit_pct": 20.0})
        assert updated is not None
        assert updated.price_limit_pct == 20.0

        # EXISTS
        exists = await repo.exists("CN_BSE")
        assert exists is True

        not_exists = await repo.exists("NONEXISTENT")
        assert not_exists is False

        # DELETE
        deleted = await repo.delete("CN_BSE")
        assert deleted is True

        # Verify deletion
        after_delete = await repo.get("CN_BSE")
        assert after_delete is None

        # Try to delete non-existent
        deleted_again = await repo.delete("CN_BSE")
        assert deleted_again is False

    @pytest.mark.asyncio
    async def test_repository_pagination(self, db_session: AsyncSession):
        """Test repository pagination with get_all."""
        repo = BaseRepository(Market, db_session)

        # Create multiple markets
        for i in range(5):
            await repo.create({
                "id": f"TEST_{i}",
                "name": f"Test Market {i}",
                "currency": "CNY",
            })

        # Test skip and limit
        first_page = await repo.get_all(skip=0, limit=2)
        assert len(first_page) == 2

        second_page = await repo.get_all(skip=2, limit=2)
        assert len(second_page) == 2

        # Ensure different results
        first_ids = {m.id for m in first_page}
        second_ids = {m.id for m in second_page}
        assert len(first_ids & second_ids) == 0  # No overlap

    @pytest.mark.asyncio
    async def test_repository_update_nonexistent(self, db_session: AsyncSession):
        """Test updating a non-existent record."""
        repo = BaseRepository(Market, db_session)

        result = await repo.update("NONEXISTENT", {"name": "New Name"})
        assert result is None
