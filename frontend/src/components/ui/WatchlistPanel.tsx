"use client";

import { useEffect, useState, useCallback } from "react";
import { useWatchlistStore } from "@/stores/watchlist";
import { useAuthStore } from "@/stores/auth";
import type { WatchlistItem } from "@/lib/api";

// Auto-refresh interval (default 1 minute)
const REFRESH_INTERVAL_MS = 60 * 1000;

/**
 * Format large numbers with 万/亿 suffix
 */
function formatNumber(value: number | null): string {
  if (value === null || value === undefined) return "-";
  if (value >= 1e12) return `${(value / 1e12).toFixed(2)}万亿`;
  if (value >= 1e8) return `${(value / 1e8).toFixed(2)}亿`;
  if (value >= 1e4) return `${(value / 1e4).toFixed(2)}万`;
  return value.toFixed(2);
}

/**
 * Format percentage with 2 decimals
 */
function formatPercent(value: number | null): string {
  if (value === null || value === undefined) return "-";
  return `${value.toFixed(2)}%`;
}

/**
 * Format PE/PB ratio
 */
function formatRatio(value: number | null): string {
  if (value === null || value === undefined) return "-";
  return value.toFixed(2);
}

/**
 * Watchlist item row component
 */
function WatchlistItemRow({
  item,
  onRemove,
}: {
  item: WatchlistItem;
  onRemove: (ticker: string) => void;
}) {
  const changePctClass =
    item.change_pct !== null
      ? item.change_pct >= 0
        ? "text-green-400"
        : "text-red-400"
      : "text-gray-400";

  return (
    <div className="p-3 bg-gray-700/50 rounded hover:bg-gray-700 transition">
      {/* Row 1: Ticker, Name, Industry */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <span className="text-white font-medium">{item.ticker}</span>
          {item.name && (
            <span className="text-gray-400 text-sm truncate">{item.name}</span>
          )}
          {item.industry && (
            <span className="text-xs bg-gray-600 text-gray-300 px-1.5 py-0.5 rounded">
              {item.industry}
            </span>
          )}
        </div>
        <button
          onClick={() => onRemove(item.ticker)}
          className="ml-2 p-1 text-gray-400 hover:text-red-400 transition flex-shrink-0"
          title="Remove from watchlist"
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className="h-4 w-4"
            viewBox="0 0 20 20"
            fill="currentColor"
          >
            <path
              fillRule="evenodd"
              d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
              clipRule="evenodd"
            />
          </svg>
        </button>
      </div>

      {/* Row 2: Price, Change%, Volume, Turnover */}
      <div className="flex items-center gap-3 mt-1.5 text-sm">
        {item.price !== null ? (
          <span className="text-gray-200 font-medium">
            ¥{item.price.toFixed(2)}
          </span>
        ) : (
          <span className="text-gray-500">--</span>
        )}
        <span className={changePctClass}>
          {item.change_pct !== null
            ? `${item.change_pct >= 0 ? "+" : ""}${item.change_pct.toFixed(2)}%`
            : "--"}
        </span>
        <span className="text-gray-400">
          量:{formatNumber(item.volume)}
        </span>
        <span className="text-gray-400">
          换手:{formatPercent(item.turnover_rate)}
        </span>
      </div>

      {/* Row 3: PE, PB, Market Cap */}
      <div className="flex items-center gap-3 mt-1 text-xs text-gray-500">
        <span>PE:{formatRatio(item.pe_ratio)}</span>
        <span>PB:{formatRatio(item.pb_ratio)}</span>
        <span>市值:{formatNumber(item.market_cap)}</span>
      </div>

      {/* Notes (if any) */}
      {item.notes && (
        <p className="text-gray-500 text-xs mt-1.5 truncate border-t border-gray-600 pt-1.5">
          {item.notes}
        </p>
      )}
    </div>
  );
}

export function WatchlistPanel() {
  const { isAuthenticated } = useAuthStore();
  const { items, loading, error, fetchWatchlist, addStock, removeStock } =
    useWatchlistStore();
  const [newTicker, setNewTicker] = useState("");
  const [adding, setAdding] = useState(false);

  // Memoize fetchWatchlist to use in interval
  const refreshWatchlist = useCallback(() => {
    if (isAuthenticated) {
      fetchWatchlist();
    }
  }, [isAuthenticated, fetchWatchlist]);

  // Initial fetch and auto-refresh
  useEffect(() => {
    if (isAuthenticated) {
      fetchWatchlist();

      // Set up auto-refresh interval
      const interval = setInterval(refreshWatchlist, REFRESH_INTERVAL_MS);
      return () => clearInterval(interval);
    }
  }, [isAuthenticated, fetchWatchlist, refreshWatchlist]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTicker.trim()) return;

    setAdding(true);
    try {
      await addStock(newTicker.trim().toUpperCase());
      setNewTicker("");
    } catch {
      // Error handled by store
    } finally {
      setAdding(false);
    }
  };

  const handleRemove = async (ticker: string) => {
    try {
      await removeStock(ticker);
    } catch {
      // Error handled by store
    }
  };

  if (!isAuthenticated) {
    return (
      <div className="bg-gray-800 rounded-lg p-4">
        <h3 className="text-lg font-medium text-white mb-2">Watchlist</h3>
        <p className="text-gray-400 text-sm">Please login to view watchlist</p>
      </div>
    );
  }

  return (
    <div className="bg-gray-800 rounded-lg p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-medium text-white">Watchlist</h3>
        <span className="text-xs text-gray-500">
          Auto-refresh: {REFRESH_INTERVAL_MS / 1000}s
        </span>
      </div>

      {/* Error display */}
      {error && (
        <div className="bg-red-900/50 border border-red-500 text-red-300 px-3 py-2 rounded mb-4 text-sm">
          {error}
        </div>
      )}

      {/* Add stock form */}
      <form onSubmit={handleAdd} className="flex gap-2 mb-4">
        <input
          type="text"
          value={newTicker}
          onChange={(e) => setNewTicker(e.target.value)}
          placeholder="Stock code (e.g. 000001.SZ)"
          className="flex-1 px-3 py-2 bg-gray-700 border border-gray-600 rounded text-white text-sm focus:outline-none focus:border-blue-500"
        />
        <button
          type="submit"
          disabled={adding || !newTicker.trim()}
          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white rounded text-sm"
        >
          {adding ? "..." : "Add"}
        </button>
      </form>

      {/* Watchlist items */}
      {loading && items.length === 0 ? (
        <p className="text-gray-400 text-sm">Loading...</p>
      ) : items.length === 0 ? (
        <p className="text-gray-400 text-sm">No stocks in watchlist</p>
      ) : (
        <div className="space-y-2 max-h-[500px] overflow-y-auto">
          {items.map((item) => (
            <WatchlistItemRow
              key={item.ticker}
              item={item}
              onRemove={handleRemove}
            />
          ))}
        </div>
      )}
    </div>
  );
}
