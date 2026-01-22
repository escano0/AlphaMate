"use client";

import { useEffect } from "react";
import { usePortfolioStore } from "@/stores/portfolio";
import { useDecisionsStore } from "@/stores/decisions";
import { useRealtime } from "@/hooks/useRealtime";
import {
  PortfolioSummary,
  PositionList,
  DecisionPanel,
  RiskStatus,
  QuotePanel,
  TradeList,
  NewsPanel,
  EquityCurve,
  WatchlistPanel,
} from "@/components/ui";

export default function DashboardPage() {
  const { fetchPortfolio } = usePortfolioStore();
  const { fetchDecisions } = useDecisionsStore();

  // Connect to WebSocket for realtime updates
  useRealtime();

  useEffect(() => {
    fetchPortfolio();
    fetchDecisions();

    // 每30秒刷新一次
    const interval = setInterval(() => {
      fetchPortfolio();
      fetchDecisions();
    }, 30000);

    return () => clearInterval(interval);
  }, [fetchPortfolio, fetchDecisions]);

  return (
    <div className="space-y-6">
      {/* 顶部摘要行 */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="lg:col-span-2">
          <PortfolioSummary />
        </div>
        <div>
          <RiskStatus />
        </div>
        <div>
          <QuotePanel />
        </div>
      </div>

      {/* 收益曲线 */}
      <div>
        <EquityCurve height={250} />
      </div>

      {/* 主要内容区 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* 持仓列表 */}
        <div className="lg:col-span-2">
          <div className="card">
            <h2 className="text-lg font-semibold mb-4">持仓列表</h2>
            <PositionList />
          </div>
        </div>

        {/* AI决策面板 */}
        <div>
          <DecisionPanel />
        </div>
      </div>

      {/* 底部区域 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* 交易记录 */}
        <div className="card">
          <h2 className="text-lg font-semibold mb-4">Recent Trades</h2>
          <TradeList limit={5} showPagination={false} />
        </div>

        {/* 新闻舆情 */}
        <NewsPanel />

        {/* Watchlist */}
        <WatchlistPanel />
      </div>
    </div>
  );
}
