"""Tests for Watchlist model."""
import pytest
from sqlalchemy import inspect
from app.models.watchlist import Watchlist
from app.core.database import Base


def test_watchlist_model_exists():
    """Watchlist model should be defined."""
    assert Watchlist is not None
    assert Watchlist.__tablename__ == "watchlists"


def test_watchlist_model_columns():
    """Watchlist model should have required columns."""
    mapper = inspect(Watchlist)
    columns = {c.key for c in mapper.columns}

    required = {"id", "user_id", "ticker", "market_id", "created_at"}
    assert required.issubset(columns)


def test_watchlist_has_user_foreign_key():
    """Watchlist should have user_id foreign key."""
    mapper = inspect(Watchlist)
    fk_targets = {fk.target_fullname for fk in mapper.columns["user_id"].foreign_keys}
    assert "users.id" in fk_targets
