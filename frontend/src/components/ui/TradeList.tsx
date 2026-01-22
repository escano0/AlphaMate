"use client";

import { useEffect, useState, useCallback } from "react";
import { Trade, getTrades } from "@/lib/api";
import { formatNumber, formatRelativeTime } from "@/lib/format";
import clsx from "clsx";

interface TradeListProps {
  limit?: number;
  showPagination?: boolean;
  className?: string;
}

export function TradeList({
  limit = 10,
  showPagination = true,
  className,
}: TradeListProps) {
  const [trades, setTrades] = useState<Trade[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [pageSize] = useState(limit);

  const fetchTrades = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getTrades({ page, page_size: pageSize });
      setTrades(data.trades);
      setTotal(data.total);
    } catch (error) {
      console.error("Failed to fetch trades:", error);
    } finally {
      setLoading(false);
    }
  }, [page, pageSize]);

  useEffect(() => {
    fetchTrades();
  }, [fetchTrades]);

  const totalPages = Math.ceil(total / pageSize);

  if (loading && trades.length === 0) {
    return (
      <div className={clsx("animate-pulse", className)}>
        <div className="space-y-3">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="h-16 bg-gray-200 dark:bg-gray-700 rounded"></div>
          ))}
        </div>
      </div>
    );
  }

  if (trades.length === 0) {
    return (
      <div className={clsx("text-center py-8 text-gray-500 dark:text-gray-400", className)}>
        <p>暂无交易记录</p>
      </div>
    );
  }

  return (
    <div className={className}>
      {/* Trade list */}
      <div className="space-y-2">
        {trades.map((trade) => {
          const isBuy = trade.direction === "BUY";
          const statusConfig: Record<string, { label: string; color: string }> = {
            FILLED: {
              label: "已成交",
              color: "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
            },
            PENDING: {
              label: "待成交",
              color: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400",
            },
            CANCELLED: {
              label: "已撤销",
              color: "bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-400",
            },
          };

          // 后端模拟器所有交易都是立即成交的，默认为 FILLED
          const status = statusConfig[trade.status || "FILLED"];

          return (
            <div
              key={trade.id}
              className="flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
            >
              <div className="flex items-center space-x-3">
                {/* Direction badge */}
                <span
                  className={clsx(
                    "px-2 py-1 text-xs font-medium rounded",
                    isBuy
                      ? "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400"
                      : "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400"
                  )}
                >
                  {isBuy ? "买入" : "卖出"}
                </span>

                {/* Stock info */}
                <div>
                  <div className="flex items-center space-x-2">
                    <span className="font-medium text-gray-900 dark:text-white">
                      {trade.name || trade.ticker}
                    </span>
                    {trade.name && (
                      <span className="text-xs text-gray-500 dark:text-gray-400">
                        {trade.ticker}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center space-x-2 text-xs text-gray-500 dark:text-gray-400">
                    <span>{formatRelativeTime(trade.created_at)}</span>
                    <span className={clsx("px-1.5 py-0.5 rounded", status.color)}>
                      {status.label}
                    </span>
                  </div>
                </div>
              </div>

              {/* Trade details */}
              <div className="text-right">
                <div className="text-sm">
                  <span className="text-gray-500 dark:text-gray-400">
                    {formatNumber(trade.quantity)}股
                  </span>
                  <span className="mx-1 text-gray-300 dark:text-gray-600">@</span>
                  <span className="font-medium text-gray-900 dark:text-white">
                    {formatNumber(trade.price)}
                  </span>
                </div>
                <div className="text-sm text-gray-500 dark:text-gray-400">
                  {formatNumber(trade.amount)}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Pagination */}
      {showPagination && totalPages > 1 && (
        <div className="flex items-center justify-between mt-4 pt-4 border-t border-gray-200 dark:border-gray-700">
          <span className="text-sm text-gray-500 dark:text-gray-400">
            共 {total} 条记录
          </span>
          <div className="flex items-center space-x-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
              className="px-3 py-1 text-sm rounded border border-gray-300 dark:border-gray-600 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-100 dark:hover:bg-gray-700"
            >
              上一页
            </button>
            <span className="text-sm text-gray-500 dark:text-gray-400">
              {page} / {totalPages}
            </span>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page === totalPages}
              className="px-3 py-1 text-sm rounded border border-gray-300 dark:border-gray-600 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-100 dark:hover:bg-gray-700"
            >
              下一页
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
