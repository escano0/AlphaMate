"""
Strategy Optimizer API
策略优化器 REST API 端点
"""

import uuid
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..agents.strategy_optimizer.agent import create_optimizer_agent
from ..agents.strategy_optimizer.session_manager import (
    SessionPhase,
    get_session_manager,
)
from ..agents.strategy_optimizer.tools import get_staged_changes

router = APIRouter(prefix="/api/optimizer", tags=["optimizer"])


# ============================================================
# Request/Response Models
# ============================================================


class SessionCreateRequest(BaseModel):
    """创建会话请求"""

    user_id: str = Field(..., description="用户 ID")
    initial_context: Optional[dict[str, Any]] = Field(
        default=None, description="初始上下文"
    )


class SessionResponse(BaseModel):
    """会话响应"""

    session_id: str
    user_id: str
    status: str
    phase: str
    created_at: str
    conversation_turns: int


class SessionStateResponse(BaseModel):
    """会话状态响应"""

    session_id: str
    user_id: str
    phase: str
    staged_changes: dict[str, Any]
    conversation_turns: int
    user_approved: bool
    created_at: str
    updated_at: str


class ChatRequest(BaseModel):
    """对话请求"""

    message: str = Field(..., description="用户消息")


class ChatResponse(BaseModel):
    """对话响应"""

    session_id: str
    messages: list[dict[str, Any]]
    phase: str
    has_staged_changes: bool


class ApprovalRequest(BaseModel):
    """批准请求"""

    approved: bool = Field(..., description="是否批准")


class ToolExecuteRequest(BaseModel):
    """工具执行请求"""

    tool_name: str = Field(..., description="工具名称")
    tool_input: dict[str, Any] = Field(default_factory=dict, description="工具输入")


class ToolExecuteResponse(BaseModel):
    """工具执行响应"""

    success: bool
    result: dict[str, Any]


# ============================================================
# Session Management Endpoints
# ============================================================


@router.post("/sessions", response_model=SessionResponse)
async def create_session(request: SessionCreateRequest):
    """
    创建新的优化器会话

    创建一个新的策略优化会话，用于后续的对话式策略优化。
    """
    session_manager = get_session_manager()

    session = await session_manager.create_session(
        user_id=request.user_id,
        initial_context=request.initial_context,
    )

    return SessionResponse(
        session_id=session.session_id,
        user_id=session.user_id,
        status="active",
        phase=session.phase.value,
        created_at=session.created_at,
        conversation_turns=session.conversation_turns,
    )


@router.get("/sessions/{session_id}", response_model=SessionStateResponse)
async def get_session_state(session_id: str):
    """
    获取会话状态

    返回指定会话的当前状态，包括阶段、暂存变更等信息。
    """
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return SessionStateResponse(
        session_id=session.session_id,
        user_id=session.user_id,
        phase=session.phase.value,
        staged_changes=session.staged_changes,
        conversation_turns=session.conversation_turns,
        user_approved=session.user_approved,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """
    删除会话

    结束并删除指定的会话，清理相关资源。
    """
    session_manager = get_session_manager()
    success = await session_manager.delete_session(session_id)

    if not success:
        raise HTTPException(status_code=404, detail="Session not found")

    return {"status": "deleted", "session_id": session_id}


@router.get("/sessions")
async def list_sessions(user_id: Optional[str] = None):
    """
    列出会话

    返回所有活跃的会话列表，可按用户 ID 过滤。
    """
    session_manager = get_session_manager()
    sessions = await session_manager.list_sessions(user_id)

    return {
        "sessions": [
            {
                "session_id": s.session_id,
                "user_id": s.user_id,
                "phase": s.phase.value,
                "conversation_turns": s.conversation_turns,
                "created_at": s.created_at,
            }
            for s in sessions
        ]
    }


# ============================================================
# Chat Endpoints
# ============================================================


@router.post("/sessions/{session_id}/chat", response_model=ChatResponse)
async def chat(session_id: str, request: ChatRequest):
    """
    发送对话消息

    向指定会话发送用户消息，返回 Agent 的响应。

    注意：对于流式响应，请使用 WebSocket 端点 /ws/optimizer/{session_id}
    """
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # 创建 Agent 并处理消息
    agent = await create_optimizer_agent(
        session_id=session_id,
        user_id=session.user_id,
    )

    try:
        messages = []
        async for msg in agent.chat(request.message):
            messages.append({
                "type": msg.type,
                "content": msg.content,
                "tool_name": msg.tool_name,
                "tool_use_id": msg.tool_use_id,
                "is_error": msg.is_error,
            })

        # 获取更新后的会话状态
        updated_session = await session_manager.get_session(session_id)
        staged = get_staged_changes(session_id)

        return ChatResponse(
            session_id=session_id,
            messages=messages,
            phase=updated_session.phase.value if updated_session else "unknown",
            has_staged_changes=bool(staged),
        )

    finally:
        await agent.close()


# ============================================================
# Staged Changes Endpoints
# ============================================================


@router.get("/sessions/{session_id}/staged-changes")
async def get_session_staged_changes(session_id: str):
    """
    获取暂存变更

    返回会话中所有暂存的（尚未应用的）配置变更。
    """
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    staged = get_staged_changes(session_id)

    return {
        "session_id": session_id,
        "staged_changes": staged,
        "has_changes": bool(staged),
    }


@router.post("/sessions/{session_id}/discard-changes")
async def discard_staged_changes(session_id: str):
    """
    丢弃暂存变更

    丢弃会话中所有暂存的配置变更，不会应用任何修改。
    """
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    from ..agents.strategy_optimizer.tools import clear_staged_changes

    clear_staged_changes(session_id)
    await session_manager.clear_staged_changes(session_id)

    return {
        "status": "discarded",
        "session_id": session_id,
    }


# ============================================================
# Approval Endpoints
# ============================================================


@router.post("/sessions/{session_id}/approve")
async def set_approval(session_id: str, request: ApprovalRequest):
    """
    设置批准状态

    设置用户是否批准应用暂存的变更。
    """
    session_manager = get_session_manager()
    session = await session_manager.set_user_approval(session_id, request.approved)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return {
        "session_id": session_id,
        "user_approved": session.user_approved,
    }


# ============================================================
# Tool Execution Endpoints
# ============================================================


@router.post("/sessions/{session_id}/tools/execute", response_model=ToolExecuteResponse)
async def execute_tool(session_id: str, request: ToolExecuteRequest):
    """
    直接执行工具

    直接调用指定的工具，用于高级用户或调试。
    普通用户应使用 chat 端点进行对话式交互。
    """
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    agent = await create_optimizer_agent(
        session_id=session_id,
        user_id=session.user_id,
    )

    try:
        result = await agent.execute_tool(request.tool_name, request.tool_input)

        return ToolExecuteResponse(
            success=not result.get("is_error", False),
            result=result,
        )

    finally:
        await agent.close()


# ============================================================
# Config Preview Endpoints
# ============================================================


@router.get("/config/{file_type}")
async def get_config(file_type: str, prompt_name: Optional[str] = None):
    """
    获取配置文件内容

    直接读取配置文件内容，无需创建会话。

    - file_type: risk_rules | cn_special_rules | prompt
    - prompt_name: 当 file_type=prompt 时需要指定
    """
    from ..agents.strategy_optimizer.tools import read_config

    result = await read_config({
        "file_type": file_type,
        "prompt_name": prompt_name or "",
    })

    if result.get("is_error"):
        raise HTTPException(status_code=400, detail=result["content"][0]["text"])

    return {
        "file_type": file_type,
        "prompt_name": prompt_name,
        "content": result["content"][0]["text"],
    }


@router.get("/config/backups")
async def list_config_backups(name_filter: Optional[str] = None):
    """
    列出配置备份

    返回所有配置文件的备份列表。
    """
    from ..services.config_file_service import get_config_service

    service = get_config_service()
    backups = service.list_backups(name_filter)

    return {
        "backups": backups,
        "total": len(backups),
    }
