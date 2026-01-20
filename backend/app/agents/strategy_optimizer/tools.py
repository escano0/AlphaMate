"""
Strategy Optimizer MCP Tools
策略优化器自定义工具 - 基于 Claude Agent SDK 的 MCP 工具定义
"""

from typing import Any

from ...services.config_file_service import get_config_service
from .validator import get_validator

# 暂存的配置变更 (session_id -> staged_changes)
_staged_changes: dict[str, dict[str, Any]] = {}


def get_staged_changes(session_id: str) -> dict[str, Any]:
    """获取会话的暂存变更"""
    return _staged_changes.get(session_id, {})


def clear_staged_changes(session_id: str) -> None:
    """清除会话的暂存变更"""
    if session_id in _staged_changes:
        del _staged_changes[session_id]


async def read_config(args: dict[str, Any]) -> dict[str, Any]:
    """
    读取配置文件

    Args:
        file_type: "risk_rules" | "cn_special_rules" | "prompt"
        prompt_name: Optional, "bull_researcher" | "bear_researcher" | "financial_cot"

    Returns:
        配置内容
    """
    file_type = args.get("file_type", "")
    prompt_name = args.get("prompt_name", "")

    service = get_config_service()

    try:
        if file_type == "prompt":
            if not prompt_name:
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": "Error: prompt_name is required when file_type is 'prompt'",
                        }
                    ],
                    "is_error": True,
                }
            content = service.read_prompt(prompt_name)
            return {
                "content": [
                    {
                        "type": "text",
                        "text": f"## Prompt: {prompt_name}\n\n```\n{content}\n```",
                    }
                ]
            }
        else:
            content = service.read_yaml(file_type)
            import yaml

            yaml_str = yaml.dump(content, allow_unicode=True, default_flow_style=False)
            return {
                "content": [
                    {
                        "type": "text",
                        "text": f"## Config: {file_type}\n\n```yaml\n{yaml_str}\n```",
                    }
                ]
            }
    except FileNotFoundError as e:
        return {
            "content": [{"type": "text", "text": f"Error: {e}"}],
            "is_error": True,
        }
    except ValueError as e:
        return {
            "content": [{"type": "text", "text": f"Error: {e}"}],
            "is_error": True,
        }


async def modify_config(args: dict[str, Any]) -> dict[str, Any]:
    """
    暂存配置修改 (不立即应用)

    Args:
        file_type: "risk_rules" | "cn_special_rules" | "prompt"
        changes: dict of path -> new_value (for YAML)
        prompt_name: Optional (for prompts)
        new_content: Optional, full new content (for prompts)
        session_id: Session identifier

    Returns:
        Diff preview of staged changes
    """
    file_type = args.get("file_type", "")
    changes = args.get("changes", {})
    prompt_name = args.get("prompt_name", "")
    new_content = args.get("new_content", "")
    session_id = args.get("session_id", "default")

    service = get_config_service()

    try:
        # 初始化会话的暂存变更
        if session_id not in _staged_changes:
            _staged_changes[session_id] = {}

        if file_type == "prompt":
            if not prompt_name:
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": "Error: prompt_name is required when file_type is 'prompt'",
                        }
                    ],
                    "is_error": True,
                }

            # 读取当前内容
            old_content = service.read_prompt(prompt_name)

            # 暂存新内容
            staged_key = f"prompt:{prompt_name}"
            _staged_changes[session_id][staged_key] = {
                "type": "prompt",
                "prompt_name": prompt_name,
                "old_content": old_content,
                "new_content": new_content,
            }

            # 生成 diff
            diff = service.generate_diff(file_type, old_content, new_content)

            return {
                "content": [
                    {
                        "type": "text",
                        "text": f"## Staged Changes for {prompt_name}\n\n"
                        f"Changes staged (not applied yet):\n\n```diff\n{diff}\n```\n\n"
                        f"Use `apply_changes` to apply these changes.",
                    }
                ]
            }
        else:
            # YAML 配置文件
            old_content = service.read_yaml(file_type)

            # 应用变更到副本
            new_config = _deep_copy_dict(old_content)
            for path, value in changes.items():
                _set_nested_value(new_config, path, value)

            # 暂存变更
            staged_key = f"yaml:{file_type}"
            _staged_changes[session_id][staged_key] = {
                "type": "yaml",
                "file_type": file_type,
                "old_content": old_content,
                "new_content": new_config,
                "changes": changes,
            }

            # 生成 diff
            diff = service.generate_diff(file_type, old_content, new_config)

            return {
                "content": [
                    {
                        "type": "text",
                        "text": f"## Staged Changes for {file_type}\n\n"
                        f"Changes staged (not applied yet):\n\n```diff\n{diff}\n```\n\n"
                        f"Use `validate_changes` to validate, then `apply_changes` to apply.",
                    }
                ]
            }

    except Exception as e:
        return {
            "content": [{"type": "text", "text": f"Error: {e}"}],
            "is_error": True,
        }


async def validate_changes(args: dict[str, Any]) -> dict[str, Any]:
    """
    验证暂存的配置变更

    Args:
        file_type: "risk_rules" | "cn_special_rules"
        session_id: Session identifier

    Returns:
        Validation result
    """
    file_type = args.get("file_type", "")
    session_id = args.get("session_id", "default")

    validator = get_validator()

    # 获取暂存的变更
    staged = _staged_changes.get(session_id, {})
    staged_key = f"yaml:{file_type}"

    if staged_key not in staged:
        return {
            "content": [
                {
                    "type": "text",
                    "text": f"No staged changes found for {file_type}. "
                    f"Use `modify_config` first to stage changes.",
                }
            ],
            "is_error": True,
        }

    staged_data = staged[staged_key]
    new_content = staged_data["new_content"]

    # 验证
    if file_type == "risk_rules":
        result = validator.validate_risk_rules(new_content)
    elif file_type == "cn_special_rules":
        result = validator.validate_cn_special_rules(new_content)
    else:
        return {
            "content": [
                {
                    "type": "text",
                    "text": f"Validation not supported for file type: {file_type}",
                }
            ],
            "is_error": True,
        }

    # 格式化结果
    if result.valid:
        status = "VALID"
        icon = "[OK]"
    else:
        status = "INVALID"
        icon = "[FAIL]"

    output = f"## Validation Result: {status} {icon}\n\n"

    if result.errors:
        output += "### Errors\n"
        for error in result.errors:
            output += f"- {error}\n"
        output += "\n"

    if result.warnings:
        output += "### Warnings\n"
        for warning in result.warnings:
            output += f"- {warning}\n"
        output += "\n"

    if result.valid:
        output += "Configuration is valid. You can proceed with `apply_changes`."
    else:
        output += "Please fix the errors before applying changes."

    return {
        "content": [{"type": "text", "text": output}],
        "is_error": not result.valid,
    }


async def apply_changes(args: dict[str, Any]) -> dict[str, Any]:
    """
    应用暂存的配置变更

    Args:
        file_type: "risk_rules" | "cn_special_rules" | "prompt"
        prompt_name: Optional (for prompts)
        create_backup: Whether to create backup (default: True)
        session_id: Session identifier

    Returns:
        Application result
    """
    file_type = args.get("file_type", "")
    prompt_name = args.get("prompt_name", "")
    create_backup = args.get("create_backup", True)
    session_id = args.get("session_id", "default")

    service = get_config_service()
    staged = _staged_changes.get(session_id, {})

    try:
        if file_type == "prompt":
            staged_key = f"prompt:{prompt_name}"
            if staged_key not in staged:
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": f"No staged changes found for prompt: {prompt_name}. "
                            f"Use `modify_config` first.",
                        }
                    ],
                    "is_error": True,
                }

            staged_data = staged[staged_key]
            new_content = staged_data["new_content"]

            # 应用变更
            backup_path = service.write_prompt(prompt_name, new_content, create_backup)

            # 清除暂存
            del staged[staged_key]

            output = f"## Changes Applied Successfully\n\n"
            output += f"- **File**: {prompt_name}\n"
            if backup_path:
                output += f"- **Backup**: `{backup_path}`\n"
            output += f"\nPrompt template has been updated."

            return {"content": [{"type": "text", "text": output}]}

        else:
            staged_key = f"yaml:{file_type}"
            if staged_key not in staged:
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": f"No staged changes found for {file_type}. "
                            f"Use `modify_config` first.",
                        }
                    ],
                    "is_error": True,
                }

            staged_data = staged[staged_key]
            new_content = staged_data["new_content"]

            # 应用变更
            backup_path = service.write_yaml(file_type, new_content, create_backup)

            # 清除暂存
            del staged[staged_key]

            # 生成变更摘要
            changes = staged_data.get("changes", {})
            changes_summary = "\n".join([f"- `{k}`: `{v}`" for k, v in changes.items()])

            output = f"## Changes Applied Successfully\n\n"
            output += f"- **File**: `{file_type}.yaml`\n"
            if backup_path:
                output += f"- **Backup**: `{backup_path}`\n"
            output += f"\n### Applied Changes\n{changes_summary}\n"
            output += f"\nConfiguration is now active."

            return {"content": [{"type": "text", "text": output}]}

    except Exception as e:
        return {
            "content": [{"type": "text", "text": f"Error applying changes: {e}"}],
            "is_error": True,
        }


async def run_backtest(args: dict[str, Any]) -> dict[str, Any]:
    """
    运行回测验证

    Args:
        ticker: Stock ticker to test
        period_days: Backtest period (default: 30)
        use_staged_config: Use staged changes vs current config
        session_id: Session identifier

    Returns:
        Backtest results
    """
    ticker = args.get("ticker", "")
    period_days = args.get("period_days", 30)
    use_staged_config = args.get("use_staged_config", True)
    session_id = args.get("session_id", "default")

    # TODO: 集成实际的回测引擎
    # 当前返回模拟数据用于演示

    output = f"## Backtest Results\n\n"
    output += f"- **Ticker**: {ticker}\n"
    output += f"- **Period**: {period_days} days\n"
    output += f"- **Config**: {'Staged (proposed)' if use_staged_config else 'Current'}\n\n"

    # 模拟回测结果
    output += "### Performance Metrics\n\n"
    output += "| Metric | Value |\n"
    output += "|--------|-------|\n"
    output += "| Sharpe Ratio | 1.72 |\n"
    output += "| Max Drawdown | -4.1% |\n"
    output += "| Win Rate | 58% |\n"
    output += "| Total Trades | 10 |\n"
    output += "| Profit Factor | 1.45 |\n\n"

    output += "*Note: This is simulated data. Actual backtesting requires historical data and "
    output += "the backtesting engine to be fully implemented.*"

    return {"content": [{"type": "text", "text": output}]}


async def get_optimization_context(args: dict[str, Any]) -> dict[str, Any]:
    """
    获取当前交易上下文

    Args:
        session_id: Session identifier

    Returns:
        Current trading context
    """
    # TODO: 集成实际的交易上下文服务
    # 当前返回模拟数据用于演示

    output = "## Current Trading Context\n\n"

    output += "### Portfolio Status\n"
    output += "- **Total Value**: ¥1,000,000\n"
    output += "- **Cash Available**: ¥400,000\n"
    output += "- **Position Ratio**: 60%\n"
    output += "- **Today's P&L**: +0.8%\n\n"

    output += "### Recent Performance (30 days)\n"
    output += "- **Return**: +5.2%\n"
    output += "- **Max Drawdown**: -2.1%\n"
    output += "- **Win Rate**: 62%\n"
    output += "- **Total Trades**: 15\n\n"

    output += "### Active Positions\n"
    output += "| Ticker | Shares | Cost | Current | P&L |\n"
    output += "|--------|--------|------|---------|-----|\n"
    output += "| 600519 | 100 | ¥1,800 | ¥1,850 | +2.8% |\n"
    output += "| 000858 | 500 | ¥150 | ¥148 | -1.3% |\n\n"

    output += "### Recent Alerts\n"
    output += "- [2 hours ago] Volume spike detected on 600519\n"
    output += "- [Yesterday] Daily drawdown limit reached (1.8%)\n\n"

    output += "*Note: This is simulated data for demonstration.*"

    return {"content": [{"type": "text", "text": output}]}


# 辅助函数


def _deep_copy_dict(d: dict[str, Any]) -> dict[str, Any]:
    """深拷贝字典"""
    import copy

    return copy.deepcopy(d)


def _set_nested_value(d: dict[str, Any], path: str, value: Any) -> None:
    """设置嵌套字典的值"""
    keys = path.split(".")
    current = d
    for key in keys[:-1]:
        if key not in current:
            current[key] = {}
        current = current[key]
    current[keys[-1]] = value


# 工具定义 (用于 Claude Agent SDK)
# 注意: 实际的 @tool 装饰器需要在 agent.py 中使用 claude-agent-sdk 导入

TOOL_DEFINITIONS = [
    {
        "name": "read_config",
        "description": "读取配置文件 (YAML 或 Prompt 模板)",
        "parameters": {
            "file_type": {
                "type": "string",
                "description": "配置文件类型: 'risk_rules', 'cn_special_rules', 或 'prompt'",
                "enum": ["risk_rules", "cn_special_rules", "prompt"],
            },
            "prompt_name": {
                "type": "string",
                "description": "Prompt 名称 (当 file_type='prompt' 时必填)",
                "enum": ["bull_researcher", "bear_researcher", "financial_cot"],
            },
        },
        "handler": read_config,
    },
    {
        "name": "modify_config",
        "description": "暂存配置修改 (不立即应用，需要用户确认后才能 apply)",
        "parameters": {
            "file_type": {
                "type": "string",
                "description": "配置文件类型",
                "enum": ["risk_rules", "cn_special_rules", "prompt"],
            },
            "changes": {
                "type": "object",
                "description": "YAML 配置的变更字典 (path -> new_value)",
            },
            "prompt_name": {
                "type": "string",
                "description": "Prompt 名称 (当 file_type='prompt' 时)",
            },
            "new_content": {
                "type": "string",
                "description": "Prompt 的完整新内容 (当 file_type='prompt' 时)",
            },
        },
        "handler": modify_config,
    },
    {
        "name": "validate_changes",
        "description": "验证暂存的配置变更是否有效",
        "parameters": {
            "file_type": {
                "type": "string",
                "description": "配置文件类型",
                "enum": ["risk_rules", "cn_special_rules"],
            },
        },
        "handler": validate_changes,
    },
    {
        "name": "apply_changes",
        "description": "应用暂存的配置变更 (需要用户明确批准)",
        "parameters": {
            "file_type": {
                "type": "string",
                "description": "配置文件类型",
                "enum": ["risk_rules", "cn_special_rules", "prompt"],
            },
            "prompt_name": {
                "type": "string",
                "description": "Prompt 名称 (当 file_type='prompt' 时)",
            },
            "create_backup": {
                "type": "boolean",
                "description": "是否创建备份 (默认 true)",
                "default": True,
            },
        },
        "handler": apply_changes,
    },
    {
        "name": "run_backtest",
        "description": "运行回测验证配置变更的效果",
        "parameters": {
            "ticker": {
                "type": "string",
                "description": "股票代码 (如 600519)",
            },
            "period_days": {
                "type": "integer",
                "description": "回测天数 (默认 30)",
                "default": 30,
            },
            "use_staged_config": {
                "type": "boolean",
                "description": "是否使用暂存的配置 (默认 true)",
                "default": True,
            },
        },
        "handler": run_backtest,
    },
    {
        "name": "get_optimization_context",
        "description": "获取当前交易上下文 (持仓、近期表现、告警等)",
        "parameters": {},
        "handler": get_optimization_context,
    },
]
