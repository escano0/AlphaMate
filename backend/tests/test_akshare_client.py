"""Tests for AkShare client and quote service."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from app.services.data.akshare_client import AkShareClient
from app.services.data.quote_service import QuoteService


class TestAkShareClient:
    """Test cases for AkShareClient."""

    @pytest.fixture
    def client(self):
        """Create AkShareClient instance."""
        return AkShareClient()

    def test_normalize_ticker_sh(self, client):
        """Test normalizing Shanghai stock codes."""
        assert client._normalize_ticker("600519") == "sh600519"
        assert client._normalize_ticker("600519.SH") == "sh600519"
        assert client._normalize_ticker("sh600519") == "sh600519"
        assert client._normalize_ticker("600000") == "sh600000"

    def test_normalize_ticker_sz(self, client):
        """Test normalizing Shenzhen stock codes."""
        assert client._normalize_ticker("000001") == "sz000001"
        assert client._normalize_ticker("000001.SZ") == "sz000001"
        assert client._normalize_ticker("sz000001") == "sz000001"
        assert client._normalize_ticker("300750") == "sz300750"
        assert client._normalize_ticker("300750.SZ") == "sz300750"

    def test_normalize_ticker_invalid(self, client):
        """Test normalizing invalid ticker codes."""
        with pytest.raises(ValueError, match="Invalid ticker format"):
            client._normalize_ticker("abc")
        with pytest.raises(ValueError, match="Invalid ticker format"):
            client._normalize_ticker("12345")  # Not 6 digits

    def test_normalize_ticker_unknown_exchange(self, client):
        """Test normalizing ticker with unknown exchange prefix."""
        with pytest.raises(ValueError, match="Unable to determine exchange"):
            client._normalize_ticker("999999")  # Invalid prefix

    def test_parse_ticker(self, client):
        """Test extracting pure code from normalized ticker."""
        assert client._parse_ticker("sh600519") == "600519"
        assert client._parse_ticker("sz000001") == "000001"
        assert client._parse_ticker("sz300750") == "300750"

    def test_parse_ticker_invalid(self, client):
        """Test parsing invalid ticker."""
        with pytest.raises(ValueError, match="Invalid ticker format"):
            client._parse_ticker("invalid")

    @patch("app.services.data.akshare_client.ak")
    def test_get_realtime_quote(self, mock_ak, client):
        """Test getting realtime quote data."""
        # Create mock DataFrame
        mock_df = pd.DataFrame(
            {
                "代码": ["600519"],
                "名称": ["贵州茅台"],
                "最新价": [1800.0],
                "今开": [1790.0],
                "最高": [1820.0],
                "最低": [1785.0],
                "昨收": [1795.0],
                "成交量": [1000000.0],
                "成交额": [1800000000.0],
                "涨跌幅": [0.28],
                "涨跌额": [5.0],
                "换手率": [0.5],
            }
        )
        mock_ak.stock_zh_a_spot_em.return_value = mock_df

        # Test get quote
        quote = client.get_realtime_quote("600519")

        assert quote is not None
        assert quote["ticker"] == "sh600519"
        assert quote["name"] == "贵州茅台"
        assert quote["price"] == 1800.0
        assert quote["open"] == 1790.0
        assert quote["high"] == 1820.0
        assert quote["low"] == 1785.0
        assert quote["pre_close"] == 1795.0
        assert quote["volume"] == 1000000.0
        assert quote["amount"] == 1800000000.0
        assert quote["change_pct"] == 0.28
        assert quote["change_amount"] == 5.0
        assert quote["turnover_rate"] == 0.5
        assert quote["limit_up"] == round(1795.0 * 1.1, 2)
        assert quote["limit_down"] == round(1795.0 * 0.9, 2)
        assert isinstance(quote["timestamp"], datetime)

    @patch("app.services.data.akshare_client.ak")
    def test_get_realtime_quote_not_found(self, mock_ak, client):
        """Test getting quote for non-existent stock."""
        # Create empty DataFrame
        mock_df = pd.DataFrame(
            {
                "代码": [],
                "名称": [],
                "最新价": [],
                "今开": [],
                "最高": [],
                "最低": [],
                "昨收": [],
                "成交量": [],
                "成交额": [],
                "涨跌幅": [],
                "涨跌额": [],
                "换手率": [],
            }
        )
        mock_ak.stock_zh_a_spot_em.return_value = mock_df

        # Test get quote
        quote = client.get_realtime_quote("600519")
        assert quote is None

    @patch("app.services.data.akshare_client.ak")
    def test_get_realtime_quote_cache(self, mock_ak, client):
        """Test quote caching mechanism."""
        # Create mock DataFrame
        mock_df = pd.DataFrame(
            {
                "代码": ["600519"],
                "名称": ["贵州茅台"],
                "最新价": [1800.0],
                "今开": [1790.0],
                "最高": [1820.0],
                "最低": [1785.0],
                "昨收": [1795.0],
                "成交量": [1000000.0],
                "成交额": [1800000000.0],
                "涨跌幅": [0.28],
                "涨跌额": [5.0],
                "换手率": [0.5],
            }
        )
        mock_ak.stock_zh_a_spot_em.return_value = mock_df

        # First call should fetch from API
        quote1 = client.get_realtime_quote("600519")
        assert mock_ak.stock_zh_a_spot_em.call_count == 1

        # Second call within cache TTL should use cache
        quote2 = client.get_realtime_quote("600519")
        assert mock_ak.stock_zh_a_spot_em.call_count == 1  # No additional call
        assert quote1 == quote2

    @patch("app.services.data.akshare_client.ak")
    def test_get_realtime_quote_error(self, mock_ak, client):
        """Test handling API errors."""
        mock_ak.stock_zh_a_spot_em.side_effect = Exception("API Error")

        quote = client.get_realtime_quote("600519")
        assert quote is None

    @patch("app.services.data.akshare_client.ak")
    def test_get_klines(self, mock_ak, client):
        """Test getting K-line data."""
        # Create mock DataFrame
        mock_df = pd.DataFrame(
            {
                "日期": ["2024-01-01", "2024-01-02", "2024-01-03"],
                "开盘": [1800.0, 1810.0, 1820.0],
                "收盘": [1810.0, 1820.0, 1815.0],
                "最高": [1820.0, 1825.0, 1830.0],
                "最低": [1795.0, 1805.0, 1810.0],
                "成交量": [1000000.0, 1100000.0, 1200000.0],
                "成交额": [1800000000.0, 1990000000.0, 2184000000.0],
                "涨跌幅": [0.5, 0.55, -0.27],
            }
        )
        mock_ak.stock_zh_a_hist.return_value = mock_df

        # Test get klines
        klines = client.get_klines("600519", period="daily", limit=3)

        assert len(klines) == 3
        assert klines[0]["date"] == "2024-01-01"
        assert klines[0]["open"] == 1800.0
        assert klines[0]["close"] == 1810.0
        assert klines[0]["high"] == 1820.0
        assert klines[0]["low"] == 1795.0
        assert klines[0]["volume"] == 1000000.0
        assert klines[0]["amount"] == 1800000000.0
        assert klines[0]["change_pct"] == 0.5

    @patch("app.services.data.akshare_client.ak")
    def test_get_klines_empty(self, mock_ak, client):
        """Test getting K-lines for non-existent stock."""
        mock_df = pd.DataFrame(
            {
                "日期": [],
                "开盘": [],
                "收盘": [],
                "最高": [],
                "最低": [],
                "成交量": [],
                "成交额": [],
                "涨跌幅": [],
            }
        )
        mock_ak.stock_zh_a_hist.return_value = mock_df

        klines = client.get_klines("600519")
        assert klines == []

    @patch("app.services.data.akshare_client.ak")
    def test_get_klines_with_limit(self, mock_ak, client):
        """Test K-line limit functionality."""
        # Create mock DataFrame with 5 rows
        mock_df = pd.DataFrame(
            {
                "日期": [
                    "2024-01-01",
                    "2024-01-02",
                    "2024-01-03",
                    "2024-01-04",
                    "2024-01-05",
                ],
                "开盘": [1800.0, 1810.0, 1820.0, 1815.0, 1825.0],
                "收盘": [1810.0, 1820.0, 1815.0, 1825.0, 1830.0],
                "最高": [1820.0, 1825.0, 1830.0, 1835.0, 1840.0],
                "最低": [1795.0, 1805.0, 1810.0, 1810.0, 1820.0],
                "成交量": [1000000.0] * 5,
                "成交额": [1800000000.0] * 5,
                "涨跌幅": [0.5, 0.55, -0.27, 0.55, 0.27],
            }
        )
        mock_ak.stock_zh_a_hist.return_value = mock_df

        # Request only last 2 rows
        klines = client.get_klines("600519", limit=2)
        assert len(klines) == 2
        assert klines[0]["date"] == "2024-01-04"
        assert klines[1]["date"] == "2024-01-05"

    @patch("app.services.data.akshare_client.ak")
    def test_get_klines_error(self, mock_ak, client):
        """Test handling K-line API errors."""
        mock_ak.stock_zh_a_hist.side_effect = Exception("API Error")

        klines = client.get_klines("600519")
        assert klines == []


class TestQuoteService:
    """Test cases for QuoteService."""

    @pytest.fixture
    def mock_client(self):
        """Create mock AkShareClient."""
        return MagicMock(spec=AkShareClient)

    @pytest.fixture
    def service(self, mock_client):
        """Create QuoteService with mock client."""
        return QuoteService(client=mock_client)

    def test_is_within_hours_morning(self, service):
        """Test time checking during morning session."""
        assert service._is_within_hours(10, 0) is True  # 10:00 AM
        assert service._is_within_hours(9, 30) is True  # 9:30 AM (start)
        assert service._is_within_hours(11, 30) is True  # 11:30 AM (end)

    def test_is_within_hours_afternoon(self, service):
        """Test time checking during afternoon session."""
        assert service._is_within_hours(14, 0) is True  # 2:00 PM
        assert service._is_within_hours(13, 0) is True  # 1:00 PM (start)
        assert service._is_within_hours(15, 0) is True  # 3:00 PM (end)

    def test_is_within_hours_lunch(self, service):
        """Test time checking during lunch break."""
        assert service._is_within_hours(12, 0) is False  # 12:00 PM
        assert service._is_within_hours(12, 30) is False  # 12:30 PM

    def test_is_within_hours_outside(self, service):
        """Test time checking outside trading hours."""
        assert service._is_within_hours(9, 0) is False  # Before market open
        assert service._is_within_hours(16, 0) is False  # After market close
        assert service._is_within_hours(0, 0) is False  # Midnight

    @patch("app.services.data.quote_service.datetime")
    def test_is_trading_time_during_morning(self, mock_datetime, service):
        """Test trading time check during morning session."""
        # Mock Wednesday at 10:00 AM
        mock_now = MagicMock()
        mock_now.weekday.return_value = 2  # Wednesday
        mock_now.hour = 10
        mock_now.minute = 0
        mock_datetime.now.return_value = mock_now

        assert service.is_trading_time() is True

    @patch("app.services.data.quote_service.datetime")
    def test_is_trading_time_during_lunch(self, mock_datetime, service):
        """Test trading time check during lunch break."""
        # Mock Wednesday at 12:30 PM
        mock_now = MagicMock()
        mock_now.weekday.return_value = 2  # Wednesday
        mock_now.hour = 12
        mock_now.minute = 30
        mock_datetime.now.return_value = mock_now

        assert service.is_trading_time() is False

    @patch("app.services.data.quote_service.datetime")
    def test_is_trading_time_weekend(self, mock_datetime, service):
        """Test trading time check on weekend."""
        # Mock Saturday at 10:00 AM
        mock_now = MagicMock()
        mock_now.weekday.return_value = 5  # Saturday
        mock_now.hour = 10
        mock_now.minute = 0
        mock_datetime.now.return_value = mock_now

        assert service.is_trading_time() is False

        # Mock Sunday at 14:00
        mock_now.weekday.return_value = 6  # Sunday
        mock_now.hour = 14
        mock_now.minute = 0
        mock_datetime.now.return_value = mock_now

        assert service.is_trading_time() is False

    def test_get_quote(self, service, mock_client):
        """Test getting quote."""
        mock_quote = {"ticker": "sh600519", "price": 1800.0}
        mock_client.get_realtime_quote.return_value = mock_quote

        quote = service.get_quote("600519")

        assert quote == mock_quote
        mock_client.get_realtime_quote.assert_called_once_with("600519")

    def test_get_batch_quotes(self, service, mock_client):
        """Test getting multiple quotes."""
        mock_client.get_realtime_quote.side_effect = [
            {"ticker": "sh600519", "price": 1800.0},
            {"ticker": "sz000001", "price": 15.0},
            None,  # Failed quote
        ]

        quotes = service.get_batch_quotes(["600519", "000001", "999999"])

        assert len(quotes) == 3
        assert quotes["600519"]["price"] == 1800.0
        assert quotes["000001"]["price"] == 15.0
        assert quotes["999999"] is None

    def test_get_klines(self, service, mock_client):
        """Test getting K-lines."""
        mock_klines = [
            {"date": "2024-01-01", "close": 1800.0},
            {"date": "2024-01-02", "close": 1810.0},
        ]
        mock_client.get_klines.return_value = mock_klines

        klines = service.get_klines("600519", period="daily", limit=2)

        assert klines == mock_klines
        mock_client.get_klines.assert_called_once_with("600519", "daily", 2)

    def test_check_near_limit_up(self, service, mock_client):
        """Test checking near limit up."""
        mock_quote = {
            "price": 1974.0,  # Close to limit up
            "limit_up": 1975.0,
            "limit_down": 1615.0,
        }
        mock_client.get_realtime_quote.return_value = mock_quote

        result = service.check_near_limit("600519", threshold=0.01)

        assert result["near_limit_up"] is True
        assert result["near_limit_down"] is False
        assert result["current_price"] == 1974.0
        assert result["limit_up"] == 1975.0
        assert result["limit_down"] == 1615.0
        assert result["distance_to_up"] < 0.01

    def test_check_near_limit_down(self, service, mock_client):
        """Test checking near limit down."""
        mock_quote = {
            "price": 1616.0,  # Close to limit down
            "limit_up": 1975.0,
            "limit_down": 1615.0,
        }
        mock_client.get_realtime_quote.return_value = mock_quote

        result = service.check_near_limit("600519", threshold=0.01)

        assert result["near_limit_up"] is False
        assert result["near_limit_down"] is True
        assert result["distance_to_down"] < 0.01

    def test_check_near_limit_normal(self, service, mock_client):
        """Test checking when not near any limit."""
        mock_quote = {
            "price": 1800.0,  # Middle range
            "limit_up": 1975.0,
            "limit_down": 1615.0,
        }
        mock_client.get_realtime_quote.return_value = mock_quote

        result = service.check_near_limit("600519", threshold=0.01)

        assert result["near_limit_up"] is False
        assert result["near_limit_down"] is False
        assert result["distance_to_up"] > 0.01
        assert result["distance_to_down"] > 0.01

    def test_check_near_limit_no_quote(self, service, mock_client):
        """Test checking when quote fetch fails."""
        mock_client.get_realtime_quote.return_value = None

        result = service.check_near_limit("600519")

        assert result["near_limit_up"] is False
        assert result["near_limit_down"] is False
        assert result["distance_to_up"] == 1.0
        assert result["distance_to_down"] == 1.0
        assert result["current_price"] == 0.0
