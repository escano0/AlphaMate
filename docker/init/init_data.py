#!/usr/bin/env python3
"""
AlphaMate Data Initialization Script

This script initializes the database with:
1. Market configurations (Shanghai, Shenzhen)
2. All A-share stocks from AkShare (ak.stock_zh_a_spot_em())
3. Optional: Historical K-line data for all stocks

Usage:
    python init_data.py                    # Basic init (markets + stocks)
    INIT_FETCH_KLINES=true python init_data.py  # Include historical K-lines

Environment Variables:
    ALPHAMATE_DATABASE_URL    Database connection URL
    INIT_FETCH_KLINES         Set to 'true' to fetch K-lines
    INIT_KLINE_DAYS           Number of days for K-line history (default: 180)
    INIT_TOP_STOCKS           Number of top stocks by market cap (default: 300, 0=all)
    INIT_BATCH_SIZE           Batch size for K-line fetching (default: 100)
    INIT_DELAY_SECONDS        Delay between API calls (default: 0.3)
"""

import logging
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import akshare as ak
import pandas as pd
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# SQLAlchemy Base
Base = declarative_base()


# =============================================================================
# Database Models
# =============================================================================


class Market(Base):
    """Market configuration model."""

    __tablename__ = "markets"

    id = Column(String(20), primary_key=True)
    name = Column(String(100), nullable=False)
    currency = Column(String(10), nullable=False, default="CNY")
    settlement = Column(String(10), nullable=False, default="T+1")
    has_price_limit = Column(Boolean, nullable=False, default=True)
    price_limit_pct = Column(Float, nullable=True)
    trading_hours = Column(Text, nullable=True)
    min_lot_size = Column(Integer, nullable=False, default=100)
    stamp_duty_rate = Column(Float, nullable=True)
    commission_rate = Column(Float, nullable=True)
    data_source = Column(String(50), nullable=True)
    broker_api = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Stock(Base):
    """Stock information model."""

    __tablename__ = "stocks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String(20), nullable=False, unique=True, index=True)
    name = Column(String(100), nullable=False)
    market_id = Column(String(20), nullable=False, index=True)

    # Real-time quote data
    price = Column(Float, nullable=True)
    change = Column(Float, nullable=True)
    change_pct = Column(Float, nullable=True)
    volume = Column(Float, nullable=True)
    amount = Column(Float, nullable=True)
    high = Column(Float, nullable=True)
    low = Column(Float, nullable=True)
    open = Column(Float, nullable=True)
    prev_close = Column(Float, nullable=True)

    # Metadata
    industry = Column(String(100), nullable=True)
    market_cap = Column(Float, nullable=True)
    pe_ratio = Column(Float, nullable=True)
    pb_ratio = Column(Float, nullable=True)

    # Status
    is_active = Column(Boolean, default=True)
    last_updated = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (Index("ix_stocks_market_ticker", "market_id", "ticker"),)


class KLine(Base):
    """K-line (candlestick) data model."""

    __tablename__ = "klines"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String(20), nullable=False, index=True)
    date = Column(DateTime, nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=True)
    amount = Column(Float, nullable=True)
    amplitude = Column(Float, nullable=True)
    change_pct = Column(Float, nullable=True)
    change = Column(Float, nullable=True)
    turnover = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (Index("ix_klines_ticker_date", "ticker", "date", unique=True),)


# =============================================================================
# Configuration
# =============================================================================


class Config:
    """Initialization configuration."""

    def __init__(self):
        self.database_url = os.getenv(
            "ALPHAMATE_DATABASE_URL", "sqlite:///./data/alphamate.db"
        )
        # Convert async URL to sync for this script
        self.database_url = self.database_url.replace(
            "sqlite+aiosqlite://", "sqlite:///"
        )

        self.fetch_klines = os.getenv("INIT_FETCH_KLINES", "false").lower() == "true"
        self.kline_days = int(os.getenv("INIT_KLINE_DAYS", "180"))  # 6 months default
        self.top_stocks = int(os.getenv("INIT_TOP_STOCKS", "300"))  # Top 300 by market cap
        self.batch_size = int(os.getenv("INIT_BATCH_SIZE", "100"))
        self.delay_seconds = float(os.getenv("INIT_DELAY_SECONDS", "0.3"))

        # Ensure data directory exists
        data_dir = os.getenv("ALPHAMATE_DATA_DIR", "./data")
        Path(data_dir).mkdir(parents=True, exist_ok=True)


# =============================================================================
# Market Configuration Data
# =============================================================================

MARKET_CONFIGS = [
    {
        "id": "CN_SH",
        "name": "A股-上海",
        "currency": "CNY",
        "settlement": "T+1",
        "has_price_limit": True,
        "price_limit_pct": 0.10,
        "trading_hours": '[{"start": "09:30", "end": "11:30"}, {"start": "13:00", "end": "15:00"}]',
        "min_lot_size": 100,
        "stamp_duty_rate": 0.0005,
        "commission_rate": 0.00025,
        "data_source": "akshare",
        "broker_api": "qmt",
    },
    {
        "id": "CN_SZ",
        "name": "A股-深圳",
        "currency": "CNY",
        "settlement": "T+1",
        "has_price_limit": True,
        "price_limit_pct": 0.10,
        "trading_hours": '[{"start": "09:30", "end": "11:30"}, {"start": "13:00", "end": "15:00"}]',
        "min_lot_size": 100,
        "stamp_duty_rate": 0.0005,
        "commission_rate": 0.00025,
        "data_source": "akshare",
        "broker_api": "qmt",
    },
]


# =============================================================================
# Progress Reporter
# =============================================================================


class ProgressReporter:
    """Reports progress for long-running operations."""

    def __init__(self, total: int, description: str):
        self.total = total
        self.current = 0
        self.description = description
        self.start_time = time.time()
        self.errors = []

    def update(self, count: int = 1):
        self.current += count
        self._print_progress()

    def add_error(self, message: str):
        self.errors.append(message)

    def _print_progress(self):
        percent = (self.current / self.total) * 100 if self.total > 0 else 0
        elapsed = time.time() - self.start_time
        rate = self.current / elapsed if elapsed > 0 else 0
        eta = (self.total - self.current) / rate if rate > 0 else 0

        bar_length = 40
        filled = int(bar_length * self.current // self.total) if self.total > 0 else 0
        bar = "=" * filled + "-" * (bar_length - filled)

        sys.stdout.write(
            f"\r{self.description}: [{bar}] {self.current}/{self.total} "
            f"({percent:.1f}%) | {rate:.1f}/s | ETA: {eta:.0f}s"
        )
        sys.stdout.flush()

        if self.current >= self.total:
            print()

    def complete(self):
        elapsed = time.time() - self.start_time
        logger.info(
            f"{self.description} completed: {self.current}/{self.total} items "
            f"in {elapsed:.1f}s ({len(self.errors)} errors)"
        )
        if self.errors and len(self.errors) <= 10:
            for error in self.errors:
                logger.warning(f"  - {error}")
        elif self.errors:
            logger.warning(f"  ... and {len(self.errors) - 10} more errors")


# =============================================================================
# Utility Functions
# =============================================================================


def _safe_float(value) -> Optional[float]:
    """Safely convert value to float."""
    if pd.isna(value) or value is None or value == "":
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def determine_market(ticker: str) -> str:
    """Determine market ID based on stock ticker."""
    if ticker.startswith(("6", "9")):
        return "CN_SH"
    else:
        return "CN_SZ"


# =============================================================================
# Initialization Functions
# =============================================================================


def init_markets(session) -> int:
    """Initialize market configurations."""
    logger.info("Initializing market configurations...")
    count = 0

    for config in MARKET_CONFIGS:
        existing = session.query(Market).filter_by(id=config["id"]).first()
        if existing:
            for key, value in config.items():
                setattr(existing, key, value)
            existing.updated_at = datetime.utcnow()
            logger.info(f"  Updated market: {config['id']} ({config['name']})")
        else:
            market = Market(**config)
            session.add(market)
            logger.info(f"  Created market: {config['id']} ({config['name']})")
        count += 1

    session.commit()
    logger.info(f"Market initialization complete: {count} markets configured")
    return count


def fetch_all_stocks() -> pd.DataFrame:
    """Fetch all A-share stocks from AkShare."""
    logger.info("Fetching all A-share stocks from AkShare...")
    try:
        df = ak.stock_zh_a_spot_em()
        logger.info(f"  Retrieved {len(df)} stocks from AkShare")
        return df
    except Exception as e:
        logger.error(f"Failed to fetch stocks from AkShare: {e}")
        raise


def init_stocks(session, df: pd.DataFrame) -> int:
    """Initialize stock records from AkShare data."""
    logger.info("Initializing stock records...")
    progress = ProgressReporter(len(df), "Stocks")

    count = 0
    batch_size = 500

    for i, row in df.iterrows():
        try:
            ticker = str(row.get("代码", "")).strip()
            if not ticker:
                continue

            market_id = determine_market(ticker)

            stock_data = {
                "ticker": ticker,
                "name": str(row.get("名称", "")),
                "market_id": market_id,
                "price": _safe_float(row.get("最新价")),
                "change_pct": _safe_float(row.get("涨跌幅")),
                "change": _safe_float(row.get("涨跌额")),
                "volume": _safe_float(row.get("成交量")),
                "amount": _safe_float(row.get("成交额")),
                "high": _safe_float(row.get("最高")),
                "low": _safe_float(row.get("最低")),
                "open": _safe_float(row.get("今开")),
                "prev_close": _safe_float(row.get("昨收")),
                "pe_ratio": _safe_float(row.get("市盈率-动态")),
                "pb_ratio": _safe_float(row.get("市净率")),
                "market_cap": _safe_float(row.get("总市值")),
                "is_active": True,
                "last_updated": datetime.utcnow(),
            }

            existing = session.query(Stock).filter_by(ticker=ticker).first()
            if existing:
                for key, value in stock_data.items():
                    if key != "ticker":
                        setattr(existing, key, value)
            else:
                stock = Stock(**stock_data)
                session.add(stock)

            count += 1

            if count % batch_size == 0:
                session.commit()

        except Exception as e:
            progress.add_error(f"Error processing stock {ticker}: {e}")

        progress.update()

    session.commit()
    progress.complete()

    logger.info(f"Stock initialization complete: {count} stocks processed")
    return count


def fetch_stock_klines(
    ticker: str, days: int = 365, adjust: str = "qfq"
) -> Optional[pd.DataFrame]:
    """Fetch historical K-line data for a stock."""
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)

        df = ak.stock_zh_a_hist(
            symbol=ticker,
            period="daily",
            start_date=start_date.strftime("%Y%m%d"),
            end_date=end_date.strftime("%Y%m%d"),
            adjust=adjust,
        )
        return df
    except Exception as e:
        logger.debug(f"Failed to fetch K-lines for {ticker}: {e}")
        return None


def init_klines(session, config: Config, stocks: list) -> int:
    """Initialize historical K-line data for all stocks."""
    logger.info(f"Fetching historical K-lines for {len(stocks)} stocks...")
    logger.info(f"  Period: {config.kline_days} days")
    logger.info(f"  Delay between requests: {config.delay_seconds}s")
    logger.info("  This may take 10-30 minutes...")

    progress = ProgressReporter(len(stocks), "K-lines")
    total_klines = 0
    batch_data = []

    for i, ticker in enumerate(stocks):
        try:
            df = fetch_stock_klines(ticker, config.kline_days)

            if df is not None and not df.empty:
                for _, row in df.iterrows():
                    kline_data = {
                        "ticker": ticker,
                        "date": pd.to_datetime(row.get("日期")),
                        "open": _safe_float(row.get("开盘")),
                        "high": _safe_float(row.get("最高")),
                        "low": _safe_float(row.get("最低")),
                        "close": _safe_float(row.get("收盘")),
                        "volume": _safe_float(row.get("成交量")),
                        "amount": _safe_float(row.get("成交额")),
                        "amplitude": _safe_float(row.get("振幅")),
                        "change_pct": _safe_float(row.get("涨跌幅")),
                        "change": _safe_float(row.get("涨跌额")),
                        "turnover": _safe_float(row.get("换手率")),
                    }

                    if all(
                        kline_data.get(k) is not None
                        for k in ["open", "high", "low", "close"]
                    ):
                        batch_data.append(kline_data)

                total_klines += len(df)

            if len(batch_data) >= 1000:
                _bulk_insert_klines(session, batch_data)
                batch_data = []

            if config.delay_seconds > 0:
                time.sleep(config.delay_seconds)

        except Exception as e:
            progress.add_error(f"Error fetching K-lines for {ticker}: {e}")

        progress.update()

    if batch_data:
        _bulk_insert_klines(session, batch_data)

    session.commit()
    progress.complete()

    logger.info(f"K-line initialization complete: {total_klines} records")
    return total_klines


def _bulk_insert_klines(session, klines: list):
    """Bulk insert K-line records with conflict handling."""
    for kline_data in klines:
        try:
            existing = (
                session.query(KLine)
                .filter_by(ticker=kline_data["ticker"], date=kline_data["date"])
                .first()
            )

            if existing:
                for key, value in kline_data.items():
                    setattr(existing, key, value)
            else:
                kline = KLine(**kline_data)
                session.add(kline)
        except Exception as e:
            logger.debug(f"Error inserting K-line: {e}")

    session.commit()


# =============================================================================
# Main Entry Point
# =============================================================================


def main():
    """Main initialization function."""
    logger.info("=" * 60)
    logger.info("  AlphaMate Data Initialization")
    logger.info("=" * 60)

    config = Config()

    logger.info(f"Database: {config.database_url}")
    logger.info(f"Fetch K-lines: {config.fetch_klines}")
    if config.fetch_klines:
        logger.info(f"K-line period: {config.kline_days} days")
        logger.info(f"Top stocks: {config.top_stocks} (0=all)")

    # Create database engine
    engine = create_engine(config.database_url, echo=False)

    # Create tables
    logger.info("Creating database tables...")
    Base.metadata.create_all(engine)

    # Create session
    Session = sessionmaker(bind=engine)
    session = Session()

    start_time = time.time()

    try:
        # Step 1: Initialize markets
        init_markets(session)

        # Step 2: Fetch and initialize stocks
        df = fetch_all_stocks()
        init_stocks(session, df)

        # Step 3: Optionally fetch K-lines for top stocks
        if config.fetch_klines:
            # Get top stocks by market cap
            query = session.query(Stock.ticker, Stock.market_cap).filter_by(is_active=True)
            query = query.filter(Stock.market_cap.isnot(None))
            query = query.order_by(Stock.market_cap.desc())

            if config.top_stocks > 0:
                query = query.limit(config.top_stocks)
                logger.info(f"Fetching K-lines for top {config.top_stocks} stocks by market cap")
            else:
                logger.info("Fetching K-lines for all stocks")

            stocks = query.all()
            stock_tickers = [s.ticker for s in stocks]
            logger.info(f"Selected {len(stock_tickers)} stocks for K-line fetching")
            init_klines(session, config, stock_tickers)

        elapsed = time.time() - start_time
        logger.info("=" * 60)
        logger.info("  Initialization Complete!")
        logger.info(f"  Total time: {elapsed:.1f} seconds")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Initialization failed: {e}")
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    main()
