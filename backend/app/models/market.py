"""Market configuration model for AlphaMate."""

from datetime import datetime
from typing import Optional

from sqlalchemy import String, Boolean, Float, Integer, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class Market(Base):
    """Market configuration model.

    Represents different markets (e.g., Shanghai, Shenzhen) with their
    specific trading rules and configurations.
    """

    __tablename__ = "markets"

    # Primary key
    id: Mapped[str] = mapped_column(String(20), primary_key=True)

    # Basic info
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="CNY")
    settlement: Mapped[str] = mapped_column(String(10), nullable=False, default="T+1")

    # Trading rules
    has_price_limit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    price_limit_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    trading_hours: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    min_lot_size: Mapped[int] = mapped_column(Integer, nullable=False, default=100)

    # Fees
    stamp_duty_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    commission_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Integration
    data_source: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    broker_api: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<Market(id={self.id}, name={self.name}, currency={self.currency})>"
