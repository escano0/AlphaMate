"use client";

import { useDecisionsStore } from "@/stores/decisions";
import { formatRelativeTime, formatPercent } from "@/lib/format";
import clsx from "clsx";

export function DecisionPanel() {
  const { pendingDecisions, loading, approve, reject } = useDecisionsStore();

  const latestDecision = pendingDecisions[0];

  if (loading && !latestDecision) {
    return (
      <div className="card animate-pulse">
        <div className="h-48 bg-gray-200 dark:bg-gray-700 rounded"></div>
      </div>
    );
  }

  if (!latestDecision) {
    return (
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">AI决策</h3>
        <div className="text-center py-8 text-gray-500 dark:text-gray-400">
          <p>暂无待处理决策</p>
          <p className="text-sm mt-1">AI分析后将在这里显示</p>
        </div>
      </div>
    );
  }

  const actionColors = {
    BUY: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
    SELL: "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
    HOLD: "bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300",
  };

  const confidenceColor =
    latestDecision.confidence >= 0.8
      ? "text-green-600 dark:text-green-400"
      : latestDecision.confidence >= 0.6
      ? "text-yellow-600 dark:text-yellow-400"
      : "text-red-600 dark:text-red-400";

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold">AI决策</h3>
        {pendingDecisions.length > 1 && (
          <span className="text-xs px-2 py-1 bg-primary-100 text-primary-800 dark:bg-primary-900/30 dark:text-primary-400 rounded-full">
            还有 {pendingDecisions.length - 1} 条待处理
          </span>
        )}
      </div>

      {/* 决策摘要 */}
      <div className="mb-4">
        <div className="flex items-center space-x-3 mb-2">
          <span
            className={clsx(
              "px-3 py-1 text-sm font-medium rounded-full",
              actionColors[latestDecision.action]
            )}
          >
            {latestDecision.action === "BUY"
              ? "买入"
              : latestDecision.action === "SELL"
              ? "卖出"
              : "持有"}
          </span>
          <span className="font-medium text-gray-900 dark:text-white">
            {latestDecision.name}
          </span>
          <span className="text-sm text-gray-500 dark:text-gray-400">
            {latestDecision.ticker}
          </span>
        </div>

        <div className="flex items-center space-x-4 text-sm">
          <span className="text-gray-500 dark:text-gray-400">
            置信度:
            <span className={clsx("ml-1 font-medium", confidenceColor)}>
              {formatPercent(latestDecision.confidence, { showSign: false })}
            </span>
          </span>
          <span className="text-gray-400">|</span>
          <span className="text-gray-500 dark:text-gray-400">
            {formatRelativeTime(latestDecision.created_at)}
          </span>
        </div>
      </div>

      {/* 推理过程 */}
      <div className="mb-4">
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-2">推理过程</p>
        <div className="bg-gray-50 dark:bg-gray-700/50 rounded p-3 text-sm">
          <p className="text-gray-700 dark:text-gray-300">
            {latestDecision.reasoning.summary}
          </p>

          {latestDecision.reasoning.steps && (
            <ul className="mt-2 space-y-1 text-gray-600 dark:text-gray-400">
              {latestDecision.reasoning.steps.slice(0, 3).map((step, i) => (
                <li key={i} className="flex">
                  <span className="text-primary-500 mr-2">{i + 1}.</span>
                  <span>{step}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* 操作按钮 */}
      <div className="flex space-x-3">
        <button
          onClick={() => approve(latestDecision.id)}
          disabled={loading}
          className="flex-1 btn btn-primary disabled:opacity-50"
        >
          {loading ? "处理中..." : "确认执行"}
        </button>
        <button
          onClick={() => reject(latestDecision.id, "用户手动拒绝")}
          disabled={loading}
          className="flex-1 btn bg-gray-100 text-gray-700 hover:bg-gray-200 dark:bg-gray-700 dark:text-gray-300 dark:hover:bg-gray-600 disabled:opacity-50"
        >
          拒绝
        </button>
      </div>
    </div>
  );
}
