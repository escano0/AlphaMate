"""
Session Manager
会话管理器 - 管理策略优化器的对话会话状态
"""

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

# 可选的 Redis 支持
try:
    import redis.asyncio as redis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


class SessionPhase(str, Enum):
    """会话阶段"""

    UNDERSTAND = "understand"  # 理解需求
    PROPOSE = "propose"  # 提出方案
    CONFIRM = "confirm"  # 验证确认
    APPLY = "apply"  # 应用变更
    COMPLETE = "complete"  # 完成


@dataclass
class SessionState:
    """会话状态"""

    session_id: str
    user_id: str
    phase: SessionPhase = SessionPhase.UNDERSTAND
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    conversation_turns: int = 0
    staged_changes: dict[str, Any] = field(default_factory=dict)
    context: dict[str, Any] = field(default_factory=dict)
    user_approved: bool = False

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data["phase"] = self.phase.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SessionState":
        """从字典创建"""
        data["phase"] = SessionPhase(data["phase"])
        return cls(**data)


class SessionManager:
    """会话管理器"""

    def __init__(
        self,
        redis_url: Optional[str] = None,
        session_ttl: int = 3600,  # 1 小时
    ):
        """
        初始化会话管理器

        Args:
            redis_url: Redis 连接 URL (可选)
            session_ttl: 会话过期时间 (秒)
        """
        self.session_ttl = session_ttl
        self.redis_url = redis_url
        self._redis: Optional[Any] = None

        # 内存存储 (当 Redis 不可用时使用)
        self._memory_store: dict[str, SessionState] = {}

    async def _get_redis(self):
        """获取 Redis 连接"""
        if not REDIS_AVAILABLE or not self.redis_url:
            return None

        if self._redis is None:
            self._redis = await redis.from_url(self.redis_url)
        return self._redis

    async def create_session(
        self,
        user_id: str,
        initial_context: Optional[dict[str, Any]] = None,
    ) -> SessionState:
        """
        创建新会话

        Args:
            user_id: 用户 ID
            initial_context: 初始上下文

        Returns:
            新会话状态
        """
        session_id = str(uuid.uuid4())
        session = SessionState(
            session_id=session_id,
            user_id=user_id,
            context=initial_context or {},
        )

        await self._save_session(session)
        return session

    async def get_session(self, session_id: str) -> Optional[SessionState]:
        """
        获取会话

        Args:
            session_id: 会话 ID

        Returns:
            会话状态，如果不存在则返回 None
        """
        redis_client = await self._get_redis()

        if redis_client:
            data = await redis_client.get(f"optimizer:session:{session_id}")
            if data:
                return SessionState.from_dict(json.loads(data))
            return None
        else:
            return self._memory_store.get(session_id)

    async def update_session(
        self,
        session_id: str,
        phase: Optional[SessionPhase] = None,
        staged_changes: Optional[dict[str, Any]] = None,
        context: Optional[dict[str, Any]] = None,
        user_approved: Optional[bool] = None,
        increment_turns: bool = False,
    ) -> Optional[SessionState]:
        """
        更新会话

        Args:
            session_id: 会话 ID
            phase: 新阶段
            staged_changes: 暂存的变更
            context: 上下文更新
            user_approved: 用户是否批准
            increment_turns: 是否增加对话轮数

        Returns:
            更新后的会话状态
        """
        session = await self.get_session(session_id)
        if not session:
            return None

        if phase is not None:
            session.phase = phase

        if staged_changes is not None:
            session.staged_changes.update(staged_changes)

        if context is not None:
            session.context.update(context)

        if user_approved is not None:
            session.user_approved = user_approved

        if increment_turns:
            session.conversation_turns += 1

        session.updated_at = datetime.now().isoformat()

        await self._save_session(session)
        return session

    async def delete_session(self, session_id: str) -> bool:
        """
        删除会话

        Args:
            session_id: 会话 ID

        Returns:
            是否成功删除
        """
        redis_client = await self._get_redis()

        if redis_client:
            result = await redis_client.delete(f"optimizer:session:{session_id}")
            return result > 0
        else:
            if session_id in self._memory_store:
                del self._memory_store[session_id]
                return True
            return False

    async def list_sessions(self, user_id: Optional[str] = None) -> list[SessionState]:
        """
        列出会话

        Args:
            user_id: 可选的用户 ID 过滤

        Returns:
            会话列表
        """
        redis_client = await self._get_redis()

        if redis_client:
            keys = await redis_client.keys("optimizer:session:*")
            sessions = []
            for key in keys:
                data = await redis_client.get(key)
                if data:
                    session = SessionState.from_dict(json.loads(data))
                    if user_id is None or session.user_id == user_id:
                        sessions.append(session)
            return sessions
        else:
            if user_id is None:
                return list(self._memory_store.values())
            return [s for s in self._memory_store.values() if s.user_id == user_id]

    async def clear_staged_changes(self, session_id: str) -> Optional[SessionState]:
        """
        清除会话的暂存变更

        Args:
            session_id: 会话 ID

        Returns:
            更新后的会话状态
        """
        session = await self.get_session(session_id)
        if not session:
            return None

        session.staged_changes = {}
        session.user_approved = False
        session.updated_at = datetime.now().isoformat()

        await self._save_session(session)
        return session

    async def set_user_approval(
        self,
        session_id: str,
        approved: bool,
    ) -> Optional[SessionState]:
        """
        设置用户批准状态

        Args:
            session_id: 会话 ID
            approved: 是否批准

        Returns:
            更新后的会话状态
        """
        return await self.update_session(session_id, user_approved=approved)

    async def _save_session(self, session: SessionState) -> None:
        """保存会话到存储"""
        redis_client = await self._get_redis()

        if redis_client:
            await redis_client.setex(
                f"optimizer:session:{session.session_id}",
                self.session_ttl,
                json.dumps(session.to_dict()),
            )
        else:
            self._memory_store[session.session_id] = session

    async def close(self) -> None:
        """关闭连接"""
        if self._redis:
            await self._redis.close()
            self._redis = None


# 单例实例
_session_manager: Optional[SessionManager] = None


def get_session_manager(
    redis_url: Optional[str] = None,
    session_ttl: int = 3600,
) -> SessionManager:
    """获取会话管理器单例"""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager(redis_url, session_ttl)
    return _session_manager
