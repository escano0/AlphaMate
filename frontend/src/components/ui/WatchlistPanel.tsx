"use client";

import { useEffect, useState } from "react";
import { useWatchlistStore } from "@/stores/watchlist";
import { useAuthStore } from "@/stores/auth";

export function WatchlistPanel() {
  const { isAuthenticated } = useAuthStore();
  const { items, loading, error, fetchWatchlist, addStock, removeStock } = useWatchlistStore();
  const [newTicker, setNewTicker] = useState("");
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    if (isAuthenticated) {
      fetchWatchlist();
    }
  }, [isAuthenticated, fetchWatchlist]);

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
      <h3 className="text-lg font-medium text-white mb-4">Watchlist</h3>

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
      {loading ? (
        <p className="text-gray-400 text-sm">Loading...</p>
      ) : items.length === 0 ? (
        <p className="text-gray-400 text-sm">No stocks in watchlist</p>
      ) : (
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {items.map((item) => (
            <div
              key={item.ticker}
              className="flex items-center justify-between p-3 bg-gray-700/50 rounded hover:bg-gray-700 transition"
            >
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <span className="text-white font-medium">{item.ticker}</span>
                  {item.name && (
                    <span className="text-gray-400 text-sm">{item.name}</span>
                  )}
                </div>
                {item.price !== null && (
                  <div className="flex items-center gap-2 mt-1">
                    <span className="text-gray-300 text-sm">
                      ¥{item.price.toFixed(2)}
                    </span>
                    {item.change_pct !== null && (
                      <span
                        className={`text-sm ${
                          item.change_pct >= 0 ? "text-green-400" : "text-red-400"
                        }`}
                      >
                        {item.change_pct >= 0 ? "+" : ""}
                        {item.change_pct.toFixed(2)}%
                      </span>
                    )}
                  </div>
                )}
                {item.notes && (
                  <p className="text-gray-500 text-xs mt-1 truncate">
                    {item.notes}
                  </p>
                )}
              </div>
              <button
                onClick={() => handleRemove(item.ticker)}
                className="ml-2 p-1 text-gray-400 hover:text-red-400 transition"
                title="Remove from watchlist"
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  className="h-5 w-5"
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
          ))}
        </div>
      )}
    </div>
  );
}
