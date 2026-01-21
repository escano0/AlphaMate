"""
Strategy Optimizer Agent
策略优化 Agent - 基于 Claude Agent SDK 的对话式策略优化器
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, AsyncIterator, Optional

from .hooks import HookContext, audit_logger, post_tool_audit_log, pre_tool_safety_check
from .prompts.system_prompt import STRATEGY_OPTIMIZER_SYSTEM_PROMPT
from .session_manager import SessionManager, SessionPhase, get_session_manager
from .tools import (
    TOOL_DEFINITIONS,
    apply_changes,
    clear_staged_changes,
    get_optimization_context,
    modify_config,
    read_config,
    run_backtest,
    validate_changes,
)

logger = logging.getLogger(__name__)

# 尝试导入 Claude Agent SDK
try:
    from claude_agent_sdk import (
        AssistantMessage,
        ClaudeAgentOptions,
        ClaudeSDKClient,
        ResultMessage,
        SystemMessage,
        TextBlock,
        ToolResultBlock,
        ToolUseBlock,
        create_sdk_mcp_server,
        tool,
    )

    CLAUDE_SDK_AVAILABLE = True
except ImportError:
    CLAUDE_SDK_AVAILABLE = False
    logger.warning("Claude Agent SDK not available, using fallback implementation")


@dataclass
class Message:
    """消息数据类"""

    type: str  # "text" | "tool_use" | "tool_result" | "error" | "complete"
    content: Any
    tool_name: Optional[str] = None
    tool_use_id: Optional[str] = None
    is_error: bool = False


class StrategyOptimizerAgent:
    """策略优化 Agent"""

    def __init__(
        self,
        session_id: str,
        user_id: str = "default",
        redis_url: Optional[str] = None,
    ):
        """
        初始化策略优化 Agent

        Args:
            session_id: 会话 ID
            user_id: 用户 ID
            redis_url: Redis 连接 URL (可选)
        """
        self.session_id = session_id
        self.user_id = user_id
        self.session_manager = get_session_manager(redis_url)

        # 工具映射
        self.tools = {
            "read_config": read_config,
            "modify_config": modify_config,
            "validate_changes": validate_changes,
            "apply_changes": apply_changes,
            "run_backtest": run_backtest,
            "get_optimization_context": get_optimization_context,
        }

        # 钩子上下文
        self.hook_context = HookContext(
            session_id=session_id,
            user_id=user_id,
        )

        # Claude SDK 客户端 (如果可用)
        self._client: Optional[Any] = None

    async def initialize(self) -> None:
        """初始化 Agent 和会话"""
        # 检查或创建会话
        session = await self.session_manager.get_session(self.session_id)
        if not session:
            session = await self.session_manager.create_session(
                user_id=self.user_id,
                initial_context={"agent_version": "1.0.0"},
            )
            logger.info(f"Created new session: {self.session_id}")

        # 初始化 Claude SDK 客户端 (如果可用)
        if CLAUDE_SDK_AVAILABLE:
            await self._init_claude_client()

    async def _init_claude_client(self) -> None:
        """初始化 Claude SDK 客户端"""
        if not CLAUDE_SDK_AVAILABLE:
            return

        # 创建 MCP 服务器与工具
        # 注意: 实际使用时需要使用 @tool 装饰器
        # 这里使用简化版本

        options = ClaudeAgentOptions(
            system_prompt=STRATEGY_OPTIMIZER_SYSTEM_PROMPT,
            allowed_tools=[
                "mcp__optimizer__read_config",
                "mcp__optimizer__modify_config",
                "mcp__optimizer__validate_changes",
                "mcp__optimizer__run_backtest",
                "mcp__optimizer__apply_changes",
                "mcp__optimizer__get_optimization_context",
            ],
        )

        self._client = ClaudeSDKClient(options=options)

    async def chat(self, user_message: str) -> AsyncIterator[Message]:
        """
        处理用户消息并生成响应

        Args:
            user_message: 用户输入

        Yields:
            响应消息流
        """
        # 更新会话轮数
        await self.session_manager.update_session(
            self.session_id,
            increment_turns=True,
        )

        # 检查用户是否批准
        if self._check_approval(user_message):
            self.hook_context.user_approved = True
            await self.session_manager.set_user_approval(self.session_id, True)

        # 使用 Claude SDK 或回退实现
        if CLAUDE_SDK_AVAILABLE and self._client:
            async for msg in self._chat_with_claude(user_message):
                yield msg
        else:
            async for msg in self._chat_fallback(user_message):
                yield msg

    async def _chat_with_claude(self, user_message: str) -> AsyncIterator[Message]:
        """使用 Claude SDK 进行对话"""
        if not self._client:
            yield Message(type="error", content="Claude SDK client not initialized")
            return

        try:
            await self._client.query(user_message, session_id=self.session_id)

            async for message in self._client.receive_response():
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            yield Message(type="text", content=block.text)
                        elif isinstance(block, ToolUseBlock):
                            yield Message(
                                type="tool_use",
                                content=block.input,
                                tool_name=block.name,
                                tool_use_id=block.id,
                            )
                        elif isinstance(block, ToolResultBlock):
                            yield Message(
                                type="tool_result",
                                content=block.content,
                                tool_use_id=block.tool_use_id,
                                is_error=block.is_error,
                            )
                elif isinstance(message, ResultMessage):
                    yield Message(
                        type="complete",
                        content={
                            "session_id": message.session_id,
                            "num_turns": message.num_turns,
                            "is_error": message.is_error,
                        },
                    )

        except Exception as e:
            logger.error(f"Claude SDK error: {e}")
            yield Message(type="error", content=str(e), is_error=True)

    async def _chat_fallback(self, user_message: str) -> AsyncIterator[Message]:
        """
        回退实现 - 当 Claude SDK 不可用时的简化对话处理

        这是一个演示实现，实际生产中应使用 Claude SDK
        """
        # 分析用户意图
        intent = self._analyze_intent(user_message)

        if intent == "read":
            # 读取配置
            yield Message(type="text", content="好的，让我读取当前配置...")

            result = await read_config({"file_type": "risk_rules", "session_id": self.session_id})
            content = result["content"][0]["text"]
            yield Message(type="text", content=content)

        elif intent == "modify":
            # 修改配置示例
            yield Message(type="text", content="我来帮您修改配置。让我先暂存这些变更...")

            # 示例修改
            result = await modify_config({
                "file_type": "risk_rules",
                "changes": {"loss.daily_max_drawdown": 0.015},
                "session_id": self.session_id,
            })
            content = result["content"][0]["text"]
            yield Message(type="text", content=content)

        elif intent == "apply":
            # 应用变更
            if not self.hook_context.user_approved:
                yield Message(
                    type="text",
                    content='在应用变更前，我需要您的明确确认。请说"是的，请应用"来确认。',
                )
            else:
                yield Message(type="text", content="好的，正在应用变更...")
                result = await apply_changes({
                    "file_type": "risk_rules",
                    "create_backup": True,
                    "session_id": self.session_id,
                })
                content = result["content"][0]["text"]
                yield Message(type="text", content=content)
                # 重置批准状态
                self.hook_context.user_approved = False
                await self.session_manager.set_user_approval(self.session_id, False)

        elif intent == "backtest":
            # 回测
            yield Message(type="text", content="让我运行回测验证...")
            result = await run_backtest({
                "ticker": "600519",
                "period_days": 30,
                "use_staged_config": True,
                "session_id": self.session_id,
            })
            content = result["content"][0]["text"]
            yield Message(type="text", content=content)

        elif intent == "context":
            # 获取上下文
            yield Message(type="text", content="让我查看当前交易上下文...")
            result = await get_optimization_context({"session_id": self.session_id})
            content = result["content"][0]["text"]
            yield Message(type="text", content=content)

        else:
            # 默认响应
            yield Message(
                type="text",
                content=f"""您好！我是 AlphaMate 策略优化 Agent。

我可以帮助您：
1. **查看配置** - 读取当前的风控规则和 Agent Prompt
2. **修改配置** - 调整仓位限制、止损设置、事件触发阈值等
3. **验证变更** - 检查配置是否有效
4. **运行回测** - 验证配置修改的效果
5. **应用变更** - 在您确认后应用配置修改

请告诉我您想要优化什么？例如：
- "我想降低风险"
- "帮我看看当前的风控配置"
- "我想调整单股最大仓位"

您想从哪里开始？""",
            )

        yield Message(type="complete", content={"session_id": self.session_id})

    def _analyze_intent(self, message: str) -> str:
        """简单的意图分析"""
        message_lower = message.lower()

        if any(word in message_lower for word in ["读取", "查看", "看看", "显示", "当前"]):
            return "read"
        elif any(word in message_lower for word in ["修改", "调整", "设置", "改", "降低", "提高"]):
            return "modify"
        elif any(word in message_lower for word in ["应用", "确认", "是的", "好的", "执行"]):
            return "apply"
        elif any(word in message_lower for word in ["回测", "测试", "验证效果"]):
            return "backtest"
        elif any(word in message_lower for word in ["持仓", "交易", "上下文", "状态"]):
            return "context"
        else:
            return "greeting"

    def _check_approval(self, message: str) -> bool:
        """检查用户是否批准"""
        approval_phrases = [
            "是的",
            "确认",
            "同意",
            "好的",
            "应用",
            "执行",
            "yes",
            "confirm",
            "apply",
            "请应用",
            "可以",
        ]
        message_lower = message.lower()
        return any(phrase in message_lower for phrase in approval_phrases)

    async def execute_tool(
        self,
        tool_name: str,
        tool_input: dict[str, Any],
    ) -> dict[str, Any]:
        """
        执行工具

        Args:
            tool_name: 工具名称
            tool_input: 工具输入

        Returns:
            工具输出
        """
        # 添加会话 ID
        tool_input["session_id"] = self.session_id

        # Pre-tool hook
        pre_result = await pre_tool_safety_check(
            {"tool_name": tool_name, "tool_input": tool_input},
            None,
            self.hook_context,
        )

        if pre_result.get("hookSpecificOutput", {}).get("permissionDecision") == "deny":
            return {
                "content": [
                    {
                        "type": "text",
                        "text": pre_result["hookSpecificOutput"]["permissionDecisionReason"],
                    }
                ],
                "is_error": True,
            }

        # 执行工具
        if tool_name not in self.tools:
            return {
                "content": [{"type": "text", "text": f"Unknown tool: {tool_name}"}],
                "is_error": True,
            }

        try:
            result = await self.tools[tool_name](tool_input)
        except Exception as e:
            result = {
                "content": [{"type": "text", "text": f"Tool execution error: {e}"}],
                "is_error": True,
            }

        # Post-tool hook
        await post_tool_audit_log(
            {
                "tool_name": tool_name,
                "tool_input": tool_input,
                "tool_response": result,
                "is_error": result.get("is_error", False),
            },
            None,
            self.hook_context,
        )

        return result

    async def close(self) -> None:
        """关闭 Agent"""
        if self._client and hasattr(self._client, "disconnect"):
            await self._client.disconnect()

        # 清除暂存的变更
        clear_staged_changes(self.session_id)


async def create_optimizer_agent(
    session_id: str,
    user_id: str = "default",
    redis_url: Optional[str] = None,
) -> StrategyOptimizerAgent:
    """
    创建并初始化策略优化 Agent

    Args:
        session_id: 会话 ID
        user_id: 用户 ID
        redis_url: Redis URL

    Returns:
        初始化后的 Agent
    """
    agent = StrategyOptimizerAgent(
        session_id=session_id,
        user_id=user_id,
        redis_url=redis_url,
    )
    await agent.initialize()
    return agent
