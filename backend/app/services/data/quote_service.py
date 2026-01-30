"""Quote service - high-level abstraction for market data."""

from datetime import datetime
from typing import Optional

from app.services.data.akshare_client import AkShareClient


class QuoteService:
    """行情服务 - 高层抽象."""

    def __init__(self, client: Optional[AkShareClient] = None):
        """Initialize quote service.

        Args:
            client: AkShare client instance, creates new if not provided
        """
        self.client = client or AkShareClient()
        # Trading hours: (start_hour, start_minute, end_hour, end_minute)
        self.trading_hours = [
            (9, 30, 11, 30),  # Morning session
            (13, 0, 15, 0),  # Afternoon session
        ]

    def _is_within_hours(self, hour: int, minute: int) -> bool:
        """检查是否在交易时间内.

        Args:
            hour: 小时 (0-23)
            minute: 分钟 (0-59)

        Returns:
            True if within trading hours, False otherwise
        """
        current_time = hour * 60 + minute

        for start_h, start_m, end_h, end_m in self.trading_hours:
            start_time = start_h * 60 + start_m
            end_time = end_h * 60 + end_m
            if start_time <= current_time <= end_time:
                return True

        return False

    def is_trading_time(self) -> bool:
        """判断当前是否为交易时间.

        Returns:
            True if current time is within trading hours on a weekday,
            False otherwise (weekends return False)

        Notes:
            - Trading days: Monday to Friday
            - Morning session: 9:30 - 11:30
            - Afternoon session: 13:00 - 15:00
            - Does not account for holidays
        """
        now = datetime.now()

        # Check if weekend (Monday=0, Sunday=6)
        if now.weekday() >= 5:
            return False

        # Check if within trading hours
        return self._is_within_hours(now.hour, now.minute)

    def get_quote(self, ticker: str) -> Optional[dict]:
        """获取行情.

        Args:
            ticker: 股票代码

        Returns:
            行情数据字典，如果获取失败返回 None

        Notes:
            Delegates to AkShareClient.get_realtime_quote()
        """
        return self.client.get_realtime_quote(ticker)

    def get_quote_with_fallback(self, ticker: str) -> Optional[dict]:
        """获取行情，实时行情失败时回退到历史K线.

        Args:
            ticker: 股票代码

        Returns:
            行情数据字典，包含 price, name, change_pct 等字段
            如果都获取失败返回 None

        Notes:
            1. 首先尝试获取实时行情
            2. 如果失败，从历史K线获取最近收盘价
            3. 股票名称通过 stock_info 获取
        """
        # 先尝试实时行情
        quote = self.get_quote(ticker)
        if quote:
            return quote

        # 实时行情失败，尝试从K线获取
        try:
            klines = self.get_klines(ticker, period="daily", limit=2)
            if klines and len(klines) >= 1:
                latest = klines[-1]  # 最新一根K线
                prev_close = klines[-2]["close"] if len(klines) >= 2 else latest["close"]

                # 计算涨跌幅
                change_pct = ((latest["close"] - prev_close) / prev_close * 100) if prev_close > 0 else 0.0

                # 尝试获取股票名称
                stock_name = None
                try:
                    stock_name = self.client.get_stock_name(ticker)
                except Exception:
                    pass

                return {
                    "ticker": ticker,
                    "name": stock_name,
                    "price": latest["close"],
                    "open": latest["open"],
                    "high": latest["high"],
                    "low": latest["low"],
                    "close": prev_close,
                    "volume": latest.get("volume", 0),
                    "amount": latest.get("amount", 0),
                    "change": latest["close"] - prev_close,
                    "change_pct": round(change_pct, 2),
                    "limit_up": None,
                    "limit_down": None,
                    "timestamp": latest.get("date"),
                    "source": "kline",  # 标记数据来源
                    # K线数据不包含基本面，设为None
                    "turnover_rate": None,
                    "pe_ratio": None,
                    "pb_ratio": None,
                    "market_cap": None,
                }
        except Exception:
            pass

        return None

    def get_batch_quotes(self, tickers: list[str]) -> dict[str, dict]:
        """批量获取行情.

        Args:
            tickers: 股票代码列表

        Returns:
            字典，key为股票代码，value为行情数据
            如果某个股票获取失败，该key对应的value为None

        Notes:
            - Sequentially fetches quotes for each ticker
            - Failed tickers will have None as value
        """
        quotes = {}
        for ticker in tickers:
            quote = self.get_quote(ticker)
            if quote:
                quotes[ticker] = quote
            else:
                quotes[ticker] = None

        return quotes

    def get_klines(
        self, ticker: str, period: str = "daily", limit: int = 100
    ) -> list[dict]:
        """获取K线.

        Args:
            ticker: 股票代码
            period: K线周期，默认 daily
            limit: 返回数据条数，默认100

        Returns:
            K线数据列表

        Notes:
            Delegates to AkShareClient.get_klines()
        """
        return self.client.get_klines(ticker, period, limit)

    def get_industry(self, ticker: str) -> Optional[str]:
        """获取股票所属行业.

        Args:
            ticker: 股票代码

        Returns:
            行业名称，如果获取失败返回 None
        """
        return self.client.get_stock_industry(ticker)

    def check_near_limit(self, ticker: str, threshold: float = 0.01) -> dict:
        """检查是否逼近涨跌停.

        Args:
            ticker: 股票代码
            threshold: 距离阈值，默认0.01 (1%)

        Returns:
            字典包含:
                - near_limit_up: 是否逼近涨停
                - near_limit_down: 是否逼近跌停
                - distance_to_up: 距离涨停价的百分比 (0.0-1.0)
                - distance_to_down: 距离跌停价的百分比 (0.0-1.0)
                - current_price: 当前价
                - limit_up: 涨停价
                - limit_down: 跌停价

        Notes:
            - If quote fetch fails, all boolean values are False
            - Distance is calculated as: abs(price - limit) / limit
        """
        quote = self.get_quote(ticker)

        if not quote:
            return {
                "near_limit_up": False,
                "near_limit_down": False,
                "distance_to_up": 1.0,
                "distance_to_down": 1.0,
                "current_price": 0.0,
                "limit_up": 0.0,
                "limit_down": 0.0,
            }

        price = quote["price"]
        limit_up = quote["limit_up"]
        limit_down = quote["limit_down"]

        # Calculate distances
        distance_to_up = abs(price - limit_up) / limit_up if limit_up > 0 else 1.0
        distance_to_down = (
            abs(price - limit_down) / limit_down if limit_down > 0 else 1.0
        )

        return {
            "near_limit_up": distance_to_up <= threshold,
            "near_limit_down": distance_to_down <= threshold,
            "distance_to_up": distance_to_up,
            "distance_to_down": distance_to_down,
            "current_price": price,
            "limit_up": limit_up,
            "limit_down": limit_down,
        }
