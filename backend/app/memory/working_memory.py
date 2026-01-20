"""
工作记忆 - 当日交易上下文，存储在Redis
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class WorkingMemory:
    """工作记忆 - 当日交易上下文，存储在Redis"""

    current_positions: list[dict] = field(default_factory=list)
    today_trades: list[dict] = field(default_factory=list)
    market_sentiment: float = 0.0  # -1 到 1
    active_alerts: list[dict] = field(default_factory=list)
    last_updated: datetime = field(default_factory=datetime.now)

    def get_context(self) -> dict:
        """
        获取Prompt注入的上下文
        Returns: {
            positions_summary: str,
            today_pnl: float,
            today_trade_count: int,
            active_alerts: list,
            market_sentiment: float,
            last_updated: str
        }
        """
        return {
            "positions_summary": self._summarize_positions(),
            "today_pnl": self._calc_today_pnl(),
            "today_trade_count": len(self.today_trades),
            "active_alerts": self.active_alerts,
            "market_sentiment": self.market_sentiment,
            "last_updated": self.last_updated.isoformat(),
        }

    def _summarize_positions(self) -> str:
        """生成持仓摘要: '600519: 100股, 盈亏5.0%; 000001: 200股, 盈亏-2.0%'"""
        if not self.current_positions:
            return "无持仓"

        summaries = []
        for pos in self.current_positions:
            ticker = pos.get("ticker", "未知")
            quantity = pos.get("quantity", 0)
            profit_loss_pct = pos.get("profit_loss_pct", 0.0)
            summaries.append(
                f"{ticker}: {quantity}股, 盈亏{profit_loss_pct * 100:.1f}%"
            )

        return "; ".join(summaries)

    def _calc_today_pnl(self) -> float:
        """计算今日盈亏总额"""
        total_pnl = 0.0
        for trade in self.today_trades:
            pnl = trade.get("pnl", 0.0)
            total_pnl += pnl
        return total_pnl

    def add_position(self, position: dict) -> None:
        """添加或更新持仓 (by ticker)"""
        ticker = position.get("ticker")
        if not ticker:
            return

        # 查找是否已存在该ticker
        for i, pos in enumerate(self.current_positions):
            if pos.get("ticker") == ticker:
                # 更新现有持仓
                self.current_positions[i] = position
                return

        # 新增持仓
        self.current_positions.append(position)

    def remove_position(self, ticker: str) -> None:
        """移除持仓"""
        self.current_positions = [
            pos for pos in self.current_positions if pos.get("ticker") != ticker
        ]

    def add_trade(self, trade: dict) -> None:
        """添加交易记录"""
        self.today_trades.append(trade)

    def add_alert(self, alert: dict) -> None:
        """添加告警"""
        self.active_alerts.append(alert)

    def clear_alerts(self) -> None:
        """清空告警"""
        self.active_alerts.clear()

    def update_sentiment(self, sentiment: float) -> None:
        """更新情绪值，clamp到[-1, 1]"""
        self.market_sentiment = max(-1.0, min(1.0, sentiment))


class WorkingMemoryStore:
    """
    工作记忆Redis存储

    Key结构:
    - alphamate:working:{date}:positions    # Hash - 当日持仓
    - alphamate:working:{date}:trades       # List - 当日交易记录
    - alphamate:working:{date}:alerts       # List - 活跃告警
    - alphamate:working:{date}:sentiment    # String - 市场情绪值
    """

    KEY_PREFIX = "alphamate:working"

    def __init__(self, redis_client):
        """redis_client: redis.asyncio.Redis instance"""
        self.redis = redis_client

    def _key(self, date: str, suffix: str) -> str:
        """生成key: alphamate:working:2025-01-16:positions"""
        return f"{self.KEY_PREFIX}:{date}:{suffix}"

    async def save_position(
        self, date: str, ticker: str, position_data: dict
    ) -> None:
        """HSET positions hash"""
        key = self._key(date, "positions")
        value = json.dumps(position_data, ensure_ascii=False)
        await self.redis.hset(key, ticker, value)

    async def save_trade(self, date: str, trade_data: dict) -> None:
        """RPUSH trades list"""
        key = self._key(date, "trades")
        value = json.dumps(trade_data, ensure_ascii=False)
        await self.redis.rpush(key, value)

    async def save_alert(self, date: str, alert_data: dict) -> None:
        """RPUSH alerts list"""
        key = self._key(date, "alerts")
        value = json.dumps(alert_data, ensure_ascii=False)
        await self.redis.rpush(key, value)

    async def save_sentiment(self, date: str, sentiment: float) -> None:
        """SET sentiment string"""
        key = self._key(date, "sentiment")
        await self.redis.set(key, str(sentiment))

    async def load(self, date: str) -> Optional[WorkingMemory]:
        """
        从Redis加载完整工作记忆
        - HGETALL positions
        - LRANGE trades 0 -1
        - LRANGE alerts 0 -1
        - GET sentiment
        Handle bytes decoding
        """
        # 加载持仓
        positions_key = self._key(date, "positions")
        positions_data = await self.redis.hgetall(positions_key)
        positions = []
        for ticker_bytes, data_bytes in positions_data.items():
            ticker = (
                ticker_bytes.decode("utf-8")
                if isinstance(ticker_bytes, bytes)
                else ticker_bytes
            )
            data_str = (
                data_bytes.decode("utf-8")
                if isinstance(data_bytes, bytes)
                else data_bytes
            )
            position = json.loads(data_str)
            positions.append(position)

        # 加载交易记录
        trades_key = self._key(date, "trades")
        trades_data = await self.redis.lrange(trades_key, 0, -1)
        trades = []
        for trade_bytes in trades_data:
            trade_str = (
                trade_bytes.decode("utf-8")
                if isinstance(trade_bytes, bytes)
                else trade_bytes
            )
            trade = json.loads(trade_str)
            trades.append(trade)

        # 加载告警
        alerts_key = self._key(date, "alerts")
        alerts_data = await self.redis.lrange(alerts_key, 0, -1)
        alerts = []
        for alert_bytes in alerts_data:
            alert_str = (
                alert_bytes.decode("utf-8")
                if isinstance(alert_bytes, bytes)
                else alert_bytes
            )
            alert = json.loads(alert_str)
            alerts.append(alert)

        # 加载情绪值
        sentiment_key = self._key(date, "sentiment")
        sentiment_data = await self.redis.get(sentiment_key)
        sentiment = 0.0
        if sentiment_data:
            sentiment_str = (
                sentiment_data.decode("utf-8")
                if isinstance(sentiment_data, bytes)
                else sentiment_data
            )
            sentiment = float(sentiment_str)

        # 构建WorkingMemory对象
        memory = WorkingMemory(
            current_positions=positions,
            today_trades=trades,
            market_sentiment=sentiment,
            active_alerts=alerts,
            last_updated=datetime.now(),
        )

        return memory

    async def clear(self, date: str) -> None:
        """DELETE all keys for date"""
        keys = [
            self._key(date, "positions"),
            self._key(date, "trades"),
            self._key(date, "alerts"),
            self._key(date, "sentiment"),
        ]
        await self.redis.delete(*keys)

    async def save_memory(self, date: str, memory: WorkingMemory) -> None:
        """保存完整工作记忆 (clear then save all)"""
        # 清空现有数据
        await self.clear(date)

        # 保存持仓
        for position in memory.current_positions:
            ticker = position.get("ticker")
            if ticker:
                await self.save_position(date, ticker, position)

        # 保存交易记录
        for trade in memory.today_trades:
            await self.save_trade(date, trade)

        # 保存告警
        for alert in memory.active_alerts:
            await self.save_alert(date, alert)

        # 保存情绪值
        await self.save_sentiment(date, memory.market_sentiment)
