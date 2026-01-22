"""Tests for Decision model user relationship."""
import pytest
from sqlalchemy import inspect
from app.models.decision import Decision


def test_decision_has_user_id():
    """Decision model should have user_id column."""
    mapper = inspect(Decision)
    columns = {c.key for c in mapper.columns}
    assert "user_id" in columns


def test_decision_user_id_is_foreign_key():
    """Decision.user_id should be a foreign key to users."""
    mapper = inspect(Decision)
    user_id_col = mapper.columns["user_id"]
    fk_targets = {str(fk.target_fullname) for fk in user_id_col.foreign_keys}
    assert "users.id" in fk_targets
