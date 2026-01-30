"""AkShare data client for fetching A-share market data."""

import re
from datetime import datetime, timedelta
from typing import Optional

import akshare as ak
import pandas as pd


class AkShareClient:
    """AkShare数据客户端 - A股行情数据获取."""

    # Class-level cache for stock name mapping (shared across instances)
    _stock_name_cache: dict[str, str] = {}
    _stock_name_cache_time: datetime | None = None
    _stock_name_cache_ttl = 3600  # 1 hour

    # Class-level cache for stock industry mapping
    _stock_industry_cache: dict[str, str] = {}
    _stock_industry_cache_ttl = 86400  # 24 hours (industry rarely changes)

    # Class-level cache for K-line data (shared across instances)
    # Key format: "{ticker}_{period}_{limit}" -> (cache_time, klines)
    _kline_cache: dict[str, tuple[datetime, list[dict]]] = {}
    _kline_cache_ttl = 3600  # 1 hour (K-line data changes infrequently)

    # Class-level cache for spot data (all A-shares)
    # This avoids re-fetching the full list for each ticker
    _spot_cache: tuple[datetime, pd.DataFrame] | None = None
    _spot_cache_ttl = 5  # 5 seconds during trading hours

    # Error state cache - avoid repeated failed API calls
    _spot_error_cache: tuple[datetime, bool] | None = None
    _spot_error_cache_ttl = 60  # 1 minute error cache

    def __init__(self):
        """Initialize AkShare client with cache."""
        self._quote_cache: dict[str, tuple[datetime, dict]] = {}
        self._cache_ttl = 5  # seconds for realtime quotes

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

    def _get_spot_data(self) -> Optional[pd.DataFrame]:
        """获取A股全市场实时行情数据（带缓存）.

        Returns:
            DataFrame containing all A-share spot data, or None if fetch fails

        Notes:
            - 成功数据缓存5秒
            - 失败状态缓存60秒，避免重复请求失败的API
        """
        # Check spot cache
        if AkShareClient._spot_cache is not None:
            cached_time, cached_df = AkShareClient._spot_cache
            if datetime.now() - cached_time < timedelta(seconds=AkShareClient._spot_cache_ttl):
                return cached_df

        # Check error cache - avoid repeated failed API calls
        if AkShareClient._spot_error_cache is not None:
            error_time, _ = AkShareClient._spot_error_cache
            if datetime.now() - error_time < timedelta(seconds=AkShareClient._spot_error_cache_ttl):
                return None  # Fast fail, skip API call

        try:
            df = ak.stock_zh_a_spot_em()
            AkShareClient._spot_cache = (datetime.now(), df)
            AkShareClient._spot_error_cache = None  # Clear error state on success
            return df
        except Exception as e:
            print(f"Error fetching spot data: {e}")
            # Cache error state to avoid repeated failures
            AkShareClient._spot_error_cache = (datetime.now(), True)
            return None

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

        # Check quote cache
        if normalized_ticker in self._quote_cache:
            cached_time, cached_data = self._quote_cache[normalized_ticker]
            if datetime.now() - cached_time < timedelta(seconds=self._cache_ttl):
                return cached_data

        try:
            # Fetch all stocks spot data (with caching)
            df = self._get_spot_data()
            if df is None:
                return None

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

            # Build quote dict - 使用安全访问避免 NaN
            def safe_float(value) -> float | None:
                """安全转换为 float，NaN 返回 None"""
                if pd.isna(value):
                    return None
                try:
                    return float(value)
                except (ValueError, TypeError):
                    return None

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
                "turnover_rate": safe_float(row["换手率"]),
                "limit_up": limit_up,
                "limit_down": limit_down,
                "timestamp": datetime.now(),
                # 基本面数据
                "pe_ratio": safe_float(row["市盈率-动态"]),
                "pb_ratio": safe_float(row["市净率"]),
                "market_cap": safe_float(row["总市值"]),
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
            - 有1小时缓存（日K线数据变化不频繁）
        """
        normalized_ticker = self._normalize_ticker(ticker)
        code = self._parse_ticker(normalized_ticker)

        # Set default date range if not provided
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")
        if start_date is None:
            # Default to 1 year ago
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")

        # Check K-line cache
        cache_key = f"{code}_{period}_{limit}_{start_date}_{end_date}"
        if cache_key in AkShareClient._kline_cache:
            cached_time, cached_klines = AkShareClient._kline_cache[cache_key]
            if datetime.now() - cached_time < timedelta(seconds=AkShareClient._kline_cache_ttl):
                return cached_klines

        try:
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

            # Update cache
            AkShareClient._kline_cache[cache_key] = (datetime.now(), klines)

            return klines

        except Exception as e:
            print(f"Error fetching klines for {ticker}: {e}")
            return []

    def _refresh_stock_name_cache(self) -> None:
        """刷新股票名称缓存."""
        try:
            df = ak.stock_info_a_code_name()
            AkShareClient._stock_name_cache = dict(zip(df["code"], df["name"]))
            AkShareClient._stock_name_cache_time = datetime.now()
        except Exception as e:
            print(f"Error refreshing stock name cache: {e}")

    def get_stock_name(self, ticker: str) -> Optional[str]:
        """获取股票名称.

        Args:
            ticker: 股票代码

        Returns:
            股票名称，如果找不到返回 None
        """
        # Check if cache needs refresh
        if (
            AkShareClient._stock_name_cache_time is None
            or datetime.now() - AkShareClient._stock_name_cache_time
            > timedelta(seconds=AkShareClient._stock_name_cache_ttl)
        ):
            self._refresh_stock_name_cache()

        code = self._parse_ticker(self._normalize_ticker(ticker))
        return AkShareClient._stock_name_cache.get(code)

    def get_stock_info(self, ticker: str) -> Optional[dict]:
        """获取股票基本信息.

        Args:
            ticker: 股票代码

        Returns:
            股票基本信息字典，包含:
                - ticker: 股票代码
                - name: 股票名称
        """
        name = self.get_stock_name(ticker)
        if name:
            return {
                "ticker": ticker,
                "name": name,
            }
        return None

    def get_stock_individual_info(self, ticker: str) -> Optional[dict]:
        """获取股票个股信息（行业、市值等）.

        使用 ak.stock_individual_info_em() 获取个股信息。
        结果会缓存24小时。

        Args:
            ticker: 股票代码

        Returns:
            字典包含:
                - industry: 所属行业
                - market_cap: 总市值（元）
            如果获取失败返回 None
        """
        code = self._parse_ticker(self._normalize_ticker(ticker))

        # Check cache first (cache stores full info dict)
        cache_key = f"{code}_info"
        if cache_key in AkShareClient._stock_industry_cache:
            return AkShareClient._stock_industry_cache[cache_key]

        try:
            df = ak.stock_individual_info_em(symbol=code)
            if df.empty:
                return None

            info = {}

            # 提取行业
            industry_row = df[df["item"] == "行业"]
            if not industry_row.empty:
                info["industry"] = str(industry_row.iloc[0]["value"])

            # 提取总市值
            market_cap_row = df[df["item"] == "总市值"]
            if not market_cap_row.empty:
                try:
                    info["market_cap"] = float(market_cap_row.iloc[0]["value"])
                except (ValueError, TypeError):
                    info["market_cap"] = None

            # Cache the result
            AkShareClient._stock_industry_cache[cache_key] = info
            # Also cache industry separately for backward compatibility
            if "industry" in info:
                AkShareClient._stock_industry_cache[code] = info["industry"]

            return info

        except Exception as e:
            print(f"Error fetching individual info for {ticker}: {e}")
            return None

    def get_stock_industry(self, ticker: str) -> Optional[str]:
        """获取股票所属行业.

        Args:
            ticker: 股票代码

        Returns:
            行业名称，如果获取失败返回 None
        """
        code = self._parse_ticker(self._normalize_ticker(ticker))

        # Check simple cache first
        if code in AkShareClient._stock_industry_cache:
            cached = AkShareClient._stock_industry_cache[code]
            # Could be string (old format) or dict (new format)
            if isinstance(cached, str):
                return cached

        # Get full info
        info = self.get_stock_individual_info(ticker)
        return info.get("industry") if info else None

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
