"""
测试工作记忆模块
"""

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.memory import WorkingMemory, WorkingMemoryStore


class TestWorkingMemory:
    """测试WorkingMemory数据类"""

    def test_get_context(self):
        """测试获取上下文"""
        memory = WorkingMemory(
            current_positions=[
                {"ticker": "600519", "quantity": 100, "profit_loss_pct": 0.05}
            ],
            today_trades=[
                {"ticker": "600519", "direction": "BUY", "quantity": 100, "pnl": 0.0}
            ],
            market_sentiment=0.3,
            active_alerts=[],
        )
        context = memory.get_context()

        assert "positions_summary" in context
        assert "today_pnl" in context
        assert "today_trade_count" in context
        assert "active_alerts" in context
        assert "market_sentiment" in context
        assert "last_updated" in context

        assert context["market_sentiment"] == 0.3
        assert context["today_trade_count"] == 1
        assert "600519" in context["positions_summary"]

    def test_summarize_positions(self):
        """测试持仓摘要"""
        memory = WorkingMemory(
            current_positions=[
                {"ticker": "600519", "quantity": 100, "profit_loss_pct": 0.05},
                {"ticker": "000001", "quantity": 200, "profit_loss_pct": -0.02},
            ]
        )
        summary = memory._summarize_positions()

        assert "600519: 100股, 盈亏5.0%" in summary
        assert "000001: 200股, 盈亏-2.0%" in summary

    def test_summarize_positions_empty(self):
        """测试空持仓摘要"""
        memory = WorkingMemory()
        summary = memory._summarize_positions()
        assert summary == "无持仓"

    def test_calc_today_pnl(self):
        """测试计算今日盈亏"""
        memory = WorkingMemory(
            today_trades=[
                {"ticker": "600519", "pnl": 100.0},
                {"ticker": "000001", "pnl": -50.0},
                {"ticker": "600036", "pnl": 25.5},
            ]
        )
        pnl = memory._calc_today_pnl()
        assert pnl == 75.5

    def test_add_position_update_existing(self):
        """测试添加/更新持仓 - 相同ticker应该更新而非重复"""
        memory = WorkingMemory()

        # 添加新持仓
        memory.add_position({"ticker": "600519", "quantity": 100})
        assert len(memory.current_positions) == 1
        assert memory.current_positions[0]["quantity"] == 100

        # 更新同一ticker
        memory.add_position({"ticker": "600519", "quantity": 150})
        assert len(memory.current_positions) == 1
        assert memory.current_positions[0]["quantity"] == 150

        # 添加不同ticker
        memory.add_position({"ticker": "000001", "quantity": 200})
        assert len(memory.current_positions) == 2

    def test_remove_position(self):
        """测试移除持仓"""
        memory = WorkingMemory(
            current_positions=[
                {"ticker": "600519", "quantity": 100},
                {"ticker": "000001", "quantity": 200},
            ]
        )

        memory.remove_position("600519")
        assert len(memory.current_positions) == 1
        assert memory.current_positions[0]["ticker"] == "000001"

    def test_add_trade(self):
        """测试添加交易记录"""
        memory = WorkingMemory()
        memory.add_trade({"ticker": "600519", "direction": "BUY"})
        memory.add_trade({"ticker": "000001", "direction": "SELL"})

        assert len(memory.today_trades) == 2

    def test_add_alert(self):
        """测试添加告警"""
        memory = WorkingMemory()
        memory.add_alert({"type": "price_alert", "ticker": "600519"})

        assert len(memory.active_alerts) == 1

    def test_clear_alerts(self):
        """测试清空告警"""
        memory = WorkingMemory(
            active_alerts=[
                {"type": "price_alert", "ticker": "600519"},
                {"type": "volume_alert", "ticker": "000001"},
            ]
        )

        memory.clear_alerts()
        assert len(memory.active_alerts) == 0

    def test_update_sentiment_clamp(self):
        """测试情绪值更新 - 应该clamp到[-1, 1]"""
        memory = WorkingMemory()

        # 正常值
        memory.update_sentiment(0.5)
        assert memory.market_sentiment == 0.5

        # 超过上限
        memory.update_sentiment(1.5)
        assert memory.market_sentiment == 1.0

        # 低于下限
        memory.update_sentiment(-1.5)
        assert memory.market_sentiment == -1.0

        # 边界值
        memory.update_sentiment(1.0)
        assert memory.market_sentiment == 1.0

        memory.update_sentiment(-1.0)
        assert memory.market_sentiment == -1.0


@pytest.mark.asyncio
class TestWorkingMemoryStore:
    """测试WorkingMemoryStore Redis存储"""

    @pytest.fixture
    def mock_redis(self):
        """创建mock Redis客户端"""
        redis = MagicMock()
        redis.hset = AsyncMock()
        redis.hgetall = AsyncMock(return_value={})
        redis.rpush = AsyncMock()
        redis.lrange = AsyncMock(return_value=[])
        redis.set = AsyncMock()
        redis.get = AsyncMock(return_value=None)
        redis.delete = AsyncMock()
        return redis

    @pytest.fixture
    def store(self, mock_redis):
        """创建WorkingMemoryStore实例"""
        return WorkingMemoryStore(mock_redis)

    async def test_save_position(self, store, mock_redis):
        """测试保存持仓"""
        await store.save_position(
            "2025-01-16", "600519", {"quantity": 100, "profit_loss_pct": 0.05}
        )

        mock_redis.hset.assert_called_once()
        call_args = mock_redis.hset.call_args
        assert "alphamate:working:2025-01-16:positions" in call_args[0]
        assert "600519" in call_args[0]

    async def test_save_trade(self, store, mock_redis):
        """测试保存交易记录"""
        await store.save_trade(
            "2025-01-16",
            {"ticker": "600519", "direction": "BUY", "quantity": 100},
        )

        mock_redis.rpush.assert_called_once()
        call_args = mock_redis.rpush.call_args
        assert "alphamate:working:2025-01-16:trades" in call_args[0]

    async def test_save_alert(self, store, mock_redis):
        """测试保存告警"""
        await store.save_alert(
            "2025-01-16", {"type": "price_alert", "ticker": "600519"}
        )

        mock_redis.rpush.assert_called_once()
        call_args = mock_redis.rpush.call_args
        assert "alphamate:working:2025-01-16:alerts" in call_args[0]

    async def test_save_sentiment(self, store, mock_redis):
        """测试保存情绪值"""
        await store.save_sentiment("2025-01-16", 0.5)

        mock_redis.set.assert_called_once()
        call_args = mock_redis.set.call_args
        assert "alphamate:working:2025-01-16:sentiment" in call_args[0]
        assert call_args[0][1] == "0.5"

    async def test_load_memory(self, store, mock_redis):
        """测试加载完整工作记忆"""
        # 模拟Redis返回数据
        mock_redis.hgetall.return_value = {
            b"600519": b'{"ticker": "600519", "quantity": 100, "profit_loss_pct": 0.05}'
        }
        mock_redis.lrange.side_effect = [
            # trades
            [b'{"ticker": "600519", "direction": "BUY", "quantity": 100, "pnl": 0.0}'],
            # alerts
            [b'{"type": "price_alert", "ticker": "600519"}'],
        ]
        mock_redis.get.return_value = b"0.3"

        memory = await store.load("2025-01-16")

        assert memory is not None
        assert len(memory.current_positions) == 1
        assert memory.current_positions[0]["ticker"] == "600519"
        assert len(memory.today_trades) == 1
        assert len(memory.active_alerts) == 1
        assert memory.market_sentiment == 0.3

    async def test_load_memory_empty(self, store, mock_redis):
        """测试加载空工作记忆"""
        mock_redis.hgetall.return_value = {}
        mock_redis.lrange.return_value = []
        mock_redis.get.return_value = None

        memory = await store.load("2025-01-16")

        assert memory is not None
        assert len(memory.current_positions) == 0
        assert len(memory.today_trades) == 0
        assert len(memory.active_alerts) == 0
        assert memory.market_sentiment == 0.0

    async def test_clear(self, store, mock_redis):
        """测试清空日期数据"""
        await store.clear("2025-01-16")

        mock_redis.delete.assert_called_once()
        call_args = mock_redis.delete.call_args[0]
        assert "alphamate:working:2025-01-16:positions" in call_args
        assert "alphamate:working:2025-01-16:trades" in call_args
        assert "alphamate:working:2025-01-16:alerts" in call_args
        assert "alphamate:working:2025-01-16:sentiment" in call_args

    async def test_save_memory(self, store, mock_redis):
        """测试保存完整工作记忆"""
        memory = WorkingMemory(
            current_positions=[
                {"ticker": "600519", "quantity": 100, "profit_loss_pct": 0.05}
            ],
            today_trades=[
                {"ticker": "600519", "direction": "BUY", "quantity": 100, "pnl": 0.0}
            ],
            market_sentiment=0.3,
            active_alerts=[{"type": "price_alert", "ticker": "600519"}],
        )

        await store.save_memory("2025-01-16", memory)

        # 验证先清空
        mock_redis.delete.assert_called_once()

        # 验证保存各项数据
        assert mock_redis.hset.call_count == 1  # positions
        assert mock_redis.rpush.call_count == 2  # trades + alerts
        mock_redis.set.assert_called_once()  # sentiment

    async def test_key_generation(self, store):
        """测试key生成"""
        key = store._key("2025-01-16", "positions")
        assert key == "alphamate:working:2025-01-16:positions"

        key = store._key("2025-01-16", "trades")
        assert key == "alphamate:working:2025-01-16:trades"

    async def test_load_memory_bytes_handling(self, store, mock_redis):
        """测试bytes解码处理"""
        # 混合bytes和str类型
        mock_redis.hgetall.return_value = {
            "600519": '{"ticker": "600519", "quantity": 100}'  # str
        }
        mock_redis.lrange.side_effect = [
            ['{"ticker": "600519"}'],  # str
            [],
        ]
        mock_redis.get.return_value = "0.5"  # str

        memory = await store.load("2025-01-16")

        assert memory is not None
        assert memory.current_positions[0]["ticker"] == "600519"
        assert memory.market_sentiment == 0.5
