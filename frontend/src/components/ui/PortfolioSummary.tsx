"use client";

import { usePortfolioStore } from "@/stores/portfolio";
import { formatCurrency, formatPercent } from "@/lib/format";

export function PortfolioSummary() {
  const { summary, loading, error } = usePortfolioStore();

  if (loading && !summary) {
    return (
      <div className="card animate-pulse">
        <div className="h-24 bg-gray-200 dark:bg-gray-700 rounded"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="card bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800">
        <p className="text-red-600 dark:text-red-400">{error}</p>
      </div>
    );
  }

  if (!summary) {
    return (
      <div className="card">
        <p className="text-gray-500">暂无数据</p>
      </div>
    );
  }

  const todayPnLClass =
    summary.today_profit_loss >= 0 ? "text-profit" : "text-loss";

  return (
    <div className="card">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {/* 总资产 */}
        <div>
          <p className="text-sm text-gray-500 dark:text-gray-400">总资产</p>
          <p className="text-2xl font-bold text-gray-900 dark:text-white">
            {formatCurrency(summary.total_value)}
          </p>
        </div>

        {/* 今日盈亏 */}
        <div>
          <p className="text-sm text-gray-500 dark:text-gray-400">今日盈亏</p>
          <p className={`text-2xl font-bold ${todayPnLClass}`}>
            {summary.today_profit_loss >= 0 ? "+" : ""}
            {formatCurrency(summary.today_profit_loss)}
          </p>
          <p className={`text-sm ${todayPnLClass}`}>
            {summary.today_profit_loss_pct >= 0 ? "+" : ""}
            {formatPercent(summary.today_profit_loss_pct)}
          </p>
        </div>

        {/* 可用资金 */}
        <div>
          <p className="text-sm text-gray-500 dark:text-gray-400">可用资金</p>
          <p className="text-xl font-semibold text-gray-900 dark:text-white">
            {formatCurrency(summary.cash)}
          </p>
        </div>

        {/* 持仓数量 */}
        <div>
          <p className="text-sm text-gray-500 dark:text-gray-400">持仓数量</p>
          <p className="text-xl font-semibold text-gray-900 dark:text-white">
            {summary.position_count} 只
          </p>
        </div>
      </div>
    </div>
  );
}
