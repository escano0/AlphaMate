"""KlineCache - Three-tier cache for K-line data.

Provides caching for historical K-line data with:
- L1: Memory (1 hour)
- L2: Redis (24 hours)
- L3: SQLite (permanent)
"""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy import select, and_
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models.cache import StockKline
from app.services.cache.unicache import UniCache
from app.services.data.akshare_client import AkShareClient


@dataclass
class KlineData:
    """Single K-line bar data."""

    ticker: str
    period: str  # daily/weekly/monthly
    date: str  # YYYY-MM-DD
    open: float
    close: float
    high: float
    low: float
    volume: float
    amount: float
    change_pct: float


class KlineCache(UniCache[list[KlineData]]):
    """Three-tier cache for K-line data.

    TTL Configuration:
    - L1: 1 hour (K-line data changes infrequently)
    - L2: 24 hours
    - L3: Permanent

    Key format: {ticker}_{period}_{limit}
    """

    L1_TTL_SECONDS = 3600  # 1 hour
    L1_TTL_TRADING = 3600  # Same for trading (K-line doesn't change intraday)
    L2_TTL_SECONDS = 86400  # 24 hours
    REDIS_KEY_PREFIX = "alphamate:kline"

    def __init__(
        self,
        redis_client=None,
        db_session_factory=None,
        trading_checker=None,
        akshare_client: Optional[AkShareClient] = None,
    ):
        """Initialize KlineCache.

        Args:
            redis_client: Redis async client
            db_session_factory: SQLAlchemy async session factory
            trading_checker: ATradingTimeChecker instance
            akshare_client: AkShare client for API calls
        """
        super().__init__(redis_client, db_session_factory, trading_checker)
        self._akshare = akshare_client or AkShareClient()

    def _parse_key(self, key: str) -> tuple[str, str, int]:
        """Parse cache key into components.

        Args:
            key: Cache key in format {ticker}_{period}_{limit}

        Returns:
            Tuple of (ticker, period, limit)
        """
        parts = key.split("_")
        if len(parts) >= 3:
            ticker = parts[0]
            period = parts[1]
            limit = int(parts[2])
        elif len(parts) == 2:
            ticker = parts[0]
            period = parts[1]
            limit = 100
        else:
            ticker = key
            period = "daily"
            limit = 100

        return ticker, period, limit

    @staticmethod
    def make_key(ticker: str, period: str = "daily", limit: int = 100) -> str:
        """Create cache key from components."""
        return f"{ticker}_{period}_{limit}"

    async def _l3_get(self, key: str) -> Optional[list[KlineData]]:
        """Load K-lines from L3 database."""
        if self._db_session_factory is None:
            return None

        ticker, period, limit = self._parse_key(key)

        try:
            async with self._db_session_factory() as session:
                stmt = (
                    select(StockKline)
                    .where(
                        and_(
                            StockKline.ticker == ticker,
                            StockKline.period == period,
                        )
                    )
                    .order_by(StockKline.date.desc())
                    .limit(limit)
                )

                result = await session.execute(stmt)
                rows = result.scalars().all()

                if not rows:
                    return None

                # Convert to KlineData list, sorted by date ascending
                klines = [
                    KlineData(
                        ticker=row.ticker,
                        period=row.period,
                        date=row.date,
                        open=row.open,
                        close=row.close,
                        high=row.high,
                        low=row.low,
                        volume=row.volume,
                        amount=row.amount,
                        change_pct=row.change_pct,
                    )
                    for row in reversed(rows)
                ]

                return klines
        except Exception as e:
            print(f"L3 get error for {key}: {e}")
            return None

    async def _l3_set(self, key: str, value: list[KlineData]) -> None:
        """Save K-lines to L3 database using upsert."""
        if self._db_session_factory is None:
            return

        if not value:
            return

        try:
            async with self._db_session_factory() as session:
                for kline in value:
                    stmt = sqlite_insert(StockKline).values(
                        ticker=kline.ticker,
                        period=kline.period,
                        date=kline.date,
                        open=kline.open,
                        close=kline.close,
                        high=kline.high,
                        low=kline.low,
                        volume=kline.volume,
                        amount=kline.amount,
                        change_pct=kline.change_pct,
                    )

                    stmt = stmt.on_conflict_do_update(
                        index_elements=["ticker", "period", "date"],
                        set_={
                            "open": stmt.excluded.open,
                            "close": stmt.excluded.close,
                            "high": stmt.excluded.high,
                            "low": stmt.excluded.low,
                            "volume": stmt.excluded.volume,
                            "amount": stmt.excluded.amount,
                            "change_pct": stmt.excluded.change_pct,
                        },
                    )

                    await session.execute(stmt)

                await session.commit()
        except Exception as e:
            print(f"L3 set error for {key}: {e}")

    async def _fetch_from_api(self, key: str) -> Optional[list[KlineData]]:
        """Fetch K-lines from AkShare API."""
        ticker, period, limit = self._parse_key(key)

        try:
            klines_list = self._akshare.get_klines(
                ticker=ticker,
                period=period,
                limit=limit,
            )

            if not klines_list:
                return None

            return [
                KlineData(
                    ticker=ticker,
                    period=period,
                    date=k["date"],
                    open=k["open"],
                    close=k["close"],
                    high=k["high"],
                    low=k["low"],
                    volume=k["volume"],
                    amount=k["amount"],
                    change_pct=k["change_pct"],
                )
                for k in klines_list
            ]
        except Exception as e:
            print(f"API fetch error for {key}: {e}")
            return None

    def _serialize(self, value: list[KlineData]) -> str:
        """Serialize K-lines for Redis storage."""
        return json.dumps(
            [
                {
                    "ticker": k.ticker,
                    "period": k.period,
                    "date": k.date,
                    "open": k.open,
                    "close": k.close,
                    "high": k.high,
                    "low": k.low,
                    "volume": k.volume,
                    "amount": k.amount,
                    "change_pct": k.change_pct,
                }
                for k in value
            ]
        )

    def _deserialize(self, data: str) -> list[KlineData]:
        """Deserialize K-lines from Redis storage."""
        items = json.loads(data)
        return [
            KlineData(
                ticker=k["ticker"],
                period=k["period"],
                date=k["date"],
                open=k["open"],
                close=k["close"],
                high=k["high"],
                low=k["low"],
                volume=k["volume"],
                amount=k["amount"],
                change_pct=k["change_pct"],
            )
            for k in items
        ]
