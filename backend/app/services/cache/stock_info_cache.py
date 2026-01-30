"""StockInfoCache - Three-tier cache for stock basic information.

Provides caching for stock info (name, industry) with:
- L1: Memory (24 hours)
- L2: Redis (1 week)
- L3: SQLite (permanent)
"""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models.cache import StockInfo
from app.services.cache.unicache import UniCache
from app.services.data.akshare_client import AkShareClient


@dataclass
class StockInfoData:
    """Stock basic information."""

    ticker: str
    name: str
    industry: Optional[str] = None
    extra_data: Optional[dict] = None
    updated_at: datetime = None

    def __post_init__(self):
        if self.updated_at is None:
            self.updated_at = datetime.now()


class StockInfoCache(UniCache[StockInfoData]):
    """Three-tier cache for stock basic information.

    TTL Configuration:
    - L1: 24 hours (stock info is relatively static)
    - L2: 1 week
    - L3: Permanent
    """

    L1_TTL_SECONDS = 86400  # 24 hours
    L1_TTL_TRADING = 86400  # Same for trading (info doesn't change)
    L2_TTL_SECONDS = 604800  # 1 week
    REDIS_KEY_PREFIX = "alphamate:stockinfo"

    def __init__(
        self,
        redis_client=None,
        db_session_factory=None,
        trading_checker=None,
        akshare_client: Optional[AkShareClient] = None,
    ):
        """Initialize StockInfoCache.

        Args:
            redis_client: Redis async client
            db_session_factory: SQLAlchemy async session factory
            trading_checker: ATradingTimeChecker instance
            akshare_client: AkShare client for API calls
        """
        super().__init__(redis_client, db_session_factory, trading_checker)
        self._akshare = akshare_client or AkShareClient()

    async def _l3_get(self, key: str) -> Optional[StockInfoData]:
        """Load stock info from L3 database."""
        if self._db_session_factory is None:
            return None

        try:
            async with self._db_session_factory() as session:
                stmt = select(StockInfo).where(StockInfo.ticker == key)
                result = await session.execute(stmt)
                info = result.scalar_one_or_none()

                if info is None:
                    return None

                # Parse extra_data JSON if present
                extra_data = None
                if info.extra_data:
                    try:
                        extra_data = json.loads(info.extra_data)
                    except json.JSONDecodeError:
                        pass

                return StockInfoData(
                    ticker=info.ticker,
                    name=info.name,
                    industry=info.industry,
                    extra_data=extra_data,
                    updated_at=info.updated_at,
                )
        except Exception as e:
            print(f"L3 get error for {key}: {e}")
            return None

    async def _l3_set(self, key: str, value: StockInfoData) -> None:
        """Save stock info to L3 database using upsert."""
        if self._db_session_factory is None:
            return

        try:
            # Serialize extra_data to JSON string
            extra_data_str = None
            if value.extra_data:
                extra_data_str = json.dumps(value.extra_data)

            async with self._db_session_factory() as session:
                stmt = sqlite_insert(StockInfo).values(
                    ticker=value.ticker,
                    name=value.name,
                    industry=value.industry,
                    extra_data=extra_data_str,
                )

                stmt = stmt.on_conflict_do_update(
                    index_elements=["ticker"],
                    set_={
                        "name": stmt.excluded.name,
                        "industry": stmt.excluded.industry,
                        "extra_data": stmt.excluded.extra_data,
                    },
                )

                await session.execute(stmt)
                await session.commit()
        except Exception as e:
            print(f"L3 set error for {key}: {e}")

    async def _fetch_from_api(self, key: str) -> Optional[StockInfoData]:
        """Fetch stock info from AkShare API."""
        try:
            # Get basic info (name)
            name = self._akshare.get_stock_name(key)
            if name is None:
                return None

            # Get industry info
            industry = self._akshare.get_stock_industry(key)

            return StockInfoData(
                ticker=key,
                name=name,
                industry=industry,
            )
        except Exception as e:
            print(f"API fetch error for {key}: {e}")
            return None

    def _serialize(self, value: StockInfoData) -> str:
        """Serialize StockInfoData for Redis storage."""
        return json.dumps(
            {
                "ticker": value.ticker,
                "name": value.name,
                "industry": value.industry,
                "extra_data": value.extra_data,
                "updated_at": (
                    value.updated_at.isoformat() if value.updated_at else None
                ),
            }
        )

    def _deserialize(self, data: str) -> StockInfoData:
        """Deserialize StockInfoData from Redis storage."""
        d = json.loads(data)
        updated_at = d.get("updated_at")
        if updated_at:
            updated_at = datetime.fromisoformat(updated_at)

        return StockInfoData(
            ticker=d["ticker"],
            name=d["name"],
            industry=d.get("industry"),
            extra_data=d.get("extra_data"),
            updated_at=updated_at,
        )
