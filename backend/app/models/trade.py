"""Trade model for AlphaMate."""

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, Index, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class TradeDirection(str, Enum):
    """Trade direction enumeration."""

    BUY = "BUY"
    SELL = "SELL"


class TradeStatus(str, Enum):
    """Trade status enumeration."""

    PENDING = "PENDING"
    FILLED = "FILLED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class Trade(Base):
    """Trade model.

    Represents individual trade transactions with fee calculations.
    """

    __tablename__ = "trades"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Foreign keys
    market_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("markets.id"),
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Stock info
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, index=True)

    # Trade details
    direction: Mapped[TradeDirection] = mapped_column(
        SQLEnum(TradeDirection),
        nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)

    # Execution details
    filled_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    filled_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Fees
    commission: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    stamp_duty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    other_fees: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Related decision
    decision_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("decisions.id"),
        nullable=True
    )

    # Status
    status: Mapped[TradeStatus] = mapped_column(
        SQLEnum(TradeStatus),
        nullable=False,
        default=TradeStatus.PENDING
    )

    # External reference
    order_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
    filled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Indexes
    __table_args__ = (
        Index("ix_trades_user_market_ticker", "user_id", "market_id", "ticker"),
        Index("ix_trades_status", "status"),
        Index("ix_trades_created_at", "created_at"),
    )

    @property
    def amount(self) -> float:
        """Calculate total trade amount."""
        return self.quantity * self.price

    @property
    def total_fees(self) -> float:
        """Calculate total fees."""
        return self.commission + self.stamp_duty + self.other_fees

    def __repr__(self) -> str:
        return (
            f"<Trade(id={self.id}, ticker={self.ticker}, "
            f"direction={self.direction.value}, quantity={self.quantity}, "
            f"status={self.status.value})>"
        )
