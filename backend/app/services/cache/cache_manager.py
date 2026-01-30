"""CacheManager - Singleton manager for all cache instances.

Provides centralized access to all cache types and handles initialization.
"""

from typing import Optional

from app.services.cache.quote_cache import QuoteCache
from app.services.cache.kline_cache import KlineCache
from app.services.cache.stock_info_cache import StockInfoCache
from app.services.cache.trading_time import ATradingTimeChecker
from app.services.data.akshare_client import AkShareClient


class CacheManager:
    """Singleton manager for all cache instances.

    Provides centralized access to:
    - quote_cache: For realtime stock quotes
    - kline_cache: For K-line historical data
    - stock_info_cache: For stock basic information

    Usage:
        cache_manager = get_cache_manager()
        await cache_manager.initialize()

        entry = await cache_manager.quote_cache.get("000001.SZ")
    """

    _instance: Optional["CacheManager"] = None

    def __init__(self):
        """Initialize CacheManager (use get_cache_manager() instead)."""
        self._initialized = False
        self._redis = None
        self._db_session_factory = None
        self._trading_checker: Optional[ATradingTimeChecker] = None
        self._akshare_client: Optional[AkShareClient] = None

        self._quote_cache: Optional[QuoteCache] = None
        self._kline_cache: Optional[KlineCache] = None
        self._stock_info_cache: Optional[StockInfoCache] = None

    @classmethod
    def get_instance(cls) -> "CacheManager":
        """Get singleton instance of CacheManager."""
        if cls._instance is None:
            cls._instance = CacheManager()
        return cls._instance

    async def initialize(
        self,
        redis_url: Optional[str] = None,
        db_session_factory=None,
        holidays: Optional[list[str]] = None,
    ) -> None:
        """Initialize all cache components.

        Args:
            redis_url: Redis connection URL (optional, L2 disabled if None)
            db_session_factory: SQLAlchemy async session factory
            holidays: List of holiday dates in 'YYYY-MM-DD' format
        """
        if self._initialized:
            return

        # Initialize Redis client if URL provided
        if redis_url:
            try:
                import redis.asyncio as redis

                self._redis = await redis.from_url(
                    redis_url,
                    encoding="utf-8",
                    decode_responses=True,
                )
                # Test connection
                await self._redis.ping()
                print(f"Redis connected: {redis_url}")
            except Exception as e:
                print(f"Redis connection failed: {e}")
                self._redis = None

        # Store session factory
        self._db_session_factory = db_session_factory

        # Initialize trading time checker
        self._trading_checker = ATradingTimeChecker(
            holidays=set(holidays) if holidays else None
        )

        # Initialize AkShare client
        self._akshare_client = AkShareClient()

        # Initialize all caches
        self._quote_cache = QuoteCache(
            redis_client=self._redis,
            db_session_factory=self._db_session_factory,
            trading_checker=self._trading_checker,
            akshare_client=self._akshare_client,
        )

        self._kline_cache = KlineCache(
            redis_client=self._redis,
            db_session_factory=self._db_session_factory,
            trading_checker=self._trading_checker,
            akshare_client=self._akshare_client,
        )

        self._stock_info_cache = StockInfoCache(
            redis_client=self._redis,
            db_session_factory=self._db_session_factory,
            trading_checker=self._trading_checker,
            akshare_client=self._akshare_client,
        )

        self._initialized = True
        print("CacheManager initialized")

    async def close(self) -> None:
        """Close all connections and clean up."""
        if self._redis:
            try:
                await self._redis.close()
                print("Redis connection closed")
            except Exception as e:
                print(f"Error closing Redis: {e}")

        self._initialized = False
        print("CacheManager closed")

    @property
    def is_initialized(self) -> bool:
        """Check if CacheManager is initialized."""
        return self._initialized

    @property
    def quote_cache(self) -> QuoteCache:
        """Get quote cache instance."""
        if self._quote_cache is None:
            raise RuntimeError("CacheManager not initialized. Call initialize() first.")
        return self._quote_cache

    @property
    def kline_cache(self) -> KlineCache:
        """Get K-line cache instance."""
        if self._kline_cache is None:
            raise RuntimeError("CacheManager not initialized. Call initialize() first.")
        return self._kline_cache

    @property
    def stock_info_cache(self) -> StockInfoCache:
        """Get stock info cache instance."""
        if self._stock_info_cache is None:
            raise RuntimeError("CacheManager not initialized. Call initialize() first.")
        return self._stock_info_cache

    @property
    def trading_checker(self) -> ATradingTimeChecker:
        """Get trading time checker instance."""
        if self._trading_checker is None:
            raise RuntimeError("CacheManager not initialized. Call initialize() first.")
        return self._trading_checker

    def is_trading_time(self) -> bool:
        """Check if current time is within trading hours."""
        if self._trading_checker is None:
            return False
        return self._trading_checker.is_trading_time()


def get_cache_manager() -> CacheManager:
    """Get the global CacheManager singleton.

    Returns:
        CacheManager instance
    """
    return CacheManager.get_instance()
