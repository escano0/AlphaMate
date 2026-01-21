"use client";

import { useState } from "react";
import Link from "next/link";
import { TradeList } from "@/components/ui";
import clsx from "clsx";

export default function TradesPage() {
  const [filter, setFilter] = useState<"all" | "BUY" | "SELL">("all");

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <div className="flex items-center space-x-2 text-sm text-gray-500 dark:text-gray-400">
        <Link href="/" className="hover:text-primary-600">
          Dashboard
        </Link>
        <span>/</span>
        <span className="text-gray-900 dark:text-white">交易记录</span>
      </div>

      {/* Header */}
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
          交易记录
        </h1>

        {/* Filter tabs */}
        <div className="flex items-center space-x-1 bg-gray-100 dark:bg-gray-800 rounded-lg p-1">
          {[
            { value: "all", label: "全部" },
            { value: "BUY", label: "买入" },
            { value: "SELL", label: "卖出" },
          ].map((item) => (
            <button
              key={item.value}
              onClick={() => setFilter(item.value as typeof filter)}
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

      {/* Trade list */}
      <div className="card">
        <TradeList limit={20} showPagination={true} />
      </div>
    </div>
  );
}
