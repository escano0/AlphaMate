"""AkShare data client for fetching A-share market data."""

import re
from datetime import datetime, timedelta
from typing import Optional

import akshare as ak
import pandas as pd


class AkShareClient:
    """AkShare数据客户端 - A股行情数据获取."""

    def __init__(self):
        """Initialize AkShare client with cache."""
        self._quote_cache: dict[str, tuple[datetime, dict]] = {}
        self._cache_ttl = 5  # seconds

    def _normalize_ticker(self, ticker: str) -> str:
        """标准化股票代码.

        Args:
            ticker: 股票代码，支持格式:
                - 600519 (纯代码)
                - 600519.SH (带后缀)
                - sh600519 (带前缀)

        Returns:
            标准格式代码，如 sh600519, sz000001

        Examples:
            >>> client._normalize_ticker("600519")
            'sh600519'
            >>> client._normalize_ticker("000001")
            'sz000001'
            >>> client._normalize_ticker("300750")
            'sz300750'
        """
        # Remove spaces
        ticker = ticker.strip()

        # Extract pure numeric code
        match = re.search(r"(\d{6})", ticker)
        if not match:
            raise ValueError(f"Invalid ticker format: {ticker}")

        code = match.group(1)

        # Determine exchange
        if code.startswith("6"):
            # Shanghai Stock Exchange
            return f"sh{code}"
        elif code.startswith(("0", "3")):
            # Shenzhen Stock Exchange (Main board: 000xxx, ChiNext: 300xxx)
            return f"sz{code}"
        else:
            raise ValueError(f"Unable to determine exchange for ticker: {ticker}")

    def _parse_ticker(self, ticker: str) -> str:
        """提取纯代码.

        Args:
            ticker: 标准格式代码，如 sh600519

        Returns:
            纯代码，如 600519

        Examples:
            >>> client._parse_ticker("sh600519")
            '600519'
        """
        match = re.search(r"(\d{6})", ticker)
        if not match:
            raise ValueError(f"Invalid ticker format: {ticker}")
        return match.group(1)

    def get_realtime_quote(self, ticker: str) -> Optional[dict]:
        """获取实时行情.

        使用 ak.stock_zh_a_spot_em() 获取沪深A股实时行情数据。

        Args:
            ticker: 股票代码

        Returns:
            行情数据字典，包含:
                - ticker: 股票代码
                - name: 股票名称
                - price: 当前价
                - open: 开盘价
                - high: 最高价
                - low: 最低价
                - pre_close: 昨收价
                - volume: 成交量
                - amount: 成交额
                - change_pct: 涨跌幅(%)
                - change_amount: 涨跌额
                - turnover_rate: 换手率
                - limit_up: 涨停价
                - limit_down: 跌停价
                - timestamp: 数据时间戳

            如果获取失败返回 None

        Notes:
            - 有5秒缓存，减少API调用频率
            - 涨跌停价按照主板±10%计算（科创板/创业板±20%暂不区分）
        """
        normalized_ticker = self._normalize_ticker(ticker)

        # Check cache
        if normalized_ticker in self._quote_cache:
            cached_time, cached_data = self._quote_cache[normalized_ticker]
            if datetime.now() - cached_time < timedelta(seconds=self._cache_ttl):
                return cached_data

        try:
            # Fetch all stocks spot data
            df = ak.stock_zh_a_spot_em()

            # Find target stock
            code = self._parse_ticker(normalized_ticker)
            stock_data = df[df["代码"] == code]

            if stock_data.empty:
                return None

            row = stock_data.iloc[0]

            # Calculate limit up/down (±10% for main board)
            pre_close = float(row["昨收"])
            limit_up = round(pre_close * 1.1, 2)
            limit_down = round(pre_close * 0.9, 2)

            # Build quote dict
            quote = {
                "ticker": normalized_ticker,
                "name": str(row["名称"]),
                "price": float(row["最新价"]),
                "open": float(row["今开"]),
                "high": float(row["最高"]),
                "low": float(row["最低"]),
                "pre_close": pre_close,
                "volume": float(row["成交量"]),
                "amount": float(row["成交额"]),
                "change_pct": float(row["涨跌幅"]),
                "change_amount": float(row["涨跌额"]),
                "turnover_rate": float(row["换手率"]),
                "limit_up": limit_up,
                "limit_down": limit_down,
                "timestamp": datetime.now(),
            }

            # Update cache
            self._quote_cache[normalized_ticker] = (datetime.now(), quote)

            return quote

        except Exception as e:
            print(f"Error fetching quote for {ticker}: {e}")
            return None

    def get_klines(
        self,
        ticker: str,
        period: str = "daily",
        limit: int = 100,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict]:
        """获取K线数据.

        使用 ak.stock_zh_a_hist() 获取历史行情数据（前复权）。

        Args:
            ticker: 股票代码
            period: K线周期，默认 daily（日线）
            limit: 返回数据条数，默认100
            start_date: 开始日期，格式 YYYYMMDD
            end_date: 结束日期，格式 YYYYMMDD

        Returns:
            K线数据列表，每条包含:
                - date: 日期
                - open: 开盘价
                - close: 收盘价
                - high: 最高价
                - low: 最低价
                - volume: 成交量
                - amount: 成交额
                - change_pct: 涨跌幅(%)

        Notes:
            - 数据按日期升序排列
            - 使用前复权（qfq）数据
        """
        normalized_ticker = self._normalize_ticker(ticker)
        code = self._parse_ticker(normalized_ticker)

        try:
            # Set default date range if not provided
            if end_date is None:
                end_date = datetime.now().strftime("%Y%m%d")
            if start_date is None:
                # Default to 1 year ago
                start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")

            # Fetch historical data
            df = ak.stock_zh_a_hist(
                symbol=code,
                period=period,
                start_date=start_date,
                end_date=end_date,
                adjust="qfq",  # 前复权
            )

            if df.empty:
                return []

            # Convert to list of dicts
            klines = []
            for _, row in df.iterrows():
                kline = {
                    "date": pd.to_datetime(row["日期"]).strftime("%Y-%m-%d"),
                    "open": float(row["开盘"]),
                    "close": float(row["收盘"]),
                    "high": float(row["最高"]),
                    "low": float(row["最低"]),
                    "volume": float(row["成交量"]),
                    "amount": float(row["成交额"]),
                    "change_pct": float(row["涨跌幅"]),
                }
                klines.append(kline)

            # Apply limit
            if limit > 0:
                klines = klines[-limit:]

            return klines

        except Exception as e:
            print(f"Error fetching klines for {ticker}: {e}")
            return []

    def get_stock_info(self, ticker: str) -> Optional[dict]:
        """获取股票基本信息.

        Args:
            ticker: 股票代码

        Returns:
            股票基本信息字典（可选实现）

        Notes:
            This is an optional method for future implementation.
        """
        # TODO: Implement if needed
        return None

    def get_news(self, ticker: str, limit: int = 10) -> list[dict]:
        """获取股票新闻.

        Args:
            ticker: 股票代码
            limit: 返回新闻条数

        Returns:
            新闻列表（可选实现）

        Notes:
            This is an optional method for future implementation.
        """
        # TODO: Implement if needed
        return []
