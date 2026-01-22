"""Tests for User model."""
import pytest
from sqlalchemy import inspect
from app.models.user import User
from app.core.database import Base


def test_user_model_exists():
    """User model should be defined."""
    assert User is not None
    assert User.__tablename__ == "users"


def test_user_model_columns():
    """User model should have required columns."""
    mapper = inspect(User)
    columns = {c.key for c in mapper.columns}

    required = {"id", "username", "email", "hashed_password", "is_active", "created_at"}
    assert required.issubset(columns)


def test_user_model_inherits_base():
    """User model should inherit from Base."""
    assert issubclass(User, Base)
