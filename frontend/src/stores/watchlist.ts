/**
 * Watchlist Store - 自选股状态管理
 */

import { create } from "zustand";
import {
  getWatchlist,
  addToWatchlist,
  removeFromWatchlist,
  updateWatchlistItem,
  type WatchlistItem,
} from "@/lib/api";

interface WatchlistState {
  // Data
  items: WatchlistItem[];

  // Status
  loading: boolean;
  error: string | null;
  lastUpdated: string | null;

  // Actions
  fetchWatchlist: () => Promise<void>;
  addStock: (ticker: string, notes?: string) => Promise<void>;
  removeStock: (ticker: string) => Promise<void>;
  updateStock: (ticker: string, updates: Partial<WatchlistItem>) => Promise<void>;
  clearError: () => void;
}

export const useWatchlistStore = create<WatchlistState>((set, get) => ({
  // Initial data
  items: [],

  // Initial status
  loading: false,
  error: null,
  lastUpdated: null,

  // Fetch watchlist from server
  fetchWatchlist: async () => {
    set({ loading: true, error: null });
    try {
      const response = await getWatchlist();
      set({
        items: response.items,
        loading: false,
        lastUpdated: new Date().toISOString(),
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "获取自选股列表失败",
      });
    }
  },

  // Add stock to watchlist
  addStock: async (ticker: string, notes?: string) => {
    set({ loading: true, error: null });
    try {
      const newItem = await addToWatchlist(ticker, notes);
      const { items } = get();
      set({
        items: [...items, newItem],
        loading: false,
        lastUpdated: new Date().toISOString(),
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "添加自选股失败",
      });
      throw error;
    }
  },

  // Remove stock from watchlist
  removeStock: async (ticker: string) => {
    set({ loading: true, error: null });
    try {
      await removeFromWatchlist(ticker);
      const { items } = get();
      set({
        items: items.filter((item) => item.ticker !== ticker),
        loading: false,
        lastUpdated: new Date().toISOString(),
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "删除自选股失败",
      });
      throw error;
    }
  },

  // Update watchlist item
  updateStock: async (ticker: string, updates: Partial<WatchlistItem>) => {
    set({ loading: true, error: null });
    try {
      const updatedItem = await updateWatchlistItem(ticker, updates);
      const { items } = get();
      const index = items.findIndex((item) => item.ticker === ticker);
      if (index >= 0) {
        const newItems = [...items];
        newItems[index] = updatedItem;
        set({
          items: newItems,
          loading: false,
          lastUpdated: new Date().toISOString(),
        });
      }
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "更新自选股失败",
      });
      throw error;
    }
  },

  // Clear error message
  clearError: () => set({ error: null }),
}));

// Selectors
export const selectWatchlistItems = (state: WatchlistState) => state.items;
export const selectWatchlistLoading = (state: WatchlistState) => state.loading;
export const selectWatchlistError = (state: WatchlistState) => state.error;

export const selectWatchlistItemByTicker = (ticker: string) => (state: WatchlistState) =>
  state.items.find((item) => item.ticker === ticker);

export const selectIsInWatchlist = (ticker: string) => (state: WatchlistState) =>
  state.items.some((item) => item.ticker === ticker);
