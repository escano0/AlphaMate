"""Pytest configuration and fixtures for AlphaMate tests."""

import os
import tempfile
from pathlib import Path
from typing import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.core.database import Base


# Set test environment before importing settings
os.environ["ALPHAMATE_ENV"] = "test"


@pytest.fixture(scope="session")
def temp_db_path() -> str:
    """Create a temporary database file for testing.

    Returns:
        str: Path to temporary SQLite database file
    """
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name

    yield db_path

    # Cleanup
    try:
        os.unlink(db_path)
    except OSError:
        pass


@pytest.fixture
async def db_session(temp_db_path: str) -> AsyncGenerator[AsyncSession, None]:
    """Create an async database session for testing.

    Args:
        temp_db_path: Path to temporary database file

    Yields:
        AsyncSession: Async SQLAlchemy session for testing
    """
    # Create async engine
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{temp_db_path}",
        echo=False,
    )

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Create session factory
    async_session = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    # Provide session for test
    async with async_session() as session:
        yield session

    # Cleanup
    await engine.dispose()
