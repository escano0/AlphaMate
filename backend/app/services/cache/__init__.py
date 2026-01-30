"""UniCache - Three-tier caching system for AlphaMate.

This module provides a unified caching abstraction layer with:
- L1: In-memory cache (fast, short TTL)
- L2: Redis cache (distributed, medium TTL)
- L3: SQLite persistent storage (permanent)
"""

from app.services.cache.unicache import UniCache, CacheEntry
from app.services.cache.trading_time import ATradingTimeChecker
from app.services.cache.quote_cache import QuoteCache, QuoteData
from app.services.cache.kline_cache import KlineCache, KlineData
from app.services.cache.stock_info_cache import StockInfoCache, StockInfoData
from app.services.cache.cache_manager import CacheManager, get_cache_manager
from app.services.cache.watchlist_refresher import WatchlistRefresher, get_watchlist_refresher

__all__ = [
    # Base classes
    "UniCache",
    "CacheEntry",
    "ATradingTimeChecker",
    # Concrete caches
    "QuoteCache",
    "QuoteData",
    "KlineCache",
    "KlineData",
    "StockInfoCache",
    "StockInfoData",
    # Managers
    "CacheManager",
    "get_cache_manager",
    "WatchlistRefresher",
    "get_watchlist_refresher",
]
