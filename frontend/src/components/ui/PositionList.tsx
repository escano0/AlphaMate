"use client";

import { usePortfolioStore } from "@/stores/portfolio";
import { formatCurrency, formatPercent, formatNumber } from "@/lib/format";
import clsx from "clsx";

export function PositionList() {
  const { positions, loading } = usePortfolioStore();

  if (loading && positions.length === 0) {
    return (
      <div className="animate-pulse space-y-3">
        {[1, 2, 3].map((i) => (
          <div key={i} className="h-16 bg-gray-200 dark:bg-gray-700 rounded"></div>
        ))}
      </div>
    );
  }

  if (positions.length === 0) {
    return (
      <div className="text-center py-8 text-gray-500 dark:text-gray-400">
        <p>暂无持仓</p>
        <p className="text-sm mt-1">开始交易后将在这里显示</p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead>
          <tr className="text-left text-sm text-gray-500 dark:text-gray-400 border-b border-gray-200 dark:border-gray-700">
            <th className="pb-3 font-medium">股票</th>
            <th className="pb-3 font-medium text-right">成本价</th>
            <th className="pb-3 font-medium text-right">现价</th>
            <th className="pb-3 font-medium text-right">数量</th>
            <th className="pb-3 font-medium text-right">盈亏</th>
            <th className="pb-3 font-medium text-right">仓位</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
          {positions.map((position) => {
            const pnlClass = position.profit_loss >= 0 ? "text-profit" : "text-loss";

            return (
              <tr
                key={position.ticker}
                className="hover:bg-gray-50 dark:hover:bg-gray-700/50"
              >
                {/* 股票 */}
                <td className="py-3">
                  <div>
                    <p className="font-medium text-gray-900 dark:text-white">
                      {position.name}
                    </p>
                    <p className="text-sm text-gray-500 dark:text-gray-400">
                      {position.ticker}
                    </p>
                  </div>
                </td>

                {/* 成本价 */}
                <td className="py-3 text-right">
                  <span className="text-gray-900 dark:text-white">
                    {formatCurrency(position.cost_price, { showSymbol: false })}
                  </span>
                </td>

                {/* 现价 */}
                <td className="py-3 text-right">
                  <span className={pnlClass}>
                    {formatCurrency(position.current_price, { showSymbol: false })}
                  </span>
                </td>

                {/* 数量 */}
                <td className="py-3 text-right">
                  <div>
                    <p className="text-gray-900 dark:text-white">
                      {formatNumber(position.quantity)}
                    </p>
                    {position.available_quantity < position.quantity && (
                      <p className="text-xs text-gray-500 dark:text-gray-400">
                        可卖 {formatNumber(position.available_quantity)}
                      </p>
                    )}
                  </div>
                </td>

                {/* 盈亏 */}
                <td className="py-3 text-right">
                  <div>
                    <p className={clsx("font-medium", pnlClass)}>
                      {position.profit_loss >= 0 ? "+" : ""}
                      {formatCurrency(position.profit_loss)}
                    </p>
                    <p className={clsx("text-sm", pnlClass)}>
                      {formatPercent(position.profit_loss_pct)}
                    </p>
                  </div>
                </td>

                {/* 仓位 */}
                <td className="py-3 text-right">
                  <div className="flex items-center justify-end space-x-2">
                    <div className="w-16 h-2 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-primary-500 rounded-full"
                        style={{ width: `${Math.min(position.weight * 100, 100)}%` }}
                      ></div>
                    </div>
                    <span className="text-sm text-gray-600 dark:text-gray-300 w-12 text-right">
                      {formatPercent(position.weight, { showSign: false })}
                    </span>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
