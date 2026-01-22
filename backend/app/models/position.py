"""Position model for AlphaMate."""

from datetime import datetime
from typing import Optional

from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class Position(Base):
    """Position model.

    Represents current holdings of a stock, including available quantity
    for T+1 settlement rules.
    """

    __tablename__ = "positions"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Foreign key to market
    market_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("markets.id"),
        nullable=False
    )

    # Foreign key to user
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Stock info
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Quantity (T+1 settlement)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Pricing
    cost_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    current_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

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

    # Indexes
    __table_args__ = (
        UniqueConstraint("user_id", "market_id", "ticker", name="uq_user_position"),
        Index("ix_positions_user_market_ticker", "user_id", "market_id", "ticker"),
    )

    @property
    def cost_amount(self) -> float:
        """Calculate total cost amount."""
        return self.quantity * self.cost_price

    @property
    def market_value(self) -> float:
        """Calculate current market value."""
        return self.quantity * self.current_price

    @property
    def profit_loss(self) -> float:
        """Calculate profit/loss amount."""
        return self.market_value - self.cost_amount

    @property
    def profit_loss_pct(self) -> float:
        """Calculate profit/loss percentage.

        Returns 0.0 if cost_amount is 0 to avoid division by zero.
        """
        if self.cost_amount == 0:
            return 0.0
        return (self.profit_loss / self.cost_amount) * 100

    def __repr__(self) -> str:
        return (
            f"<Position(id={self.id}, ticker={self.ticker}, "
            f"quantity={self.quantity}, available={self.available_quantity})>"
        )
