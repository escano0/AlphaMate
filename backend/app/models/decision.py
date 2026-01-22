"""Decision model for AlphaMate."""

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, Index, Text, JSON, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class DecisionAction(str, Enum):
    """Decision action enumeration."""

    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class RiskDecision(str, Enum):
    """Risk decision enumeration."""

    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    MODIFIED = "MODIFIED"
    PENDING = "PENDING"


class TriggerType(str, Enum):
    """Trigger type enumeration."""

    SCHEDULED = "SCHEDULED"
    EVENT = "EVENT"
    MANUAL = "MANUAL"


class TradingMode(str, Enum):
    """Trading mode enumeration."""

    AUTO = "AUTO"
    MANUAL = "MANUAL"


class Decision(Base):
    """Decision model.

    Represents AI-driven trading decisions with risk assessment.
    """

    __tablename__ = "decisions"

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

    # Decision details
    action: Mapped[DecisionAction] = mapped_column(
        SQLEnum(DecisionAction),
        nullable=False
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # AI reasoning (JSON)
    reasoning: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    proposal: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Risk assessment
    risk_decision: Mapped[RiskDecision] = mapped_column(
        SQLEnum(RiskDecision),
        nullable=False,
        default=RiskDecision.PENDING
    )
    risk_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Trigger info
    trigger_type: Mapped[TriggerType] = mapped_column(
        SQLEnum(TriggerType),
        nullable=False,
        default=TriggerType.SCHEDULED
    )
    trigger_event: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Trading mode
    mode: Mapped[TradingMode] = mapped_column(
        SQLEnum(TradingMode),
        nullable=False,
        default=TradingMode.MANUAL
    )

    # Timestamps
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    # Indexes
    __table_args__ = (
        Index("ix_decisions_user_market_ticker", "user_id", "market_id", "ticker"),
        Index("ix_decisions_risk_decision", "risk_decision"),
        Index("ix_decisions_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        return (
            f"<Decision(id={self.id}, ticker={self.ticker}, "
            f"action={self.action.value}, confidence={self.confidence:.2f}, "
            f"risk={self.risk_decision.value})>"
        )
