/**
 * Decisions Store - AI决策状态管理
 */

import { create } from "zustand";
import {
  getDecisions,
  getDecision,
  approveDecision,
  rejectDecision,
  type Decision,
  type DecisionsResponse,
} from "@/lib/api";

interface DecisionsState {
  // 数据
  decisions: Decision[];
  currentDecision: Decision | null;
  pendingDecisions: Decision[];

  // 分页
  total: number;
  page: number;
  pageSize: number;

  // 状态
  loading: boolean;
  error: string | null;
  lastUpdated: string | null;

  // 操作
  fetchDecisions: (params?: { page?: number; status?: string }) => Promise<void>;
  fetchDecision: (id: string) => Promise<void>;
  approve: (id: string) => Promise<void>;
  reject: (id: string, reason?: string) => Promise<void>;
  addDecision: (decision: Decision) => void;
  clearError: () => void;
}

export const useDecisionsStore = create<DecisionsState>((set, get) => ({
  // 初始数据
  decisions: [],
  currentDecision: null,
  pendingDecisions: [],

  // 分页
  total: 0,
  page: 1,
  pageSize: 10,

  // 初始状态
  loading: false,
  error: null,
  lastUpdated: null,

  // 获取决策列表
  fetchDecisions: async (params) => {
    set({ loading: true, error: null });

    try {
      const data = await getDecisions({
        page: params?.page ?? get().page,
        page_size: get().pageSize,
        status: params?.status,
      });

      const pending = data.decisions.filter(
        (d) => d.risk_decision === "PENDING" || !d.risk_decision
      );

      set({
        decisions: data.decisions,
        pendingDecisions: pending,
        total: data.total,
        page: data.page,
        loading: false,
        lastUpdated: new Date().toISOString(),
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "获取决策失败",
      });
    }
  },

  // 获取单个决策
  fetchDecision: async (id: string) => {
    set({ loading: true, error: null });

    try {
      const decision = await getDecision(id);
      set({
        currentDecision: decision,
        loading: false,
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "获取决策详情失败",
      });
    }
  },

  // 批准决策
  approve: async (id: string) => {
    set({ loading: true, error: null });

    try {
      await approveDecision(id);

      // 更新本地状态
      const { decisions, pendingDecisions } = get();
      const updateDecision = (d: Decision) =>
        d.id === id
          ? { ...d, risk_decision: "APPROVED" as const, approved_at: new Date().toISOString() }
          : d;

      set({
        decisions: decisions.map(updateDecision),
        pendingDecisions: pendingDecisions.filter((d) => d.id !== id),
        currentDecision:
          get().currentDecision?.id === id
            ? updateDecision(get().currentDecision!)
            : get().currentDecision,
        loading: false,
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "批准决策失败",
      });
    }
  },

  // 拒绝决策
  reject: async (id: string, reason?: string) => {
    set({ loading: true, error: null });

    try {
      await rejectDecision(id, reason);

      // 更新本地状态
      const { decisions, pendingDecisions } = get();
      const updateDecision = (d: Decision) =>
        d.id === id
          ? { ...d, risk_decision: "REJECTED" as const, risk_comment: reason }
          : d;

      set({
        decisions: decisions.map(updateDecision),
        pendingDecisions: pendingDecisions.filter((d) => d.id !== id),
        currentDecision:
          get().currentDecision?.id === id
            ? updateDecision(get().currentDecision!)
            : get().currentDecision,
        loading: false,
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "拒绝决策失败",
      });
    }
  },

  // 添加新决策 (用于实时推送)
  addDecision: (decision: Decision) => {
    const { decisions, pendingDecisions } = get();

    // 检查是否已存在
    if (decisions.some((d) => d.id === decision.id)) {
      return;
    }

    set({
      decisions: [decision, ...decisions],
      pendingDecisions:
        decision.risk_decision === "PENDING" || !decision.risk_decision
          ? [decision, ...pendingDecisions]
          : pendingDecisions,
    });
  },

  // 清除错误
  clearError: () => set({ error: null }),
}));

// 选择器
export const selectPendingCount = (state: DecisionsState) =>
  state.pendingDecisions.length;

export const selectLatestDecision = (state: DecisionsState) =>
  state.decisions[0] ?? null;

export const selectDecisionById = (id: string) => (state: DecisionsState) =>
  state.decisions.find((d) => d.id === id);
