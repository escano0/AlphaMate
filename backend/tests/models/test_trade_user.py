"""Tests for Trade model user relationship."""
import pytest
from sqlalchemy import inspect
from app.models.trade import Trade


def test_trade_has_user_id():
    """Trade model should have user_id column."""
    mapper = inspect(Trade)
    columns = {c.key for c in mapper.columns}
    assert "user_id" in columns


def test_trade_user_id_is_foreign_key():
    """Trade.user_id should be a foreign key to users."""
    mapper = inspect(Trade)
    user_id_col = mapper.columns["user_id"]
    fk_targets = {str(fk.target_fullname) for fk in user_id_col.foreign_keys}
    assert "users.id" in fk_targets
