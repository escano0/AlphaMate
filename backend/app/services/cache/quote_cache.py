"""QuoteCache - Three-tier cache for stock quotes.

Provides caching for realtime stock quote data with:
- L1: Memory (30s trading / 10min non-trading)
- L2: Redis (1 hour)
- L3: SQLite (permanent)
"""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models.cache import StockQuote
from app.services.cache.unicache import UniCache
from app.services.data.akshare_client import AkShareClient


@dataclass
class QuoteData:
    """Quote data structure."""

    ticker: str
    name: Optional[str]
    price: float
    open: float
    high: float
    low: float
    pre_close: float
    volume: float
    amount: float
    change_pct: float
    change_amount: float
    turnover_rate: Optional[float]
    limit_up: float
    limit_down: float
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    market_cap: Optional[float] = None
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class QuoteCache(UniCache[QuoteData]):
    """Three-tier cache for stock quotes.

    TTL Configuration:
    - L1 Trading: 30 seconds
    - L1 Non-trading: 10 minutes
    - L2: 1 hour
    - L3: Permanent
    """

    L1_TTL_SECONDS = 600  # 10 minutes (non-trading)
    L1_TTL_TRADING = 30  # 30 seconds (trading)
    L2_TTL_SECONDS = 3600  # 1 hour
    REDIS_KEY_PREFIX = "alphamate:quote"

    def __init__(
        self,
        redis_client=None,
        db_session_factory=None,
        trading_checker=None,
        akshare_client: Optional[AkShareClient] = None,
    ):
        """Initialize QuoteCache.

        Args:
            redis_client: Redis async client
            db_session_factory: SQLAlchemy async session factory
            trading_checker: ATradingTimeChecker instance
            akshare_client: AkShare client for API calls
        """
        super().__init__(redis_client, db_session_factory, trading_checker)
        self._akshare = akshare_client or AkShareClient()

    async def _l3_get(self, key: str) -> Optional[QuoteData]:
        """Load quote from L3 database."""
        if self._db_session_factory is None:
            return None

        try:
            async with self._db_session_factory() as session:
                stmt = select(StockQuote).where(StockQuote.ticker == key)
                result = await session.execute(stmt)
                quote = result.scalar_one_or_none()

                if quote is None:
                    return None

                return QuoteData(
                    ticker=quote.ticker,
                    name=quote.name,
                    price=quote.price,
                    open=quote.open,
                    high=quote.high,
                    low=quote.low,
                    pre_close=quote.pre_close,
                    volume=quote.volume,
                    amount=quote.amount,
                    change_pct=quote.change_pct,
                    change_amount=quote.change_amount,
                    turnover_rate=quote.turnover_rate,
                    limit_up=quote.limit_up,
                    limit_down=quote.limit_down,
                    pe_ratio=quote.pe_ratio,
                    pb_ratio=quote.pb_ratio,
                    market_cap=quote.market_cap,
                    timestamp=quote.quote_time,
                )
        except Exception as e:
            print(f"L3 get error for {key}: {e}")
            return None

    async def _l3_set(self, key: str, value: QuoteData) -> None:
        """Save quote to L3 database using upsert."""
        if self._db_session_factory is None:
            return

        try:
            async with self._db_session_factory() as session:
                # Use SQLite upsert (INSERT OR REPLACE)
                stmt = sqlite_insert(StockQuote).values(
                    ticker=value.ticker,
                    name=value.name,
                    price=value.price,
                    open=value.open,
                    high=value.high,
                    low=value.low,
                    pre_close=value.pre_close,
                    volume=value.volume,
                    amount=value.amount,
                    change_pct=value.change_pct,
                    change_amount=value.change_amount,
                    turnover_rate=value.turnover_rate,
                    limit_up=value.limit_up,
                    limit_down=value.limit_down,
                    pe_ratio=value.pe_ratio,
                    pb_ratio=value.pb_ratio,
                    market_cap=value.market_cap,
                    quote_time=value.timestamp,
                )

                # On conflict, update all fields
                stmt = stmt.on_conflict_do_update(
                    index_elements=["ticker"],
                    set_={
                        "name": stmt.excluded.name,
                        "price": stmt.excluded.price,
                        "open": stmt.excluded.open,
                        "high": stmt.excluded.high,
                        "low": stmt.excluded.low,
                        "pre_close": stmt.excluded.pre_close,
                        "volume": stmt.excluded.volume,
                        "amount": stmt.excluded.amount,
                        "change_pct": stmt.excluded.change_pct,
                        "change_amount": stmt.excluded.change_amount,
                        "turnover_rate": stmt.excluded.turnover_rate,
                        "limit_up": stmt.excluded.limit_up,
                        "limit_down": stmt.excluded.limit_down,
                        "pe_ratio": stmt.excluded.pe_ratio,
                        "pb_ratio": stmt.excluded.pb_ratio,
                        "market_cap": stmt.excluded.market_cap,
                        "quote_time": stmt.excluded.quote_time,
                    },
                )

                await session.execute(stmt)
                await session.commit()
        except Exception as e:
            print(f"L3 set error for {key}: {e}")

    async def _fetch_from_api(self, key: str) -> Optional[QuoteData]:
        """Fetch quote from AkShare API."""
        try:
            quote_dict = self._akshare.get_realtime_quote(key)
            if quote_dict is None:
                return None

            return QuoteData(
                ticker=quote_dict["ticker"],
                name=quote_dict.get("name"),
                price=quote_dict["price"],
                open=quote_dict["open"],
                high=quote_dict["high"],
                low=quote_dict["low"],
                pre_close=quote_dict["pre_close"],
                volume=quote_dict["volume"],
                amount=quote_dict["amount"],
                change_pct=quote_dict["change_pct"],
                change_amount=quote_dict["change_amount"],
                turnover_rate=quote_dict.get("turnover_rate"),
                limit_up=quote_dict["limit_up"],
                limit_down=quote_dict["limit_down"],
                pe_ratio=quote_dict.get("pe_ratio"),
                pb_ratio=quote_dict.get("pb_ratio"),
                market_cap=quote_dict.get("market_cap"),
                timestamp=quote_dict.get("timestamp", datetime.now()),
            )
        except Exception as e:
            print(f"API fetch error for {key}: {e}")
            return None

    def _serialize(self, value: QuoteData) -> str:
        """Serialize QuoteData for Redis storage."""
        return json.dumps(
            {
                "ticker": value.ticker,
                "name": value.name,
                "price": value.price,
                "open": value.open,
                "high": value.high,
                "low": value.low,
                "pre_close": value.pre_close,
                "volume": value.volume,
                "amount": value.amount,
                "change_pct": value.change_pct,
                "change_amount": value.change_amount,
                "turnover_rate": value.turnover_rate,
                "limit_up": value.limit_up,
                "limit_down": value.limit_down,
                "pe_ratio": value.pe_ratio,
                "pb_ratio": value.pb_ratio,
                "market_cap": value.market_cap,
                "timestamp": value.timestamp.isoformat() if value.timestamp else None,
            }
        )

    def _deserialize(self, data: str) -> QuoteData:
        """Deserialize QuoteData from Redis storage."""
        d = json.loads(data)
        timestamp = d.get("timestamp")
        if timestamp:
            timestamp = datetime.fromisoformat(timestamp)

        return QuoteData(
            ticker=d["ticker"],
            name=d.get("name"),
            price=d["price"],
            open=d["open"],
            high=d["high"],
            low=d["low"],
            pre_close=d["pre_close"],
            volume=d["volume"],
            amount=d["amount"],
            change_pct=d["change_pct"],
            change_amount=d["change_amount"],
            turnover_rate=d.get("turnover_rate"),
            limit_up=d["limit_up"],
            limit_down=d["limit_down"],
            pe_ratio=d.get("pe_ratio"),
            pb_ratio=d.get("pb_ratio"),
            market_cap=d.get("market_cap"),
            timestamp=timestamp,
        )
