"""
Strategy Optimizer WebSocket Handler
策略优化器 WebSocket 处理器 - 支持实时流式对话
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..agents.strategy_optimizer.agent import create_optimizer_agent, Message
from ..agents.strategy_optimizer.session_manager import get_session_manager
from ..agents.strategy_optimizer.tools import get_staged_changes

logger = logging.getLogger(__name__)

router = APIRouter()


class ConnectionManager:
    """WebSocket 连接管理器"""

    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, session_id: str, websocket: WebSocket):
        """接受 WebSocket 连接"""
        await websocket.accept()
        self.active_connections[session_id] = websocket
        logger.info(f"WebSocket connected: {session_id}")

    def disconnect(self, session_id: str):
        """断开 WebSocket 连接"""
        if session_id in self.active_connections:
            del self.active_connections[session_id]
            logger.info(f"WebSocket disconnected: {session_id}")

    async def send_message(self, session_id: str, message: dict[str, Any]):
        """发送消息到指定会话"""
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_json(message)

    async def broadcast(self, message: dict[str, Any]):
        """广播消息到所有连接"""
        for websocket in self.active_connections.values():
            await websocket.send_json(message)


# 全局连接管理器
manager = ConnectionManager()


def format_message(msg: Message) -> dict[str, Any]:
    """格式化消息为 WebSocket 协议格式"""
    return {
        "type": msg.type,
        "content": msg.content,
        "tool_name": msg.tool_name,
        "tool_use_id": msg.tool_use_id,
        "is_error": msg.is_error,
        "timestamp": datetime.now().isoformat(),
    }


@router.websocket("/ws/optimizer/{session_id}")
async def optimizer_websocket(websocket: WebSocket, session_id: str):
    """
    策略优化器 WebSocket 端点

    协议说明:

    ## 客户端 -> 服务器消息

    ```json
    {
        "type": "user_message" | "interrupt" | "approval" | "ping",
        "message_id": "optional-client-id",
        "content": "用户消息内容",
        "approval_type": "apply" | "reject"
    }
    ```

    ## 服务器 -> 客户端消息

    ```json
    {
        "type": "ack" | "assistant_text" | "tool_use" | "tool_result" |
                "turn_complete" | "config_preview" | "validation_result" |
                "backtest_result" | "error" | "pong",
        "timestamp": "ISO datetime",
        "content": "消息内容",
        "tool_name": "工具名称 (可选)",
        "tool_use_id": "工具使用ID (可选)",
        "is_error": false
    }
    ```
    """
    # 验证会话存在
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return

    # 接受连接
    await manager.connect(session_id, websocket)

    # 创建 Agent
    agent = await create_optimizer_agent(
        session_id=session_id,
        user_id=session.user_id,
    )

    try:
        # 发送连接成功消息
        await websocket.send_json({
            "type": "connected",
            "session_id": session_id,
            "phase": session.phase.value,
            "timestamp": datetime.now().isoformat(),
        })

        while True:
            # 接收客户端消息
            data = await websocket.receive_json()
            message_type = data.get("type", "")
            message_id = data.get("message_id")

            if message_type == "ping":
                # 心跳响应
                await websocket.send_json({
                    "type": "pong",
                    "timestamp": datetime.now().isoformat(),
                })

            elif message_type == "user_message":
                # 处理用户消息
                user_content = data.get("content", "")

                # 发送确认
                await websocket.send_json({
                    "type": "ack",
                    "message_id": message_id,
                    "timestamp": datetime.now().isoformat(),
                })

                # 流式发送响应
                try:
                    async for msg in agent.chat(user_content):
                        await websocket.send_json(format_message(msg))

                    # 发送会话状态更新
                    updated_session = await session_manager.get_session(session_id)
                    staged = get_staged_changes(session_id)

                    await websocket.send_json({
                        "type": "state_update",
                        "phase": updated_session.phase.value if updated_session else "unknown",
                        "has_staged_changes": bool(staged),
                        "conversation_turns": updated_session.conversation_turns if updated_session else 0,
                        "timestamp": datetime.now().isoformat(),
                    })

                except Exception as e:
                    logger.error(f"Chat error: {e}")
                    await websocket.send_json({
                        "type": "error",
                        "content": str(e),
                        "is_error": True,
                        "timestamp": datetime.now().isoformat(),
                    })

            elif message_type == "interrupt":
                # 中断当前操作
                logger.info(f"Interrupt requested for session: {session_id}")
                await websocket.send_json({
                    "type": "interrupted",
                    "timestamp": datetime.now().isoformat(),
                })

            elif message_type == "approval":
                # 处理批准/拒绝
                approval_type = data.get("approval_type", "")

                if approval_type == "apply":
                    await session_manager.set_user_approval(session_id, True)
                    await websocket.send_json({
                        "type": "approval_set",
                        "approved": True,
                        "timestamp": datetime.now().isoformat(),
                    })
                elif approval_type == "reject":
                    await session_manager.set_user_approval(session_id, False)
                    # 清除暂存变更
                    from ..agents.strategy_optimizer.tools import clear_staged_changes
                    clear_staged_changes(session_id)
                    await session_manager.clear_staged_changes(session_id)

                    await websocket.send_json({
                        "type": "approval_set",
                        "approved": False,
                        "changes_discarded": True,
                        "timestamp": datetime.now().isoformat(),
                    })

            elif message_type == "get_state":
                # 获取当前状态
                current_session = await session_manager.get_session(session_id)
                staged = get_staged_changes(session_id)

                await websocket.send_json({
                    "type": "state",
                    "session_id": session_id,
                    "phase": current_session.phase.value if current_session else "unknown",
                    "has_staged_changes": bool(staged),
                    "user_approved": current_session.user_approved if current_session else False,
                    "conversation_turns": current_session.conversation_turns if current_session else 0,
                    "timestamp": datetime.now().isoformat(),
                })

            else:
                # 未知消息类型
                await websocket.send_json({
                    "type": "error",
                    "content": f"Unknown message type: {message_type}",
                    "is_error": True,
                    "timestamp": datetime.now().isoformat(),
                })

    except WebSocketDisconnect:
        logger.info(f"Client disconnected: {session_id}")

    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "content": str(e),
                "is_error": True,
                "timestamp": datetime.now().isoformat(),
            })
        except Exception:
            pass

    finally:
        manager.disconnect(session_id)
        await agent.close()


@router.get("/ws/optimizer/connections")
async def get_active_connections():
    """获取当前活跃的 WebSocket 连接"""
    return {
        "active_connections": list(manager.active_connections.keys()),
        "count": len(manager.active_connections),
    }
