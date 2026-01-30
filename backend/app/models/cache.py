"""L3 cache database models for UniCache."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Float, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class StockQuote(Base):
    """L3 cache table for stock quotes.

    Stores the latest quote for each stock.
    Updated on each API fetch, serves as persistent fallback.
    """

    __tablename__ = "stock_quotes"

    # Primary key (ticker is the natural key)
    ticker: Mapped[str] = mapped_column(String(20), primary_key=True)

    # Basic info
    name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Price data
    price: Mapped[float] = mapped_column(Float, nullable=False)
    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    pre_close: Mapped[float] = mapped_column(Float, nullable=False)

    # Volume data
    volume: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)

    # Change data
    change_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    change_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    turnover_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Limit prices
    limit_up: Mapped[float] = mapped_column(Float, nullable=False)
    limit_down: Mapped[float] = mapped_column(Float, nullable=False)

    # Fundamental data
    pe_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pb_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    market_cap: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Timestamps
    quote_time: Mapped[datetime] = mapped_column(
        nullable=False, default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<StockQuote(ticker={self.ticker}, price={self.price})>"

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "ticker": self.ticker,
            "name": self.name,
            "price": self.price,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "pre_close": self.pre_close,
            "volume": self.volume,
            "amount": self.amount,
            "change_pct": self.change_pct,
            "change_amount": self.change_amount,
            "turnover_rate": self.turnover_rate,
            "limit_up": self.limit_up,
            "limit_down": self.limit_down,
            "pe_ratio": self.pe_ratio,
            "pb_ratio": self.pb_ratio,
            "market_cap": self.market_cap,
            "quote_time": self.quote_time,
            "updated_at": self.updated_at,
        }


class StockInfo(Base):
    """L3 cache table for stock basic information.

    Stores relatively static data like name, industry.
    """

    __tablename__ = "stock_info"

    # Primary key
    ticker: Mapped[str] = mapped_column(String(20), primary_key=True)

    # Basic info
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Extra info (JSON stored as Text for SQLite compatibility)
    extra_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<StockInfo(ticker={self.ticker}, name={self.name})>"

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "ticker": self.ticker,
            "name": self.name,
            "industry": self.industry,
            "extra_data": self.extra_data,
            "updated_at": self.updated_at,
        }


class StockKline(Base):
    """L3 cache table for K-line historical data.

    Stores daily/weekly/monthly K-lines.
    Composite primary key: (ticker, period, date)
    """

    __tablename__ = "stock_klines"

    # Composite primary key
    ticker: Mapped[str] = mapped_column(String(20), primary_key=True)
    period: Mapped[str] = mapped_column(
        String(10), primary_key=True
    )  # daily/weekly/monthly
    date: Mapped[str] = mapped_column(String(10), primary_key=True)  # YYYY-MM-DD

    # OHLCV data
    open: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float] = mapped_column(Float, nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    change_pct: Mapped[float] = mapped_column(Float, nullable=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=func.now()
    )

    # Indexes for efficient queries
    __table_args__ = (
        Index("ix_klines_ticker_period", "ticker", "period"),
        Index("ix_klines_ticker_date", "ticker", "date"),
    )

    def __repr__(self) -> str:
        return f"<StockKline(ticker={self.ticker}, period={self.period}, date={self.date})>"

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "ticker": self.ticker,
            "period": self.period,
            "date": self.date,
            "open": self.open,
            "close": self.close,
            "high": self.high,
            "low": self.low,
            "volume": self.volume,
            "amount": self.amount,
            "change_pct": self.change_pct,
        }
