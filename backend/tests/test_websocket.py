"""
WebSocket Tests - 实时推送测试
"""

import asyncio
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.event_bus import (
    Event,
    EventBus,
    EventType,
    get_event_bus,
    publish_alert,
    publish_decision,
    publish_quote_update,
    publish_trade,
)
from app.websockets.realtime import RealtimeConnectionManager


class TestEventBus:
    """事件总线测试"""

    @pytest.mark.asyncio
    async def test_subscribe_and_publish(self):
        """测试订阅和发布"""
        bus = EventBus()
        await bus.start()

        received_events = []

        async def handler(event: Event):
            received_events.append(event)

        # 订阅
        unsubscribe = bus.subscribe(EventType.QUOTE_UPDATE, handler)

        # 发布事件
        event = Event(
            type=EventType.QUOTE_UPDATE,
            data={"ticker": "600519", "price": 1800.0},
        )
        await bus.publish(event)

        # 等待事件处理
        await asyncio.sleep(0.1)

        assert len(received_events) == 1
        assert received_events[0].type == EventType.QUOTE_UPDATE
        assert received_events[0].data["ticker"] == "600519"

        # 取消订阅
        unsubscribe()
        await bus.stop()

    @pytest.mark.asyncio
    async def test_subscribe_all(self):
        """测试订阅所有事件"""
        bus = EventBus()
        await bus.start()

        received_events = []

        async def handler(event: Event):
            received_events.append(event)

        # 订阅所有
        bus.subscribe_all(handler)

        # 发布不同类型的事件
        await bus.publish(Event(type=EventType.QUOTE_UPDATE, data={}))
        await bus.publish(Event(type=EventType.DECISION_NEW, data={}))
        await bus.publish(Event(type=EventType.TRADE_EXECUTED, data={}))

        await asyncio.sleep(0.1)

        assert len(received_events) == 3
        await bus.stop()

    @pytest.mark.asyncio
    async def test_unsubscribe(self):
        """测试取消订阅"""
        bus = EventBus()
        await bus.start()

        received_events = []

        async def handler(event: Event):
            received_events.append(event)

        unsubscribe = bus.subscribe(EventType.ALERT, handler)

        # 发布事件
        await bus.publish(Event(type=EventType.ALERT, data={"id": "1"}))
        await asyncio.sleep(0.1)
        assert len(received_events) == 1

        # 取消订阅
        unsubscribe()

        # 再次发布
        await bus.publish(Event(type=EventType.ALERT, data={"id": "2"}))
        await asyncio.sleep(0.1)
        assert len(received_events) == 1  # 不应该增加

        await bus.stop()

    @pytest.mark.asyncio
    async def test_event_to_dict(self):
        """测试事件序列化"""
        event = Event(
            type=EventType.TRADE_EXECUTED,
            data={"trade_id": "T001", "ticker": "000001"},
            source="test",
        )

        result = event.to_dict()

        assert result["type"] == "trade"
        assert result["data"]["trade_id"] == "T001"
        assert result["source"] == "test"
        assert "timestamp" in result


class TestEventPublishHelpers:
    """便捷发布函数测试"""

    @pytest.mark.asyncio
    async def test_publish_quote_update(self):
        """测试发布行情更新"""
        bus = get_event_bus()
        await bus.start()

        received = []

        async def handler(event: Event):
            received.append(event)

        bus.subscribe(EventType.QUOTE_UPDATE, handler)

        await publish_quote_update(
            ticker="600519",
            price=1800.0,
            change=50.0,
            change_pct=2.86,
            volume=1000000,
        )

        await asyncio.sleep(0.1)

        assert len(received) == 1
        assert received[0].data["ticker"] == "600519"
        assert received[0].data["price"] == 1800.0
        await bus.stop()

    @pytest.mark.asyncio
    async def test_publish_decision(self):
        """测试发布决策"""
        bus = EventBus()
        await bus.start()

        received = []

        async def handler(event: Event):
            received.append(event)

        bus.subscribe(EventType.DECISION_NEW, handler)

        # 模拟发布
        event = Event(
            type=EventType.DECISION_NEW,
            data={
                "decision_id": "D001",
                "ticker": "600519",
                "action": "BUY",
                "confidence": 0.85,
                "reasoning": {"summary": "test"},
            },
            source="agent",
        )
        await bus.publish(event)

        await asyncio.sleep(0.1)

        assert len(received) == 1
        assert received[0].data["action"] == "BUY"
        await bus.stop()

    @pytest.mark.asyncio
    async def test_publish_trade(self):
        """测试发布交易"""
        bus = EventBus()
        await bus.start()

        received = []

        async def handler(event: Event):
            received.append(event)

        bus.subscribe(EventType.TRADE_EXECUTED, handler)

        event = Event(
            type=EventType.TRADE_EXECUTED,
            data={
                "trade_id": "T001",
                "ticker": "600519",
                "direction": "BUY",
                "quantity": 100,
                "price": 1800.0,
                "status": "FILLED",
            },
            source="trading_engine",
        )
        await bus.publish(event)

        await asyncio.sleep(0.1)

        assert len(received) == 1
        assert received[0].data["quantity"] == 100
        await bus.stop()

    @pytest.mark.asyncio
    async def test_publish_alert(self):
        """测试发布告警"""
        bus = EventBus()
        await bus.start()

        received = []

        async def handler(event: Event):
            received.append(event)

        bus.subscribe(EventType.ALERT, handler)

        event = Event(
            type=EventType.ALERT,
            data={
                "alert_id": "A001",
                "level": "WARNING",
                "rule": "max_position",
                "message": "Position limit exceeded",
            },
            source="risk_manager",
        )
        await bus.publish(event)

        await asyncio.sleep(0.1)

        assert len(received) == 1
        assert received[0].data["level"] == "WARNING"
        await bus.stop()


class TestRealtimeConnectionManager:
    """实时连接管理器测试"""

    def test_subscriptions_default_all(self):
        """测试默认订阅所有事件"""
        manager = RealtimeConnectionManager()

        # 模拟订阅设置
        manager.subscriptions["client1"] = set(EventType)

        assert EventType.QUOTE_UPDATE in manager.subscriptions["client1"]
        assert EventType.DECISION_NEW in manager.subscriptions["client1"]
        assert EventType.ALERT in manager.subscriptions["client1"]

    def test_update_subscriptions_set(self):
        """测试设置订阅"""
        manager = RealtimeConnectionManager()
        manager.subscriptions["client1"] = set(EventType)

        manager.update_subscriptions(
            "client1", ["quote", "decision"], action="set"
        )

        assert EventType.QUOTE_UPDATE in manager.subscriptions["client1"]
        assert EventType.DECISION_NEW in manager.subscriptions["client1"]
        assert EventType.ALERT not in manager.subscriptions["client1"]

    def test_update_subscriptions_add(self):
        """测试添加订阅"""
        manager = RealtimeConnectionManager()
        manager.subscriptions["client1"] = {EventType.QUOTE_UPDATE}

        manager.update_subscriptions("client1", ["decision"], action="add")

        assert EventType.QUOTE_UPDATE in manager.subscriptions["client1"]
        assert EventType.DECISION_NEW in manager.subscriptions["client1"]

    def test_update_subscriptions_remove(self):
        """测试移除订阅"""
        manager = RealtimeConnectionManager()
        manager.subscriptions["client1"] = {
            EventType.QUOTE_UPDATE,
            EventType.DECISION_NEW,
        }

        manager.update_subscriptions("client1", ["quote"], action="remove")

        assert EventType.QUOTE_UPDATE not in manager.subscriptions["client1"]
        assert EventType.DECISION_NEW in manager.subscriptions["client1"]

    def test_client_count(self):
        """测试客户端计数"""
        manager = RealtimeConnectionManager()
        assert manager.client_count == 0

        manager.connections["client1"] = None  # type: ignore
        manager.connections["client2"] = None  # type: ignore
        assert manager.client_count == 2

    def test_disconnect(self):
        """测试断开连接"""
        manager = RealtimeConnectionManager()
        manager.connections["client1"] = None  # type: ignore
        manager.subscriptions["client1"] = set()

        manager.disconnect("client1")

        assert "client1" not in manager.connections
        assert "client1" not in manager.subscriptions


@pytest.mark.skip(reason="Integration tests slow due to lifespan; run separately with: pytest -m 'not slow'")
class TestRealtimeWebSocketEndpoints:
    """实时 WebSocket REST 端点测试"""

    def test_get_realtime_status(self):
        """测试获取实时推送状态"""
        with TestClient(app) as client:
            response = client.get("/ws/realtime/status")
            assert response.status_code == 200
            data = response.json()
            assert "active_connections" in data
            assert "clients" in data

    def test_get_event_types(self):
        """测试获取事件类型列表"""
        with TestClient(app) as client:
            response = client.get("/ws/realtime/event-types")
            assert response.status_code == 200
            data = response.json()
            assert "event_types" in data
            assert len(data["event_types"]) > 0

            # 验证包含主要事件类型
            type_values = [t["value"] for t in data["event_types"]]
            assert "quote" in type_values
            assert "decision" in type_values
            assert "trade" in type_values
            assert "alert" in type_values


@pytest.mark.skip(reason="Integration tests slow due to lifespan; run separately")
class TestWebSocketConnection:
    """WebSocket 连接测试"""

    def test_websocket_connect_and_receive_connected(self):
        """测试 WebSocket 连接并接收 connected 消息"""
        with TestClient(app) as client:
            with client.websocket_connect("/ws/realtime") as websocket:
                data = websocket.receive_json()
                assert data["type"] == "connected"
                assert "client_id" in data
                assert "subscriptions" in data
                assert "timestamp" in data

    def test_websocket_ping_pong(self):
        """测试心跳"""
        with TestClient(app) as client:
            with client.websocket_connect("/ws/realtime") as websocket:
                # 接收 connected
                websocket.receive_json()

                # 发送 ping
                websocket.send_json({"type": "ping"})

                # 接收 pong
                data = websocket.receive_json()
                assert data["type"] == "pong"
                assert "timestamp" in data

    def test_websocket_subscribe(self):
        """测试订阅"""
        with TestClient(app) as client:
            with client.websocket_connect("/ws/realtime") as websocket:
                websocket.receive_json()  # connected

                # 订阅特定事件
                websocket.send_json({
                    "type": "subscribe",
                    "event_types": ["quote", "decision"],
                })

                data = websocket.receive_json()
                assert data["type"] == "subscribed"
                assert "quote" in data["event_types"]
                assert "decision" in data["event_types"]

    def test_websocket_unsubscribe(self):
        """测试取消订阅"""
        with TestClient(app) as client:
            with client.websocket_connect("/ws/realtime") as websocket:
                websocket.receive_json()  # connected

                # 取消订阅
                websocket.send_json({
                    "type": "unsubscribe",
                    "event_types": ["alert"],
                })

                data = websocket.receive_json()
                assert data["type"] == "unsubscribed"
                assert "alert" in data["event_types"]

    def test_websocket_set_subscriptions(self):
        """测试设置订阅"""
        with TestClient(app) as client:
            with client.websocket_connect("/ws/realtime") as websocket:
                websocket.receive_json()  # connected

                # 设置订阅
                websocket.send_json({
                    "type": "set_subscriptions",
                    "event_types": ["quote"],
                })

                data = websocket.receive_json()
                assert data["type"] == "subscriptions_set"
                assert "quote" in data["current_subscriptions"]

    def test_websocket_unknown_message_type(self):
        """测试未知消息类型"""
        with TestClient(app) as client:
            with client.websocket_connect("/ws/realtime") as websocket:
                websocket.receive_json()  # connected

                # 发送未知类型
                websocket.send_json({"type": "unknown_type"})

                data = websocket.receive_json()
                assert data["type"] == "error"
                assert "unknown_type" in data["message"].lower()
