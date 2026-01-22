"""Watchlist model for AlphaMate."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    String, Integer, Float, Boolean, DateTime, Text,
    ForeignKey, Index, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class Watchlist(Base):
    """Watchlist model for user's watched stocks."""

    __tablename__ = "watchlists"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Foreign keys
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    market_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("markets.id"),
        nullable=False
    )

    # Stock info
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # User notes
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Alert settings
    alert_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alert_price_upper: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    alert_price_lower: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, onupdate=func.now()
    )

    # Constraints and indexes
    __table_args__ = (
        UniqueConstraint("user_id", "ticker", name="uq_user_watchlist_ticker"),
        Index("ix_watchlist_user_ticker", "user_id", "ticker"),
    )

    def __repr__(self) -> str:
        return f"<Watchlist(id={self.id}, user_id={self.user_id}, ticker={self.ticker})>"
