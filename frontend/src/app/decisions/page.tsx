"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { Decision, getDecisions, approveDecision, rejectDecision } from "@/lib/api";
import { formatRelativeTime, formatPercent } from "@/lib/format";
import clsx from "clsx";

export default function DecisionsPage() {
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [filter, setFilter] = useState<"all" | "PENDING" | "APPROVED" | "REJECTED">("all");
  const pageSize = 10;

  const fetchDecisions = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getDecisions({
        page,
        page_size: pageSize,
        status: filter === "all" ? undefined : filter,
      });
      setDecisions(data.decisions);
      setTotal(data.total);
    } catch (error) {
      console.error("Failed to fetch decisions:", error);
    } finally {
      setLoading(false);
    }
  }, [page, filter]);

  useEffect(() => {
    fetchDecisions();
  }, [fetchDecisions]);

  const handleApprove = async (id: string) => {
    try {
      await approveDecision(id);
      fetchDecisions();
    } catch (error) {
      console.error("Failed to approve decision:", error);
    }
  };

  const handleReject = async (id: string) => {
    try {
      await rejectDecision(id, "User rejected");
      fetchDecisions();
    } catch (error) {
      console.error("Failed to reject decision:", error);
    }
  };

  const totalPages = Math.ceil(total / pageSize);

  const actionColors = {
    BUY: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
    SELL: "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
    HOLD: "bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300",
  };

  const statusColors = {
    PENDING: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400",
    APPROVED: "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
    REJECTED: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
  };

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <div className="flex items-center space-x-2 text-sm text-gray-500 dark:text-gray-400">
        <Link href="/" className="hover:text-primary-600">
          Dashboard
        </Link>
        <span>/</span>
        <span className="text-gray-900 dark:text-white">AI决策记录</span>
      </div>

      {/* Header */}
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
          AI决策记录
        </h1>

        {/* Filter tabs */}
        <div className="flex items-center space-x-1 bg-gray-100 dark:bg-gray-800 rounded-lg p-1">
          {[
            { value: "all", label: "全部" },
            { value: "PENDING", label: "待处理" },
            { value: "APPROVED", label: "已批准" },
            { value: "REJECTED", label: "已拒绝" },
          ].map((item) => (
            <button
              key={item.value}
              onClick={() => {
                setFilter(item.value as typeof filter);
                setPage(1);
              }}
              className={clsx(
                "px-4 py-2 text-sm font-medium rounded-md transition-colors",
                filter === item.value
                  ? "bg-white dark:bg-gray-700 text-gray-900 dark:text-white shadow-sm"
                  : "text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-300"
              )}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {/* Decision list */}
      <div className="space-y-4">
        {loading && decisions.length === 0 ? (
          <div className="space-y-4">
            {[...Array(3)].map((_, i) => (
              <div key={i} className="card animate-pulse">
                <div className="h-32 bg-gray-200 dark:bg-gray-700 rounded"></div>
              </div>
            ))}
          </div>
        ) : decisions.length === 0 ? (
          <div className="card text-center py-12 text-gray-500 dark:text-gray-400">
            暂无决策记录
          </div>
        ) : (
          decisions.map((decision) => (
            <div key={decision.id} className="card">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  {/* Header */}
                  <div className="flex items-center space-x-3 mb-3">
                    <span
                      className={clsx(
                        "px-3 py-1 text-sm font-medium rounded-full",
                        actionColors[decision.action]
                      )}
                    >
                      {decision.action === "BUY"
                        ? "买入"
                        : decision.action === "SELL"
                        ? "卖出"
                        : "持有"}
                    </span>
                    <span className="font-semibold text-gray-900 dark:text-white">
                      {decision.name}
                    </span>
                    <span className="text-sm text-gray-500 dark:text-gray-400">
                      {decision.ticker}
                    </span>
                    <span
                      className={clsx(
                        "px-2 py-0.5 text-xs rounded",
                        statusColors[decision.risk_decision || "PENDING"]
                      )}
                    >
                      {decision.risk_decision === "APPROVED"
                        ? "已批准"
                        : decision.risk_decision === "REJECTED"
                        ? "已拒绝"
                        : "待处理"}
                    </span>
                  </div>

                  {/* Confidence and time */}
                  <div className="flex items-center space-x-4 text-sm text-gray-500 dark:text-gray-400 mb-3">
                    <span>
                      置信度:{" "}
                      <span
                        className={clsx(
                          "font-medium",
                          decision.confidence >= 0.8
                            ? "text-green-600"
                            : decision.confidence >= 0.6
                            ? "text-yellow-600"
                            : "text-red-600"
                        )}
                      >
                        {formatPercent(decision.confidence, { showSign: false })}
                      </span>
                    </span>
                    <span>|</span>
                    <span>{formatRelativeTime(decision.created_at)}</span>
                  </div>

                  {/* Reasoning */}
                  <div className="bg-gray-50 dark:bg-gray-700/50 rounded-lg p-4">
                    <p className="text-sm text-gray-700 dark:text-gray-300 mb-2">
                      {decision.reasoning.summary}
                    </p>
                    {decision.reasoning.steps && decision.reasoning.steps.length > 0 && (
                      <ul className="space-y-1 text-sm text-gray-600 dark:text-gray-400">
                        {decision.reasoning.steps.map((step, i) => (
                          <li key={i} className="flex">
                            <span className="text-primary-500 mr-2">{i + 1}.</span>
                            <span>{step}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  {/* Risk comment */}
                  {decision.risk_comment && (
                    <div className="mt-3 text-sm text-gray-500 dark:text-gray-400">
                      <span className="font-medium">风控备注:</span> {decision.risk_comment}
                    </div>
                  )}
                </div>

                {/* Actions */}
                {decision.risk_decision === "PENDING" && (
                  <div className="flex flex-col space-y-2 ml-4">
                    <button
                      onClick={() => handleApprove(decision.id)}
                      className="btn btn-primary text-sm"
                    >
                      批准
                    </button>
                    <button
                      onClick={() => handleReject(decision.id)}
                      className="btn bg-gray-100 text-gray-700 hover:bg-gray-200 dark:bg-gray-700 dark:text-gray-300 dark:hover:bg-gray-600 text-sm"
                    >
                      拒绝
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between">
          <span className="text-sm text-gray-500 dark:text-gray-400">
            共 {total} 条记录
          </span>
          <div className="flex items-center space-x-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
              className="px-4 py-2 text-sm rounded border border-gray-300 dark:border-gray-600 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-100 dark:hover:bg-gray-700"
            >
              上一页
            </button>
            <span className="text-sm text-gray-500 dark:text-gray-400">
              {page} / {totalPages}
            </span>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page === totalPages}
              className="px-4 py-2 text-sm rounded border border-gray-300 dark:border-gray-600 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-100 dark:hover:bg-gray-700"
            >
              下一页
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
