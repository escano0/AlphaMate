"""
Realtime WebSocket - 实时推送
Dashboard 实时数据推送端点
"""

import asyncio
import logging
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..services.event_bus import Event, EventType, get_event_bus

logger = logging.getLogger(__name__)

router = APIRouter()


class RealtimeConnectionManager:
    """
    实时推送连接管理器

    管理多个客户端连接，支持订阅特定事件类型
    """

    def __init__(self):
        # 所有活跃连接: client_id -> WebSocket
        self.connections: dict[str, WebSocket] = {}
        # 每个连接订阅的事件类型: client_id -> set of EventType
        self.subscriptions: dict[str, set[EventType]] = {}
        # 取消订阅事件总线的函数
        self._unsubscribe: Optional[callable] = None

    async def connect(
        self,
        client_id: str,
        websocket: WebSocket,
        event_types: Optional[list[str]] = None,
    ) -> None:
        """
        接受新连接

        Args:
            client_id: 客户端ID
            websocket: WebSocket连接
            event_types: 订阅的事件类型列表，为None时订阅所有
        """
        await websocket.accept()
        self.connections[client_id] = websocket

        # 设置订阅
        if event_types:
            self.subscriptions[client_id] = {
                EventType(t) for t in event_types if t in EventType._value2member_map_
            }
        else:
            # 默认订阅所有事件
            self.subscriptions[client_id] = set(EventType)

        logger.info(
            f"Realtime client connected: {client_id}, "
            f"subscriptions: {[t.value for t in self.subscriptions[client_id]]}"
        )

    def disconnect(self, client_id: str) -> None:
        """断开连接"""
        if client_id in self.connections:
            del self.connections[client_id]
        if client_id in self.subscriptions:
            del self.subscriptions[client_id]
        logger.info(f"Realtime client disconnected: {client_id}")

    async def send_to_client(self, client_id: str, message: dict[str, Any]) -> bool:
        """
        发送消息到指定客户端

        Returns:
            是否发送成功
        """
        if client_id not in self.connections:
            return False

        try:
            await self.connections[client_id].send_json(message)
            return True
        except Exception as e:
            logger.error(f"Failed to send to client {client_id}: {e}")
            return False

    async def broadcast(self, event: Event) -> int:
        """
        广播事件到所有订阅该类型的客户端

        Returns:
            成功发送的客户端数量
        """
        message = event.to_dict()
        sent_count = 0
        disconnected = []

        for client_id, subscriptions in self.subscriptions.items():
            # 检查该客户端是否订阅了此事件类型
            if event.type not in subscriptions:
                continue

            try:
                await self.connections[client_id].send_json(message)
                sent_count += 1
            except Exception as e:
                logger.warning(f"Failed to send to {client_id}, marking for disconnect: {e}")
                disconnected.append(client_id)

        # 清理断开的连接
        for client_id in disconnected:
            self.disconnect(client_id)

        return sent_count

    def update_subscriptions(
        self, client_id: str, event_types: list[str], action: str = "set"
    ) -> None:
        """
        更新客户端订阅

        Args:
            client_id: 客户端ID
            event_types: 事件类型列表
            action: "set" 覆盖, "add" 添加, "remove" 移除
        """
        if client_id not in self.subscriptions:
            return

        types = {
            EventType(t) for t in event_types if t in EventType._value2member_map_
        }

        if action == "set":
            self.subscriptions[client_id] = types
        elif action == "add":
            self.subscriptions[client_id].update(types)
        elif action == "remove":
            self.subscriptions[client_id] -= types

    @property
    def client_count(self) -> int:
        """当前连接数"""
        return len(self.connections)


# 全局连接管理器
realtime_manager = RealtimeConnectionManager()


async def _event_handler(event: Event) -> None:
    """事件总线处理器，将事件广播到所有WebSocket客户端"""
    count = await realtime_manager.broadcast(event)
    if count > 0:
        logger.debug(f"Broadcast {event.type.value} to {count} clients")


def setup_event_bus_integration() -> None:
    """设置事件总线集成"""
    event_bus = get_event_bus()
    realtime_manager._unsubscribe = event_bus.subscribe_all(_event_handler)
    logger.info("Realtime WebSocket integrated with EventBus")


def teardown_event_bus_integration() -> None:
    """清理事件总线集成"""
    if realtime_manager._unsubscribe:
        realtime_manager._unsubscribe()
        realtime_manager._unsubscribe = None


@router.websocket("/ws/realtime")
async def realtime_websocket(websocket: WebSocket):
    """
    实时推送 WebSocket 端点

    ## 连接

    连接到 ws://host/ws/realtime

    ## 客户端 -> 服务器消息

    ```json
    {
        "type": "subscribe" | "unsubscribe" | "ping",
        "event_types": ["quote", "decision", "trade", "alert"]
    }
    ```

    ## 服务器 -> 客户端消息

    ```json
    {
        "type": "quote" | "decision" | "trade" | "alert" | ...,
        "data": { ... },
        "timestamp": "ISO datetime",
        "source": "system"
    }
    ```

    ## 事件类型

    - `quote`: 行情更新
    - `decision`: 新决策
    - `decision_approved`: 决策已批准
    - `decision_rejected`: 决策已拒绝
    - `trade`: 成交通知
    - `trade_pending`: 订单待成交
    - `trade_failed`: 订单失败
    - `alert`: 风控告警
    - `alert_resolved`: 告警解除
    - `system_status`: 系统状态
    - `heartbeat`: 心跳
    """
    # 生成客户端ID
    client_id = f"client_{id(websocket)}_{datetime.now().timestamp()}"

    # 接受连接（默认订阅所有事件）
    await realtime_manager.connect(client_id, websocket)

    # 发送连接确认
    await websocket.send_json({
        "type": "connected",
        "client_id": client_id,
        "subscriptions": [t.value for t in realtime_manager.subscriptions.get(client_id, set())],
        "timestamp": datetime.now().isoformat(),
    })

    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_json()
            msg_type = data.get("type", "")

            if msg_type == "ping":
                # 心跳响应
                await websocket.send_json({
                    "type": "pong",
                    "timestamp": datetime.now().isoformat(),
                })

            elif msg_type == "subscribe":
                # 添加订阅
                event_types = data.get("event_types", [])
                realtime_manager.update_subscriptions(
                    client_id, event_types, action="add"
                )
                await websocket.send_json({
                    "type": "subscribed",
                    "event_types": event_types,
                    "current_subscriptions": [
                        t.value for t in realtime_manager.subscriptions.get(client_id, set())
                    ],
                    "timestamp": datetime.now().isoformat(),
                })

            elif msg_type == "unsubscribe":
                # 移除订阅
                event_types = data.get("event_types", [])
                realtime_manager.update_subscriptions(
                    client_id, event_types, action="remove"
                )
                await websocket.send_json({
                    "type": "unsubscribed",
                    "event_types": event_types,
                    "current_subscriptions": [
                        t.value for t in realtime_manager.subscriptions.get(client_id, set())
                    ],
                    "timestamp": datetime.now().isoformat(),
                })

            elif msg_type == "set_subscriptions":
                # 设置订阅（覆盖）
                event_types = data.get("event_types", [])
                realtime_manager.update_subscriptions(
                    client_id, event_types, action="set"
                )
                await websocket.send_json({
                    "type": "subscriptions_set",
                    "current_subscriptions": [
                        t.value for t in realtime_manager.subscriptions.get(client_id, set())
                    ],
                    "timestamp": datetime.now().isoformat(),
                })

            else:
                # 未知消息类型
                await websocket.send_json({
                    "type": "error",
                    "message": f"Unknown message type: {msg_type}",
                    "timestamp": datetime.now().isoformat(),
                })

    except WebSocketDisconnect:
        logger.info(f"Realtime client disconnected: {client_id}")

    except Exception as e:
        logger.error(f"Realtime WebSocket error: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e),
                "timestamp": datetime.now().isoformat(),
            })
        except Exception:
            pass

    finally:
        realtime_manager.disconnect(client_id)


@router.get("/ws/realtime/status")
async def get_realtime_status():
    """获取实时推送状态"""
    return {
        "active_connections": realtime_manager.client_count,
        "clients": [
            {
                "client_id": client_id,
                "subscriptions": [t.value for t in subs],
            }
            for client_id, subs in realtime_manager.subscriptions.items()
        ],
    }


@router.get("/ws/realtime/event-types")
async def get_event_types():
    """获取所有可订阅的事件类型"""
    return {
        "event_types": [
            {"value": t.value, "name": t.name}
            for t in EventType
        ]
    }
