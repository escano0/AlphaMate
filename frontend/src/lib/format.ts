/**
 * 格式化工具函数
 */

/**
 * 格式化货币 (人民币)
 */
export function formatCurrency(
  value: number,
  options?: { precision?: number; showSymbol?: boolean }
): string {
  const precision = options?.precision ?? 2;
  const showSymbol = options?.showSymbol ?? true;

  const formatted = new Intl.NumberFormat("zh-CN", {
    minimumFractionDigits: precision,
    maximumFractionDigits: precision,
  }).format(value);

  return showSymbol ? `¥${formatted}` : formatted;
}

/**
 * 格式化百分比
 */
export function formatPercent(
  value: number,
  options?: { precision?: number; showSign?: boolean }
): string {
  const precision = options?.precision ?? 2;
  const showSign = options?.showSign ?? true;

  const percent = (value * 100).toFixed(precision);
  const sign = showSign && value > 0 ? "+" : "";

  return `${sign}${percent}%`;
}

/**
 * 格式化数量
 */
export function formatNumber(
  value: number,
  options?: { precision?: number }
): string {
  const precision = options?.precision ?? 0;

  return new Intl.NumberFormat("zh-CN", {
    minimumFractionDigits: precision,
    maximumFractionDigits: precision,
  }).format(value);
}

/**
 * 格式化股票代码
 */
export function formatTicker(ticker: string): string {
  // 去掉后缀 (如 .SH, .SZ)
  return ticker.replace(/\.(SH|SZ|BJ)$/i, "");
}

/**
 * 格式化时间
 */
export function formatTime(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleTimeString("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

/**
 * 格式化日期时间
 */
export function formatDateTime(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleString("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/**
 * 格式化相对时间
 */
export function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHour = Math.floor(diffMin / 60);
  const diffDay = Math.floor(diffHour / 24);

  if (diffSec < 60) {
    return "刚刚";
  } else if (diffMin < 60) {
    return `${diffMin}分钟前`;
  } else if (diffHour < 24) {
    return `${diffHour}小时前`;
  } else if (diffDay < 7) {
    return `${diffDay}天前`;
  } else {
    return formatDateTime(dateString);
  }
}
