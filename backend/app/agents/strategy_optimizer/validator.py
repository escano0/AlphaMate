"""
Configuration Validator
配置验证器 - 验证 risk_rules.yaml 和 cn_special_rules.yaml 的有效性
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ValidationResult:
    """验证结果"""

    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class ConfigValidator:
    """配置验证器"""

    # risk_rules.yaml 的验证规则
    RISK_RULES_SCHEMA = {
        "position": {
            "single_stock_max_ratio": {"type": float, "min": 0.01, "max": 1.0},
            "total_position_max_ratio": {"type": float, "min": 0.1, "max": 1.0},
            "overnight_position_max_ratio": {"type": float, "min": 0.0, "max": 1.0},
        },
        "trade": {
            "single_trade_max_ratio": {"type": float, "min": 0.01, "max": 0.5},
            "same_stock_interval_seconds": {"type": int, "min": 0, "max": 3600},
            "daily_trade_count_limit": {"type": int, "min": 1, "max": 100},
        },
        "loss": {
            "daily_max_drawdown": {"type": float, "min": 0.005, "max": 0.1},
            "force_liquidation_drawdown": {"type": float, "min": 0.005, "max": 0.1},
            "consecutive_loss_count": {"type": int, "min": 1, "max": 10},
            "consecutive_loss_pause_minutes": {"type": int, "min": 1, "max": 1440},
            "default_stop_loss_ratio": {"type": float, "min": 0.01, "max": 0.2},
        },
        "system": {
            "api_failure_threshold": {"type": int, "min": 1, "max": 10},
            "api_timeout_seconds": {"type": int, "min": 1, "max": 30},
            "llm_failure_threshold": {"type": int, "min": 1, "max": 10},
        },
        "event_triggers": {
            "volume_spike": {
                "default": {"type": float, "min": 1.5, "max": 10.0},
                "star_market": {"type": float, "min": 1.5, "max": 10.0},
                "chinext": {"type": float, "min": 1.5, "max": 10.0},
                "bse": {"type": float, "min": 1.5, "max": 10.0},
            },
            "price_surge": {
                "default": {"type": float, "min": 0.005, "max": 0.1},
                "star_market": {"type": float, "min": 0.005, "max": 0.2},
                "chinext": {"type": float, "min": 0.005, "max": 0.2},
                "bse": {"type": float, "min": 0.005, "max": 0.3},
            },
            "near_limit_threshold": {"type": float, "min": 0.001, "max": 0.05},
            "large_order_threshold": {"type": int, "min": 10000, "max": 10000000},
            "sector_correlation_count": {"type": int, "min": 1, "max": 10},
            "debounce_seconds": {"type": int, "min": 0, "max": 3600},
        },
    }

    # cn_special_rules.yaml 的验证规则
    CN_SPECIAL_RULES_SCHEMA = {
        "price_limits": {
            "main_board": {"type": float, "min": 0.05, "max": 0.2},
            "star_market": {"type": float, "min": 0.1, "max": 0.3},
            "chinext": {"type": float, "min": 0.1, "max": 0.3},
            "bse": {"type": float, "min": 0.1, "max": 0.5},
            "st": {"type": float, "min": 0.01, "max": 0.1},
        },
    }

    def validate_risk_rules(self, config: dict[str, Any]) -> ValidationResult:
        """
        验证 risk_rules.yaml 配置

        Args:
            config: 配置字典

        Returns:
            验证结果
        """
        result = ValidationResult(valid=True)

        # 验证必需字段
        required_sections = ["position", "trade", "loss", "system"]
        for section in required_sections:
            if section not in config:
                result.errors.append(f"Missing required section: {section}")
                result.valid = False

        # 验证各字段
        self._validate_section(config, self.RISK_RULES_SCHEMA, result)

        # 业务规则验证
        self._validate_business_rules(config, result)

        return result

    def validate_cn_special_rules(self, config: dict[str, Any]) -> ValidationResult:
        """
        验证 cn_special_rules.yaml 配置

        Args:
            config: 配置字典

        Returns:
            验证结果
        """
        result = ValidationResult(valid=True)

        # 验证价格限制配置
        if "price_limits" in config:
            self._validate_section(config, self.CN_SPECIAL_RULES_SCHEMA, result)

        return result

    def validate_changes(
        self,
        file_type: str,
        changes: dict[str, Any],
    ) -> ValidationResult:
        """
        验证待应用的变更

        Args:
            file_type: 配置文件类型 ("risk_rules" | "cn_special_rules")
            changes: 变更字典 (path -> new_value)

        Returns:
            验证结果
        """
        result = ValidationResult(valid=True)

        schema = (
            self.RISK_RULES_SCHEMA
            if file_type == "risk_rules"
            else self.CN_SPECIAL_RULES_SCHEMA
        )

        for path, value in changes.items():
            self._validate_path_value(path, value, schema, result)

        return result

    def _validate_section(
        self,
        config: dict[str, Any],
        schema: dict[str, Any],
        result: ValidationResult,
        prefix: str = "",
    ) -> None:
        """递归验证配置节"""
        for key, rule in schema.items():
            path = f"{prefix}.{key}" if prefix else key

            if key not in config:
                # 可选字段，跳过
                continue

            value = config[key]

            if isinstance(rule, dict) and "type" not in rule:
                # 嵌套字典，递归验证
                if isinstance(value, dict):
                    self._validate_section(value, rule, result, path)
                else:
                    result.errors.append(f"{path}: expected dict, got {type(value).__name__}")
                    result.valid = False
            else:
                # 叶子节点，验证值
                self._validate_value(path, value, rule, result)

    def _validate_value(
        self,
        path: str,
        value: Any,
        rule: dict[str, Any],
        result: ValidationResult,
    ) -> None:
        """验证单个值"""
        expected_type = rule.get("type")

        # 类型检查
        if expected_type and not isinstance(value, expected_type):
            # 允许 int 作为 float
            if expected_type == float and isinstance(value, int):
                value = float(value)
            else:
                result.errors.append(
                    f"{path}: expected {expected_type.__name__}, got {type(value).__name__}"
                )
                result.valid = False
                return

        # 范围检查
        min_val = rule.get("min")
        max_val = rule.get("max")

        if min_val is not None and value < min_val:
            result.errors.append(f"{path}: value {value} is below minimum {min_val}")
            result.valid = False

        if max_val is not None and value > max_val:
            result.errors.append(f"{path}: value {value} is above maximum {max_val}")
            result.valid = False

    def _validate_path_value(
        self,
        path: str,
        value: Any,
        schema: dict[str, Any],
        result: ValidationResult,
    ) -> None:
        """验证路径对应的值"""
        keys = path.split(".")
        current_schema = schema

        for key in keys:
            if key not in current_schema:
                result.warnings.append(f"Unknown config path: {path}")
                return
            current_schema = current_schema[key]

        if isinstance(current_schema, dict) and "type" in current_schema:
            self._validate_value(path, value, current_schema, result)

    def _validate_business_rules(
        self,
        config: dict[str, Any],
        result: ValidationResult,
    ) -> None:
        """验证业务规则一致性"""
        # 规则1: 单股最大仓位不应超过总仓位上限
        if "position" in config:
            pos = config["position"]
            single_max = pos.get("single_stock_max_ratio", 0)
            total_max = pos.get("total_position_max_ratio", 1)
            if single_max > total_max:
                result.errors.append(
                    f"single_stock_max_ratio ({single_max}) cannot exceed "
                    f"total_position_max_ratio ({total_max})"
                )
                result.valid = False

            # 规则2: 隔夜持仓不应超过总仓位
            overnight = pos.get("overnight_position_max_ratio", 0)
            if overnight > total_max:
                result.warnings.append(
                    f"overnight_position_max_ratio ({overnight}) exceeds "
                    f"total_position_max_ratio ({total_max})"
                )

        # 规则3: 强制平仓阈值不应低于日内最大回撤
        if "loss" in config:
            loss = config["loss"]
            daily_dd = loss.get("daily_max_drawdown", 0)
            force_dd = loss.get("force_liquidation_drawdown", 0)
            if force_dd < daily_dd:
                result.warnings.append(
                    f"force_liquidation_drawdown ({force_dd}) is lower than "
                    f"daily_max_drawdown ({daily_dd}), this may cause unexpected liquidations"
                )

        # 规则4: 警告过于激进的配置
        if "loss" in config:
            daily_dd = config["loss"].get("daily_max_drawdown", 0)
            if daily_dd >= 0.05:
                result.warnings.append(
                    f"daily_max_drawdown ({daily_dd}) is quite high, "
                    f"consider a more conservative value (< 0.05)"
                )

        if "position" in config:
            single_max = config["position"].get("single_stock_max_ratio", 0)
            if single_max >= 0.4:
                result.warnings.append(
                    f"single_stock_max_ratio ({single_max}) is quite high, "
                    f"consider diversification (< 0.4)"
                )


# 单例实例
_validator: ConfigValidator | None = None


def get_validator() -> ConfigValidator:
    """获取配置验证器单例"""
    global _validator
    if _validator is None:
        _validator = ConfigValidator()
    return _validator
