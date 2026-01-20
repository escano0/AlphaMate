"""Test infrastructure setup."""

import os
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession


def test_environment_is_test():
    """Verify test environment is set."""
    assert os.environ.get("ALPHAMATE_ENV") == "test"


def test_temp_db_path(temp_db_path: str):
    """Verify temporary database path fixture works."""
    assert temp_db_path
    assert temp_db_path.endswith(".db")
    assert Path(temp_db_path).exists()


async def test_db_session(db_session: AsyncSession):
    """Verify database session fixture works."""
    assert db_session is not None

    # Test basic database operation
    result = await db_session.execute(text("SELECT 1"))
    value = result.scalar()
    assert value == 1
