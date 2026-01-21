"use client";

import { usePortfolioStore } from "@/stores/portfolio";
import { formatPercent } from "@/lib/format";
import clsx from "clsx";

export function RiskStatus() {
  const { summary, positions } = usePortfolioStore();

  // 计算仓位比例
  const positionRatio = summary
    ? summary.positions_value / summary.total_value
    : 0;

  // 计算今日回撤
  const todayDrawdown = summary
    ? Math.abs(Math.min(0, summary.today_profit_loss_pct))
    : 0;

  // 风控状态
  const drawdownLimit = 0.02; // 2% 回撤限制
  const positionLimit = 0.9; // 90% 仓位上限

  const isDrawdownWarning = todayDrawdown >= drawdownLimit * 0.8;
  const isDrawdownDanger = todayDrawdown >= drawdownLimit;

  const isPositionWarning = positionRatio >= positionLimit * 0.9;
  const isPositionDanger = positionRatio >= positionLimit;

  const overallStatus =
    isDrawdownDanger || isPositionDanger
      ? "danger"
      : isDrawdownWarning || isPositionWarning
      ? "warning"
      : "normal";

  const statusConfig = {
    normal: {
      label: "正常",
      color: "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
      icon: "✓",
    },
    warning: {
      label: "警告",
      color: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400",
      icon: "⚠",
    },
    danger: {
      label: "危险",
      color: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
      icon: "✕",
    },
  };

  const status = statusConfig[overallStatus];

  return (
    <div className="card h-full">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold">风控状态</h3>
        <span className={clsx("px-3 py-1 text-sm font-medium rounded-full", status.color)}>
          {status.icon} {status.label}
        </span>
      </div>

      <div className="space-y-4">
        {/* 仓位 */}
        <div>
          <div className="flex justify-between text-sm mb-1">
            <span className="text-gray-500 dark:text-gray-400">仓位</span>
            <span
              className={clsx(
                "font-medium",
                isPositionDanger
                  ? "text-red-600 dark:text-red-400"
                  : isPositionWarning
                  ? "text-yellow-600 dark:text-yellow-400"
                  : "text-gray-900 dark:text-white"
              )}
            >
              {formatPercent(positionRatio, { showSign: false })}
            </span>
          </div>
          <div className="h-2 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
            <div
              className={clsx(
                "h-full rounded-full transition-all",
                isPositionDanger
                  ? "bg-red-500"
                  : isPositionWarning
                  ? "bg-yellow-500"
                  : "bg-primary-500"
              )}
              style={{ width: `${Math.min(positionRatio * 100, 100)}%` }}
            ></div>
          </div>
          <p className="text-xs text-gray-400 mt-1">
            上限 {formatPercent(positionLimit, { showSign: false })}
          </p>
        </div>

        {/* 今日回撤 */}
        <div>
          <div className="flex justify-between text-sm mb-1">
            <span className="text-gray-500 dark:text-gray-400">今日回撤</span>
            <span
              className={clsx(
                "font-medium",
                isDrawdownDanger
                  ? "text-red-600 dark:text-red-400"
                  : isDrawdownWarning
                  ? "text-yellow-600 dark:text-yellow-400"
                  : "text-gray-900 dark:text-white"
              )}
            >
              {formatPercent(todayDrawdown, { showSign: false })}
            </span>
          </div>
          <div className="h-2 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
            <div
              className={clsx(
                "h-full rounded-full transition-all",
                isDrawdownDanger
                  ? "bg-red-500"
                  : isDrawdownWarning
                  ? "bg-yellow-500"
                  : "bg-green-500"
              )}
              style={{ width: `${Math.min((todayDrawdown / drawdownLimit) * 100, 100)}%` }}
            ></div>
          </div>
          <p className="text-xs text-gray-400 mt-1">
            限制 {formatPercent(drawdownLimit, { showSign: false })}
          </p>
        </div>

        {/* 熔断状态 */}
        <div className="pt-2 border-t border-gray-200 dark:border-gray-700">
          <div className="flex justify-between text-sm">
            <span className="text-gray-500 dark:text-gray-400">熔断</span>
            <span
              className={clsx(
                "font-medium",
                isDrawdownDanger
                  ? "text-red-600 dark:text-red-400"
                  : "text-green-600 dark:text-green-400"
              )}
            >
              {isDrawdownDanger ? "已触发" : "未触发"}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
