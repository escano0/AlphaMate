"use client";

import { useEffect, useState, useCallback } from "react";
import { getRealtimeClient, RealtimeEvent } from "@/lib/websocket";
import { Quote, getQuotes } from "@/lib/api";
import { usePortfolioStore } from "@/stores/portfolio";
import { formatNumber, formatPercent } from "@/lib/format";
import clsx from "clsx";

interface QuotePanelProps {
  className?: string;
}

export function QuotePanel({ className }: QuotePanelProps) {
  const { positions } = usePortfolioStore();
  const [quotes, setQuotes] = useState<Map<string, Quote>>(new Map());
  const [loading, setLoading] = useState(true);

  // Get tickers from positions
  const tickers = positions.map((p) => p.ticker);

  // Fetch initial quotes
  const fetchQuotes = useCallback(async () => {
    if (tickers.length === 0) {
      setLoading(false);
      return;
    }

    try {
      const data = await getQuotes(tickers);
      const quoteMap = new Map<string, Quote>();
      data.forEach((q) => quoteMap.set(q.ticker, q));
      setQuotes(quoteMap);
    } catch (error) {
      console.error("Failed to fetch quotes:", error);
    } finally {
      setLoading(false);
    }
  }, [tickers]);

  // Subscribe to realtime updates
  useEffect(() => {
    fetchQuotes();

    const client = getRealtimeClient();
    client.connect();

    const unsubscribe = client.subscribe("quote", (event: RealtimeEvent) => {
      const quoteData = event.data as unknown as Quote;
      if (quoteData.ticker) {
        setQuotes((prev) => {
          const next = new Map(prev);
          next.set(quoteData.ticker, quoteData);
          return next;
        });
      }
    });

    return () => {
      unsubscribe();
    };
  }, [fetchQuotes]);

  if (loading) {
    return (
      <div className={clsx("card animate-pulse", className)}>
        <div className="h-32 bg-gray-200 dark:bg-gray-700 rounded"></div>
      </div>
    );
  }

  if (tickers.length === 0) {
    return (
      <div className={clsx("card", className)}>
        <h3 className="text-lg font-semibold mb-4">实时行情</h3>
        <p className="text-center py-4 text-gray-500 dark:text-gray-400">
          暂无持仓，添加持仓后显示行情
        </p>
      </div>
    );
  }

  return (
    <div className={clsx("card", className)}>
      <h3 className="text-lg font-semibold mb-4">实时行情</h3>
      <div className="space-y-3">
        {tickers.map((ticker) => {
          const quote = quotes.get(ticker);
          const position = positions.find((p) => p.ticker === ticker);

          if (!quote) {
            return (
              <div key={ticker} className="animate-pulse">
                <div className="h-12 bg-gray-200 dark:bg-gray-700 rounded"></div>
              </div>
            );
          }

          const isUp = quote.change > 0;
          const isDown = quote.change < 0;
          const isLimitUp = quote.price >= quote.limit_up;
          const isLimitDown = quote.price <= quote.limit_down;

          return (
            <div
              key={ticker}
              className="flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg"
            >
              <div>
                <div className="flex items-center space-x-2">
                  <span className="font-medium text-gray-900 dark:text-white">
                    {position?.name || ticker}
                  </span>
                  <span className="text-xs text-gray-500 dark:text-gray-400">
                    {ticker}
                  </span>
                  {isLimitUp && (
                    <span className="text-xs px-1.5 py-0.5 bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400 rounded">
                      涨停
                    </span>
                  )}
                  {isLimitDown && (
                    <span className="text-xs px-1.5 py-0.5 bg-green-100 text-green-600 dark:bg-green-900/30 dark:text-green-400 rounded">
                      跌停
                    </span>
                  )}
                </div>
                <div className="flex items-center space-x-4 mt-1 text-xs text-gray-500 dark:text-gray-400">
                  <span>开: {formatNumber(quote.open)}</span>
                  <span>高: {formatNumber(quote.high)}</span>
                  <span>低: {formatNumber(quote.low)}</span>
                </div>
              </div>

              <div className="text-right">
                <div
                  className={clsx(
                    "text-lg font-semibold",
                    isUp && "text-profit",
                    isDown && "text-loss",
                    !isUp && !isDown && "text-gray-900 dark:text-white"
                  )}
                >
                  {formatNumber(quote.price)}
                </div>
                <div
                  className={clsx(
                    "text-sm",
                    isUp && "text-profit",
                    isDown && "text-loss",
                    !isUp && !isDown && "text-gray-500 dark:text-gray-400"
                  )}
                >
                  {isUp ? "+" : ""}
                  {formatNumber(quote.change)}{" "}
                  {formatPercent(quote.change_pct / 100, { showSign: true })}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Volume summary */}
      <div className="mt-4 pt-3 border-t border-gray-200 dark:border-gray-700">
        <div className="flex justify-between text-xs text-gray-500 dark:text-gray-400">
          <span>总成交额</span>
          <span>
            {formatNumber(
              Array.from(quotes.values()).reduce((sum, q) => sum + q.amount, 0) /
                100000000,
              { precision: 2 }
            )}
            亿
          </span>
        </div>
      </div>
    </div>
  );
}
