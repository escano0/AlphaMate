"""WatchlistRefresher - Background task for refreshing watchlist quotes.

Refreshes watchlist quotes at appropriate intervals:
- Trading hours: Every 30 seconds
- Non-trading hours: Every 10 minutes
"""

import asyncio
from datetime import datetime
from typing import Callable, Optional

from app.services.cache.cache_manager import get_cache_manager
from app.services.cache.trading_time import ATradingTimeChecker


class WatchlistRefresher:
    """Background refresher for watchlist quotes.

    Automatically refreshes quotes for configured tickers at appropriate
    intervals based on trading time.

    Usage:
        refresher = WatchlistRefresher()
        refresher.set_tickers(["000001.SZ", "600519.SH"])
        await refresher.start()

        # Later...
        await refresher.stop()
    """

    TRADING_INTERVAL = 30  # 30 seconds during trading
    NON_TRADING_INTERVAL = 600  # 10 minutes outside trading

    def __init__(
        self,
        trading_checker: Optional[ATradingTimeChecker] = None,
        on_refresh: Optional[Callable[[str, dict], None]] = None,
    ):
        """Initialize WatchlistRefresher.

        Args:
            trading_checker: Optional trading time checker (uses CacheManager's if None)
            on_refresh: Optional callback when a ticker is refreshed
        """
        self._trading_checker = trading_checker
        self._on_refresh = on_refresh
        self._tickers: set[str] = set()
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._last_refresh: dict[str, datetime] = {}

    def set_tickers(self, tickers: list[str]) -> None:
        """Set the list of tickers to refresh.

        Args:
            tickers: List of ticker symbols
        """
        self._tickers = set(tickers)

    def add_ticker(self, ticker: str) -> None:
        """Add a ticker to the refresh list.

        Args:
            ticker: Ticker symbol to add
        """
        self._tickers.add(ticker)

    def remove_ticker(self, ticker: str) -> None:
        """Remove a ticker from the refresh list.

        Args:
            ticker: Ticker symbol to remove
        """
        self._tickers.discard(ticker)
        self._last_refresh.pop(ticker, None)

    @property
    def tickers(self) -> list[str]:
        """Get current list of tickers."""
        return list(self._tickers)

    @property
    def is_running(self) -> bool:
        """Check if refresher is running."""
        return self._running

    def _get_trading_checker(self) -> ATradingTimeChecker:
        """Get trading time checker."""
        if self._trading_checker:
            return self._trading_checker

        try:
            cache_manager = get_cache_manager()
            if cache_manager.is_initialized:
                return cache_manager.trading_checker
        except Exception:
            pass

        # Fallback to new instance
        return ATradingTimeChecker()

    def _get_refresh_interval(self) -> int:
        """Get current refresh interval based on trading time."""
        checker = self._get_trading_checker()
        if checker.is_trading_time():
            return self.TRADING_INTERVAL
        return self.NON_TRADING_INTERVAL

    async def _refresh_ticker(self, ticker: str) -> None:
        """Refresh a single ticker.

        Args:
            ticker: Ticker symbol to refresh
        """
        try:
            cache_manager = get_cache_manager()
            if not cache_manager.is_initialized:
                print("CacheManager not initialized, skipping refresh")
                return

            entry = await cache_manager.quote_cache.refresh(ticker)

            self._last_refresh[ticker] = datetime.now()

            if entry and self._on_refresh:
                self._on_refresh(ticker, {
                    "price": entry.value.price,
                    "change_pct": entry.value.change_pct,
                    "source": entry.source,
                })

        except Exception as e:
            print(f"Error refreshing {ticker}: {e}")

    async def _refresh_all(self) -> None:
        """Refresh all tickers."""
        if not self._tickers:
            return

        for ticker in list(self._tickers):
            await self._refresh_ticker(ticker)
            # Small delay between tickers to avoid rate limiting
            await asyncio.sleep(0.1)

    async def _refresh_loop(self) -> None:
        """Main refresh loop."""
        while self._running:
            try:
                checker = self._get_trading_checker()

                if checker.is_trading_time():
                    # Trading hours: refresh all tickers
                    await self._refresh_all()
                    await asyncio.sleep(self.TRADING_INTERVAL)
                else:
                    # Non-trading hours: less frequent refresh
                    # But still check periodically if trading time starts
                    await self._refresh_all()
                    # Sleep in smaller chunks to detect trading time transition
                    for _ in range(self.NON_TRADING_INTERVAL // 60):
                        if not self._running:
                            break
                        if checker.is_trading_time():
                            # Trading started, switch to frequent refresh
                            break
                        await asyncio.sleep(60)

            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error in refresh loop: {e}")
                await asyncio.sleep(10)  # Brief pause on error

    async def start(self) -> None:
        """Start the background refresh task."""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._refresh_loop())
        print(f"WatchlistRefresher started with {len(self._tickers)} tickers")

    async def stop(self) -> None:
        """Stop the background refresh task."""
        if not self._running:
            return

        self._running = False

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        print("WatchlistRefresher stopped")

    async def refresh_now(self) -> None:
        """Trigger an immediate refresh of all tickers."""
        await self._refresh_all()

    def get_last_refresh(self, ticker: str) -> Optional[datetime]:
        """Get the last refresh time for a ticker.

        Args:
            ticker: Ticker symbol

        Returns:
            Last refresh datetime, or None if never refreshed
        """
        return self._last_refresh.get(ticker)


# Global refresher instance
_refresher: Optional[WatchlistRefresher] = None


def get_watchlist_refresher() -> WatchlistRefresher:
    """Get the global WatchlistRefresher instance."""
    global _refresher
    if _refresher is None:
        _refresher = WatchlistRefresher()
    return _refresher
