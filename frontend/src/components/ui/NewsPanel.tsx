"use client";

import { useEffect, useState, useCallback } from "react";
import { NewsItem, getNews } from "@/lib/api";
import { formatRelativeTime } from "@/lib/format";
import clsx from "clsx";

interface NewsPanelProps {
  ticker?: string;
  limit?: number;
  className?: string;
}

export function NewsPanel({ ticker, limit = 5, className }: NewsPanelProps) {
  const [news, setNews] = useState<NewsItem[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchNews = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getNews({ page_size: limit, ticker });
      setNews(data.news);
    } catch (error) {
      console.error("Failed to fetch news:", error);
    } finally {
      setLoading(false);
    }
  }, [limit, ticker]);

  useEffect(() => {
    fetchNews();
    // Refresh news every 5 minutes
    const interval = setInterval(fetchNews, 5 * 60 * 1000);
    return () => clearInterval(interval);
  }, [fetchNews]);

  // Sentiment score to display config
  const getSentimentConfig = (score: number) => {
    if (score >= 0.3) {
      return {
        label: "利好",
        color: "text-profit bg-red-50 dark:bg-red-900/20",
        icon: "+",
      };
    } else if (score <= -0.3) {
      return {
        label: "利空",
        color: "text-loss bg-green-50 dark:bg-green-900/20",
        icon: "-",
      };
    } else {
      return {
        label: "中性",
        color: "text-gray-600 bg-gray-50 dark:text-gray-400 dark:bg-gray-700/50",
        icon: "~",
      };
    }
  };

  if (loading && news.length === 0) {
    return (
      <div className={clsx("card animate-pulse", className)}>
        <div className="h-6 w-24 bg-gray-200 dark:bg-gray-700 rounded mb-4"></div>
        <div className="space-y-3">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="h-16 bg-gray-200 dark:bg-gray-700 rounded"></div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className={clsx("card", className)}>
      <h3 className="text-lg font-semibold mb-4">新闻舆情</h3>

      {news.length === 0 ? (
        <div className="text-center py-8 text-gray-500 dark:text-gray-400">
          <p>暂无相关新闻</p>
        </div>
      ) : (
        <div className="space-y-3">
          {news.map((item) => {
            const sentiment = getSentimentConfig(item.sentiment_score);

            return (
              <div
                key={item.id}
                className="p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <h4 className="text-sm font-medium text-gray-900 dark:text-white line-clamp-2">
                      {item.title}
                    </h4>
                    {item.summary && (
                      <p className="mt-1 text-xs text-gray-500 dark:text-gray-400 line-clamp-2">
                        {item.summary}
                      </p>
                    )}
                    <div className="flex items-center space-x-2 mt-2 text-xs text-gray-400">
                      <span>{item.source}</span>
                      <span>·</span>
                      <span>{formatRelativeTime(item.published_at)}</span>
                    </div>
                  </div>

                  {/* Sentiment badge */}
                  <span
                    className={clsx(
                      "flex-shrink-0 px-2 py-1 text-xs font-medium rounded",
                      sentiment.color
                    )}
                  >
                    {sentiment.icon}
                    {(item.sentiment_score * 10).toFixed(1)}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Sentiment summary */}
      {news.length > 0 && (
        <div className="mt-4 pt-3 border-t border-gray-200 dark:border-gray-700">
          <div className="flex items-center justify-between text-xs">
            <span className="text-gray-500 dark:text-gray-400">整体情绪</span>
            {(() => {
              const avgSentiment =
                news.reduce((sum, n) => sum + n.sentiment_score, 0) / news.length;
              const config = getSentimentConfig(avgSentiment);
              return (
                <span className={clsx("px-2 py-1 rounded font-medium", config.color)}>
                  {config.label} ({avgSentiment >= 0 ? "+" : ""}
                  {(avgSentiment * 10).toFixed(1)})
                </span>
              );
            })()}
          </div>
        </div>
      )}
    </div>
  );
}
