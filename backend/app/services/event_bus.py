"""
Event Bus - 事件总线
用于在不同组件间发布/订阅事件
"""

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Coroutine, Optional

logger = logging.getLogger(__name__)


class EventType(str, Enum):
    """事件类型"""

    # 行情事件
    QUOTE_UPDATE = "quote"  # 行情更新

    # 决策事件
    DECISION_NEW = "decision"  # 新决策生成
    DECISION_APPROVED = "decision_approved"  # 决策已批准
    DECISION_REJECTED = "decision_rejected"  # 决策已拒绝

    # 交易事件
    TRADE_EXECUTED = "trade"  # 成交通知
    TRADE_PENDING = "trade_pending"  # 订单待成交
    TRADE_FAILED = "trade_failed"  # 订单失败

    # 风控事件
    ALERT = "alert"  # 风控告警
    ALERT_RESOLVED = "alert_resolved"  # 告警解除

    # 系统事件
    SYSTEM_STATUS = "system_status"  # 系统状态
    HEARTBEAT = "heartbeat"  # 心跳


@dataclass
class Event:
    """事件对象"""

    type: EventType
    data: dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)
    source: str = "system"

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "type": self.type.value,
            "data": self.data,
            "timestamp": self.timestamp.isoformat(),
            "source": self.source,
        }


# 事件处理器类型
EventHandler = Callable[[Event], Coroutine[Any, Any, None]]


class EventBus:
    """
    事件总线

    支持异步事件发布/订阅模式
    """

    def __init__(self):
        self._handlers: dict[EventType, list[EventHandler]] = defaultdict(list)
        self._global_handlers: list[EventHandler] = []
        self._queue: asyncio.Queue[Event] = asyncio.Queue()
        self._running: bool = False
        self._task: Optional[asyncio.Task] = None

    def subscribe(
        self, event_type: EventType, handler: EventHandler
    ) -> Callable[[], None]:
        """
        订阅特定类型的事件

        Args:
            event_type: 事件类型
            handler: 异步事件处理器

        Returns:
            取消订阅的函数
        """
        self._handlers[event_type].append(handler)
        logger.debug(f"Handler subscribed to {event_type.value}")

        def unsubscribe():
            if handler in self._handlers[event_type]:
                self._handlers[event_type].remove(handler)
                logger.debug(f"Handler unsubscribed from {event_type.value}")

        return unsubscribe

    def subscribe_all(self, handler: EventHandler) -> Callable[[], None]:
        """
        订阅所有事件

        Args:
            handler: 异步事件处理器

        Returns:
            取消订阅的函数
        """
        self._global_handlers.append(handler)
        logger.debug("Global handler subscribed")

        def unsubscribe():
            if handler in self._global_handlers:
                self._global_handlers.remove(handler)
                logger.debug("Global handler unsubscribed")

        return unsubscribe

    async def publish(self, event: Event) -> None:
        """
        发布事件

        Args:
            event: 事件对象
        """
        await self._queue.put(event)
        logger.debug(f"Event published: {event.type.value}")

    def publish_sync(self, event: Event) -> None:
        """
        同步发布事件（用于非异步上下文）

        Args:
            event: 事件对象
        """
        try:
            loop = asyncio.get_running_loop()
            loop.call_soon_threadsafe(
                lambda: asyncio.create_task(self._queue.put(event))
            )
        except RuntimeError:
            # 没有运行中的事件循环，直接放入队列
            self._queue.put_nowait(event)
        logger.debug(f"Event published (sync): {event.type.value}")

    async def start(self) -> None:
        """启动事件处理循环"""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._process_events())
        logger.info("EventBus started")

    async def stop(self) -> None:
        """停止事件处理循环"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("EventBus stopped")

    async def _process_events(self) -> None:
        """事件处理循环"""
        while self._running:
            try:
                # 等待事件，超时0.1秒（用于检查 _running 状态）
                try:
                    event = await asyncio.wait_for(self._queue.get(), timeout=0.1)
                except asyncio.TimeoutError:
                    continue

                # 获取处理器
                handlers = (
                    self._handlers.get(event.type, []) + self._global_handlers
                )

                # 并行调用所有处理器
                if handlers:
                    tasks = [
                        asyncio.create_task(self._safe_call(handler, event))
                        for handler in handlers
                    ]
                    await asyncio.gather(*tasks, return_exceptions=True)

                self._queue.task_done()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in event processing loop: {e}")

    async def _safe_call(self, handler: EventHandler, event: Event) -> None:
        """安全调用处理器，捕获异常"""
        try:
            await handler(event)
        except Exception as e:
            logger.error(
                f"Error in event handler for {event.type.value}: {e}",
                exc_info=True,
            )


# 全局事件总线实例
_event_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    """获取全局事件总线实例"""
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus


# 便捷函数：发布行情更新
async def publish_quote_update(
    ticker: str,
    price: float,
    change: float,
    change_pct: float,
    volume: int,
    **extra: Any,
) -> None:
    """发布行情更新事件"""
    event = Event(
        type=EventType.QUOTE_UPDATE,
        data={
            "ticker": ticker,
            "price": price,
            "change": change,
            "change_pct": change_pct,
            "volume": volume,
            **extra,
        },
        source="quote_service",
    )
    await get_event_bus().publish(event)


# 便捷函数：发布新决策
async def publish_decision(
    decision_id: str,
    ticker: str,
    action: str,
    confidence: float,
    reasoning: dict[str, Any],
    **extra: Any,
) -> None:
    """发布新决策事件"""
    event = Event(
        type=EventType.DECISION_NEW,
        data={
            "decision_id": decision_id,
            "ticker": ticker,
            "action": action,
            "confidence": confidence,
            "reasoning": reasoning,
            **extra,
        },
        source="agent",
    )
    await get_event_bus().publish(event)


# 便捷函数：发布交易事件
async def publish_trade(
    trade_id: str,
    ticker: str,
    direction: str,
    quantity: int,
    price: float,
    status: str,
    **extra: Any,
) -> None:
    """发布交易事件"""
    event = Event(
        type=EventType.TRADE_EXECUTED,
        data={
            "trade_id": trade_id,
            "ticker": ticker,
            "direction": direction,
            "quantity": quantity,
            "price": price,
            "status": status,
            **extra,
        },
        source="trading_engine",
    )
    await get_event_bus().publish(event)


# 便捷函数：发布风控告警
async def publish_alert(
    alert_id: str,
    level: str,
    rule: str,
    message: str,
    **extra: Any,
) -> None:
    """发布风控告警事件"""
    event = Event(
        type=EventType.ALERT,
        data={
            "alert_id": alert_id,
            "level": level,
            "rule": rule,
            "message": message,
            **extra,
        },
        source="risk_manager",
    )
    await get_event_bus().publish(event)
