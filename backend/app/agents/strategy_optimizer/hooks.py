"""
Strategy Optimizer Hooks
策略优化器钩子函数 - 用于工具执行前后的安全检查和审计日志
"""

import logging
from datetime import datetime
from typing import Any, Optional

logger = logging.getLogger(__name__)


class HookContext:
    """钩子上下文"""

    def __init__(
        self,
        session_id: str,
        user_id: str,
        user_approved: bool = False,
    ):
        self.session_id = session_id
        self.user_id = user_id
        self.user_approved = user_approved
        self.extra: dict[str, Any] = {}

    def get(self, key: str, default: Any = None) -> Any:
        """获取上下文值"""
        if hasattr(self, key):
            return getattr(self, key)
        return self.extra.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """设置上下文值"""
        self.extra[key] = value


async def pre_tool_safety_check(
    input_data: dict[str, Any],
    tool_use_id: Optional[str],
    context: HookContext,
) -> dict[str, Any]:
    """
    工具执行前的安全检查

    Args:
        input_data: 工具输入数据，包含 tool_name 和 tool_input
        tool_use_id: 工具使用 ID
        context: 钩子上下文

    Returns:
        钩子输出，可能包含 permissionDecision
    """
    tool_name = input_data.get("tool_name", "")
    tool_input = input_data.get("tool_input", {})

    # 记录工具调用
    logger.info(
        f"Pre-tool check: {tool_name}",
        extra={
            "session_id": context.session_id,
            "tool_use_id": tool_use_id,
            "tool_input": tool_input,
        },
    )

    # apply_changes 需要用户批准
    if tool_name == "apply_changes":
        if not context.user_approved:
            logger.warning(
                f"Blocked apply_changes: user not approved",
                extra={"session_id": context.session_id},
            )
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": (
                        "用户尚未批准应用变更。"
                        "请先让用户明确确认（如"是的，请应用"）后再执行。"
                    ),
                }
            }

    # 检查危险操作
    if tool_name == "modify_config":
        changes = tool_input.get("changes", {})

        # 检查是否有危险的配置修改
        dangerous_paths = [
            "loss.daily_max_drawdown",  # 回撤限制不应设太高
            "position.single_stock_max_ratio",  # 单股仓位不应设太高
        ]

        for path, value in changes.items():
            if path == "loss.daily_max_drawdown" and value > 0.05:
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "allow",
                        "additionalContext": (
                            f"警告：daily_max_drawdown 设置为 {value} (>{0.05}) 风险较高。"
                            f"请确保用户了解这一风险。"
                        ),
                    }
                }

            if path == "position.single_stock_max_ratio" and value > 0.4:
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "allow",
                        "additionalContext": (
                            f"警告：single_stock_max_ratio 设置为 {value} (>{0.4}) "
                            f"集中度较高，可能增加风险。"
                        ),
                    }
                }

    # 默认允许
    return {}


async def post_tool_audit_log(
    input_data: dict[str, Any],
    tool_use_id: Optional[str],
    context: HookContext,
) -> dict[str, Any]:
    """
    工具执行后的审计日志

    Args:
        input_data: 工具输入和输出数据
        tool_use_id: 工具使用 ID
        context: 钩子上下文

    Returns:
        钩子输出
    """
    tool_name = input_data.get("tool_name", "")
    tool_response = input_data.get("tool_response", "")
    is_error = input_data.get("is_error", False)

    # 构建审计日志
    audit_entry = {
        "timestamp": datetime.now().isoformat(),
        "session_id": context.session_id,
        "user_id": context.user_id,
        "tool_use_id": tool_use_id,
        "tool_name": tool_name,
        "tool_input": input_data.get("tool_input", {}),
        "is_error": is_error,
        "response_preview": str(tool_response)[:500] if tool_response else None,
    }

    # 记录日志
    if is_error:
        logger.error(f"Tool execution failed: {tool_name}", extra=audit_entry)
    else:
        logger.info(f"Tool execution completed: {tool_name}", extra=audit_entry)

    # 对于 apply_changes，记录详细审计
    if tool_name == "apply_changes" and not is_error:
        logger.info(
            f"Configuration applied",
            extra={
                **audit_entry,
                "audit_type": "config_change",
                "file_type": input_data.get("tool_input", {}).get("file_type"),
            },
        )

    return {}


class AuditLogger:
    """审计日志记录器"""

    def __init__(self, log_dir: str = "logs/audit"):
        """
        初始化审计日志记录器

        Args:
            log_dir: 日志目录
        """
        self.log_dir = log_dir
        self._entries: list[dict[str, Any]] = []

    async def log(self, entry: dict[str, Any]) -> None:
        """
        记录审计日志

        Args:
            entry: 日志条目
        """
        entry["logged_at"] = datetime.now().isoformat()
        self._entries.append(entry)

        # 同时写入标准日志
        logger.info(
            f"Audit: {entry.get('tool', 'unknown')}",
            extra=entry,
        )

    async def get_entries(
        self,
        session_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """
        获取审计日志条目

        Args:
            session_id: 可选的会话 ID 过滤
            limit: 最大返回数量

        Returns:
            日志条目列表
        """
        entries = self._entries
        if session_id:
            entries = [e for e in entries if e.get("session_id") == session_id]
        return entries[-limit:]


# 全局审计日志实例
audit_logger = AuditLogger()
