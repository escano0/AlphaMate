"use client";

import { useEffect, useState, useCallback } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import { PortfolioHistoryPoint, getPortfolioHistory } from "@/lib/api";
import { formatNumber, formatPercent } from "@/lib/format";
import clsx from "clsx";

interface EquityCurveProps {
  days?: number;
  height?: number;
  className?: string;
}

export function EquityCurve({ days = 30, height = 200, className }: EquityCurveProps) {
  const [data, setData] = useState<PortfolioHistoryPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [timeRange, setTimeRange] = useState<7 | 30 | 90>(30);

  const fetchHistory = useCallback(async () => {
    setLoading(true);
    try {
      const history = await getPortfolioHistory(timeRange);
      setData(history);
    } catch (error) {
      console.error("Failed to fetch portfolio history:", error);
    } finally {
      setLoading(false);
    }
  }, [timeRange]);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  // Calculate stats
  const calculateStats = () => {
    if (data.length < 2) {
      return { totalReturn: 0, maxDrawdown: 0, startValue: 0, endValue: 0 };
    }

    const startValue = data[0].total_assets;
    const endValue = data[data.length - 1].total_assets;
    const totalReturn = (endValue - startValue) / startValue;

    // Calculate max drawdown
    let peak = data[0].total_assets;
    let maxDrawdown = 0;
    for (const point of data) {
      if (point.total_assets > peak) {
        peak = point.total_assets;
      }
      const drawdown = (peak - point.total_assets) / peak;
      if (drawdown > maxDrawdown) {
        maxDrawdown = drawdown;
      }
    }

    return { totalReturn, maxDrawdown, startValue, endValue };
  };

  const stats = calculateStats();

  // Format data for chart
  const chartData = data.map((point) => ({
    date: point.date.slice(5), // MM-DD format
    value: point.total_assets,
    dailyPnL: point.profit_loss,
    dailyPnLPct: point.profit_loss_pct,
  }));

  // Determine if overall is positive
  const isPositive = stats.totalReturn >= 0;

  if (loading && data.length === 0) {
    return (
      <div className={clsx("card animate-pulse", className)}>
        <div className="h-6 w-24 bg-gray-200 dark:bg-gray-700 rounded mb-4"></div>
        <div
          className="bg-gray-200 dark:bg-gray-700 rounded"
          style={{ height: `${height}px` }}
        ></div>
      </div>
    );
  }

  return (
    <div className={clsx("card", className)}>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold">收益曲线</h3>
        <div className="flex items-center space-x-1">
          {[7, 30, 90].map((range) => (
            <button
              key={range}
              onClick={() => setTimeRange(range as 7 | 30 | 90)}
              className={clsx(
                "px-2 py-1 text-xs rounded",
                timeRange === range
                  ? "bg-primary-100 text-primary-700 dark:bg-primary-900/30 dark:text-primary-400"
                  : "text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-700"
              )}
            >
              {range}天
            </button>
          ))}
        </div>
      </div>

      {/* Stats summary */}
      <div className="grid grid-cols-3 gap-4 mb-4">
        <div>
          <p className="text-xs text-gray-500 dark:text-gray-400">期间收益</p>
          <p
            className={clsx(
              "text-lg font-semibold",
              isPositive ? "text-profit" : "text-loss"
            )}
          >
            {formatPercent(stats.totalReturn, { showSign: true })}
          </p>
        </div>
        <div>
          <p className="text-xs text-gray-500 dark:text-gray-400">最大回撤</p>
          <p className="text-lg font-semibold text-loss">
            {formatPercent(stats.maxDrawdown, { showSign: false })}
          </p>
        </div>
        <div>
          <p className="text-xs text-gray-500 dark:text-gray-400">当前净值</p>
          <p className="text-lg font-semibold text-gray-900 dark:text-white">
            {formatNumber(stats.endValue, { precision: 0 })}
          </p>
        </div>
      </div>

      {/* Chart */}
      {data.length > 0 ? (
        <ResponsiveContainer width="100%" height={height}>
          <LineChart data={chartData} margin={{ top: 5, right: 5, bottom: 5, left: 5 }}>
            <XAxis
              dataKey="date"
              tick={{ fontSize: 10 }}
              tickLine={false}
              axisLine={false}
              interval="preserveStartEnd"
            />
            <YAxis
              domain={["dataMin - 1000", "dataMax + 1000"]}
              tick={{ fontSize: 10 }}
              tickLine={false}
              axisLine={false}
              tickFormatter={(value) => `${(value / 10000).toFixed(0)}万`}
              width={40}
            />
            <Tooltip
              formatter={(value: number) => [formatNumber(value), "净值"]}
              labelFormatter={(label) => `日期: ${label}`}
              contentStyle={{
                backgroundColor: "rgba(255, 255, 255, 0.95)",
                border: "none",
                borderRadius: "8px",
                boxShadow: "0 4px 6px rgba(0, 0, 0, 0.1)",
              }}
            />
            <ReferenceLine
              y={stats.startValue}
              stroke="#9ca3af"
              strokeDasharray="3 3"
            />
            <Line
              type="monotone"
              dataKey="value"
              stroke={isPositive ? "#ef4444" : "#22c55e"}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
            />
          </LineChart>
        </ResponsiveContainer>
      ) : (
        <div
          className="flex items-center justify-center text-gray-500 dark:text-gray-400"
          style={{ height: `${height}px` }}
        >
          暂无历史数据
        </div>
      )}
    </div>
  );
}
