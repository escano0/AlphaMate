"""Tests for Position model user relationship."""
import pytest
from sqlalchemy import inspect
from app.models.position import Position


def test_position_has_user_id():
    """Position model should have user_id column."""
    mapper = inspect(Position)
    columns = {c.key for c in mapper.columns}
    assert "user_id" in columns


def test_position_user_id_is_foreign_key():
    """Position.user_id should be a foreign key to users."""
    mapper = inspect(Position)
    user_id_col = mapper.columns["user_id"]
    fk_targets = {str(fk.target_fullname) for fk in user_id_col.foreign_keys}
    assert "users.id" in fk_targets
