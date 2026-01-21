/**
 * Portfolio Store - 持仓状态管理
 */

import { create } from "zustand";
import {
  getPortfolio,
  type PortfolioResponse,
  type PortfolioSummary,
  type Position,
} from "@/lib/api";

interface PortfolioState {
  // 数据
  portfolio: PortfolioResponse | null;
  summary: PortfolioSummary | null;
  positions: Position[];

  // 状态
  loading: boolean;
  error: string | null;
  lastUpdated: string | null;

  // 操作
  fetchPortfolio: () => Promise<void>;
  updatePosition: (ticker: string, updates: Partial<Position>) => void;
  clearError: () => void;
}

export const usePortfolioStore = create<PortfolioState>((set, get) => ({
  // 初始数据
  portfolio: null,
  summary: null,
  positions: [],

  // 初始状态
  loading: false,
  error: null,
  lastUpdated: null,

  // 获取持仓数据
  fetchPortfolio: async () => {
    set({ loading: true, error: null });

    try {
      const data = await getPortfolio();
      set({
        portfolio: data,
        summary: data.summary,
        positions: data.positions,
        loading: false,
        lastUpdated: new Date().toISOString(),
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "获取持仓失败",
      });
    }
  },

  // 更新单个持仓 (用于实时推送)
  updatePosition: (ticker: string, updates: Partial<Position>) => {
    const { positions } = get();
    const index = positions.findIndex((p) => p.ticker === ticker);

    if (index >= 0) {
      const newPositions = [...positions];
      newPositions[index] = { ...newPositions[index], ...updates };
      set({ positions: newPositions });
    }
  },

  // 清除错误
  clearError: () => set({ error: null }),
}));

// 选择器
export const selectTotalValue = (state: PortfolioState) =>
  state.summary?.total_value ?? 0;

export const selectTodayPnL = (state: PortfolioState) =>
  state.summary?.today_profit_loss ?? 0;

export const selectTodayPnLPct = (state: PortfolioState) =>
  state.summary?.today_profit_loss_pct ?? 0;

export const selectPositionByTicker = (ticker: string) => (state: PortfolioState) =>
  state.positions.find((p) => p.ticker === ticker);
