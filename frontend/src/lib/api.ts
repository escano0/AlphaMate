/**
 * API Client - 后端API调用
 */

import { useAuthStore } from "@/stores/auth";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

// 通用请求函数
async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE}${endpoint}`;

  // Get token from auth store (non-reactive access)
  const token = useAuthStore.getState().token;

  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
      ...options.headers,
    },
  });

  if (!response.ok) {
    if (response.status === 401) {
      // Token expired or invalid, logout user
      useAuthStore.getState().logout();
    }
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `API Error: ${response.status}`);
  }

  return response.json();
}

// ============ Portfolio API ============

export interface Position {
  ticker: string;
  name: string;
  quantity: number;
  available_quantity: number;
  cost_price: number;
  current_price: number;
  profit_loss: number;
  profit_loss_pct: number;
  market_value: number;
  weight: number;
}

export interface PortfolioSummary {
  total_value: number;
  cash: number;
  positions_value: number;
  total_profit_loss: number;
  total_profit_loss_pct: number;
  today_profit_loss: number;
  today_profit_loss_pct: number;
  position_count: number;
}

export interface PortfolioResponse {
  summary: PortfolioSummary;
  positions: Position[];
}

export async function getPortfolio(): Promise<PortfolioResponse> {
  return request<PortfolioResponse>("/api/portfolio");
}

// ============ Trades API ============

export interface Trade {
  id: string;
  ticker: string;
  name: string;
  direction: "BUY" | "SELL";
  quantity: number;
  price: number;
  amount: number;
  commission: number;
  stamp_duty: number;
  total_cost: number;
  status: "PENDING" | "FILLED" | "CANCELLED";
  decision_id?: string;
  created_at: string;
  filled_at?: string;
}

export interface TradesResponse {
  trades: Trade[];
  total: number;
  page: number;
  page_size: number;
}

export async function getTrades(params?: {
  page?: number;
  page_size?: number;
  ticker?: string;
  direction?: string;
}): Promise<TradesResponse> {
  const searchParams = new URLSearchParams();
  if (params?.page) searchParams.set("page", String(params.page));
  if (params?.page_size) searchParams.set("page_size", String(params.page_size));
  if (params?.ticker) searchParams.set("ticker", params.ticker);
  if (params?.direction) searchParams.set("direction", params.direction);

  const query = searchParams.toString();
  return request<TradesResponse>(`/api/trades${query ? `?${query}` : ""}`);
}

export async function getTrade(id: string): Promise<Trade> {
  return request<Trade>(`/api/trades/${id}`);
}

// ============ Decisions API ============

export interface Decision {
  id: string;
  ticker: string;
  name: string;
  action: "BUY" | "SELL" | "HOLD";
  confidence: number;
  reasoning: {
    summary: string;
    bull_points?: string[];
    bear_points?: string[];
    steps?: string[];
  };
  risk_decision?: "APPROVED" | "REJECTED" | "PENDING";
  risk_comment?: string;
  approved_at?: string;
  created_at: string;
}

export interface DecisionsResponse {
  decisions: Decision[];
  total: number;
  page: number;
  page_size: number;
}

export async function getDecisions(params?: {
  page?: number;
  page_size?: number;
  status?: string;
  action?: string;
}): Promise<DecisionsResponse> {
  const searchParams = new URLSearchParams();
  if (params?.page) searchParams.set("page", String(params.page));
  if (params?.page_size) searchParams.set("page_size", String(params.page_size));
  if (params?.status) searchParams.set("status", params.status);
  if (params?.action) searchParams.set("action", params.action);

  const query = searchParams.toString();
  return request<DecisionsResponse>(`/api/decisions${query ? `?${query}` : ""}`);
}

export async function getDecision(id: string): Promise<Decision> {
  return request<Decision>(`/api/decisions/${id}`);
}

export async function approveDecision(id: string): Promise<{ success: boolean }> {
  return request<{ success: boolean }>(`/api/decisions/${id}/approve`, {
    method: "POST",
  });
}

export async function rejectDecision(
  id: string,
  reason?: string
): Promise<{ success: boolean }> {
  return request<{ success: boolean }>(`/api/decisions/${id}/reject`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

// ============ Quotes API ============

export interface Quote {
  ticker: string;
  name: string;
  price: number;
  change: number;
  change_pct: number;
  open: number;
  high: number;
  low: number;
  volume: number;
  amount: number;
  limit_up: number;
  limit_down: number;
  updated_at: string;
}

export async function getQuote(ticker: string): Promise<Quote> {
  return request<Quote>(`/api/quotes/${ticker}`);
}

export async function getQuotes(tickers: string[]): Promise<Quote[]> {
  return request<Quote[]>(`/api/quotes/batch`, {
    method: "POST",
    body: JSON.stringify({ tickers }),
  });
}

// ============ News API ============

export interface NewsItem {
  id: string;
  ticker?: string;
  title: string;
  summary?: string;
  source: string;
  sentiment_score: number;
  published_at: string;
  url?: string;
}

export interface NewsResponse {
  news: NewsItem[];
  total: number;
  page: number;
  page_size: number;
}

export async function getNews(params?: {
  page?: number;
  page_size?: number;
  ticker?: string;
}): Promise<NewsResponse> {
  const searchParams = new URLSearchParams();
  if (params?.page) searchParams.set("page", String(params.page));
  if (params?.page_size) searchParams.set("page_size", String(params.page_size));
  if (params?.ticker) searchParams.set("ticker", params.ticker);

  const query = searchParams.toString();
  return request<NewsResponse>(`/api/news${query ? `?${query}` : ""}`);
}

// ============ Portfolio History API ============

export interface PortfolioHistoryPoint {
  date: string;
  total_assets: number;
  profit_loss: number;
  profit_loss_pct: number;
}

interface PortfolioHistoryResponse {
  history: PortfolioHistoryPoint[];
}

export async function getPortfolioHistory(days?: number): Promise<PortfolioHistoryPoint[]> {
  const query = days ? `?days=${days}` : "";
  const response = await request<PortfolioHistoryResponse>(`/api/portfolio/history${query}`);
  return response.history;
}

// ============ Watchlist API ============

export interface WatchlistItem {
  id: number;
  ticker: string;
  name: string | null;
  notes: string | null;
  alert_enabled: boolean;
  alert_price_upper: number | null;
  alert_price_lower: number | null;
  // 实时行情
  price: number | null;
  change_pct: number | null;
  volume: number | null;           // 成交量
  turnover_rate: number | null;    // 换手率
  // 基本面数据
  pe_ratio: number | null;         // 市盈率
  pb_ratio: number | null;         // 市净率
  market_cap: number | null;       // 总市值 (元)
  industry: string | null;         // 所属行业
}

export interface WatchlistResponse {
  items: WatchlistItem[];
  total: number;
}

export async function getWatchlist(): Promise<WatchlistResponse> {
  return request<WatchlistResponse>("/api/watchlist");
}

export async function addToWatchlist(ticker: string, notes?: string): Promise<WatchlistItem> {
  return request<WatchlistItem>("/api/watchlist", {
    method: "POST",
    body: JSON.stringify({ ticker, notes }),
  });
}

export async function removeFromWatchlist(ticker: string): Promise<void> {
  await request(`/api/watchlist/${ticker}`, { method: "DELETE" });
}

export async function updateWatchlistItem(
  ticker: string,
  updates: {
    notes?: string | null;
    alert_enabled?: boolean;
    alert_price_upper?: number | null;
    alert_price_lower?: number | null;
  }
): Promise<WatchlistItem> {
  return request<WatchlistItem>(`/api/watchlist/${ticker}`, {
    method: "PUT",
    body: JSON.stringify(updates),
  });
}
