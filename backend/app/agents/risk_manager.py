"""
Risk Manager - 风控管理器
"""

import logging
from pathlib import Path
from typing import Optional

import yaml

logger = logging.getLogger(__name__)


class RiskManager:
    """风控管理器 - 基于规则引擎审核交易提案"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化风控管理器

        Args:
            config_path: 风控配置文件路径，默认使用 config/risk_rules.yaml
        """
        self.config = self._load_config(config_path)
        logger.info(f"RiskManager initialized with config: {self.config}")

    def _load_config(self, config_path: Optional[str]) -> dict:
        """
        加载风控配置，找不到则用默认值

        Args:
            config_path: 配置文件路径

        Returns:
            配置字典
        """
        if config_path is None:
            # 默认路径
            backend_dir = Path(__file__).parent.parent.parent
            config_path = backend_dir / "config" / "risk_rules.yaml"
        else:
            config_path = Path(config_path)

        if config_path.exists():
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
                    logger.info(f"Loaded risk config from {config_path}")
                    return config
            except Exception as e:
                logger.warning(f"Failed to load config from {config_path}: {e}")
                return self._default_config()
        else:
            logger.warning(f"Config file not found: {config_path}, using defaults")
            return self._default_config()

    def _default_config(self) -> dict:
        """
        默认风控规则

        Returns:
            默认配置字典
        """
        return {
            "max_daily_drawdown": 0.02,  # 2%
            "max_single_position": 0.30,  # 30%
            "max_total_position": 0.90,  # 90%
            "max_single_trade": 0.05,  # 5%
        }

    def review(self, proposal: dict, portfolio: dict) -> dict:
        """
        审核交易提案

        Args:
            proposal: 交易提案
                - ticker (str): 股票代码
                - action (str): BUY | SELL | HOLD
                - quantity (int): 数量
                - price (float): 价格

            portfolio: 投资组合
                - cash (float): 现金
                - total_assets (float): 总资产
                - initial_capital (float, optional): 初始资金
                - positions (dict): 持仓字典
                    - ticker -> {quantity, market_value, current_price, available_quantity}

        Returns:
            审核结果:
                - decision (str): APPROVED | REJECTED | MODIFIED
                - reason (str): 原因
                - modified_proposal (dict, optional): 修改后的提案
        """
        action = proposal.get("action", "HOLD").upper()
        ticker = proposal.get("ticker")

        logger.info(f"Reviewing proposal: {action} {ticker}")

        # 检查每日回撤
        total_assets = portfolio.get("total_assets", 0)
        initial_capital = portfolio.get("initial_capital")
        if initial_capital:
            drawdown_check = self._check_daily_drawdown(total_assets, initial_capital)
            if drawdown_check["decision"] == "REJECTED":
                return drawdown_check

        # HOLD直接通过
        if action == "HOLD":
            return {
                "decision": "APPROVED",
                "reason": "HOLD action approved",
            }

        # BUY审核
        if action == "BUY":
            return self._review_buy(proposal, portfolio)

        # SELL审核
        if action == "SELL":
            return self._review_sell(proposal, portfolio)

        # 未知action
        logger.warning(f"Unknown action: {action}")
        return {
            "decision": "REJECTED",
            "reason": f"Unknown action: {action}",
        }

    def _check_daily_drawdown(self, total_assets: float, initial_capital: float) -> dict:
        """
        检查每日回撤

        Args:
            total_assets: 当前总资产
            initial_capital: 初始资金

        Returns:
            审核结果字典
        """
        if initial_capital <= 0:
            return {"decision": "APPROVED", "reason": "No initial capital to check"}

        drawdown = (initial_capital - total_assets) / initial_capital
        max_drawdown = self.config["max_daily_drawdown"]

        if drawdown >= max_drawdown:
            logger.warning(f"Daily drawdown {drawdown:.2%} >= {max_drawdown:.2%}")
            return {
                "decision": "REJECTED",
                "reason": f"Daily drawdown {drawdown:.2%} exceeds limit {max_drawdown:.2%}",
            }

        return {"decision": "APPROVED", "reason": "Drawdown within limit"}

    def _review_buy(self, proposal: dict, portfolio: dict) -> dict:
        """
        审核买入提案

        Args:
            proposal: 买入提案
            portfolio: 投资组合

        Returns:
            审核结果字典
        """
        ticker = proposal.get("ticker")
        quantity = proposal.get("quantity", 0)
        price = proposal.get("price", 0)

        if quantity <= 0 or price <= 0:
            return {
                "decision": "REJECTED",
                "reason": "Invalid quantity or price",
            }

        trade_value = quantity * price
        cash = portfolio.get("cash", 0)
        total_assets = portfolio.get("total_assets", 0)
        positions = portfolio.get("positions", {})

        # 1. 资金不足
        if trade_value > cash:
            logger.warning(f"Insufficient funds: need {trade_value}, have {cash}")
            return {
                "decision": "REJECTED",
                "reason": f"Insufficient funds: need {trade_value:.2f}, have {cash:.2f}",
            }

        # 2. 单笔交易超过5%总资产
        max_single_trade = self.config["max_single_trade"]
        if total_assets > 0 and trade_value > total_assets * max_single_trade:
            logger.warning(
                f"Single trade {trade_value:.2f} exceeds {max_single_trade:.0%} of total assets {total_assets:.2f}"
            )
            return {
                "decision": "REJECTED",
                "reason": f"Single trade exceeds {max_single_trade:.0%} limit",
            }

        # 3. 单股仓位超过30%
        current_position_value = self._get_position_value(ticker, portfolio)
        new_position_value = current_position_value + trade_value
        max_single_position = self.config["max_single_position"]

        if total_assets > 0 and new_position_value > total_assets * max_single_position:
            logger.warning(
                f"Position value {new_position_value:.2f} exceeds {max_single_position:.0%} of total assets {total_assets:.2f}"
            )
            return {
                "decision": "REJECTED",
                "reason": f"Single position exceeds {max_single_position:.0%} limit",
            }

        # 4. 总仓位超过90%
        total_position_value = self._get_total_position_value(portfolio)
        new_total_position_value = total_position_value + trade_value
        max_total_position = self.config["max_total_position"]

        if total_assets > 0 and new_total_position_value > total_assets * max_total_position:
            logger.warning(
                f"Total position value {new_total_position_value:.2f} exceeds {max_total_position:.0%} of total assets {total_assets:.2f}"
            )
            return {
                "decision": "REJECTED",
                "reason": f"Total position exceeds {max_total_position:.0%} limit",
            }

        # 通过所有检查
        logger.info(f"BUY proposal approved: {ticker} x{quantity} @{price}")
        return {
            "decision": "APPROVED",
            "reason": "All risk checks passed",
        }

    def _review_sell(self, proposal: dict, portfolio: dict) -> dict:
        """
        审核卖出提案

        Args:
            proposal: 卖出提案
            portfolio: 投资组合

        Returns:
            审核结果字典
        """
        ticker = proposal.get("ticker")
        quantity = proposal.get("quantity", 0)
        positions = portfolio.get("positions", {})

        if quantity <= 0:
            return {
                "decision": "REJECTED",
                "reason": "Invalid quantity",
            }

        # 1. 无持仓
        if ticker not in positions:
            logger.warning(f"No position for {ticker}")
            return {
                "decision": "REJECTED",
                "reason": f"No position for {ticker}",
            }

        position = positions[ticker]
        available_quantity = position.get("available_quantity", 0)

        # 2. 可卖数量不足（T+1限制）
        if quantity > available_quantity:
            logger.warning(
                f"Insufficient available quantity: need {quantity}, have {available_quantity}"
            )
            return {
                "decision": "REJECTED",
                "reason": f"Insufficient available quantity (T+1): need {quantity}, have {available_quantity}",
            }

        # 通过所有检查
        logger.info(f"SELL proposal approved: {ticker} x{quantity}")
        return {
            "decision": "APPROVED",
            "reason": "All risk checks passed",
        }

    def _get_position_value(self, ticker: str, portfolio: dict) -> float:
        """
        获取指定股票的持仓市值

        Args:
            ticker: 股票代码
            portfolio: 投资组合

        Returns:
            持仓市值
        """
        positions = portfolio.get("positions", {})
        if ticker not in positions:
            return 0.0
        return positions[ticker].get("market_value", 0.0)

    def _get_total_position_value(self, portfolio: dict) -> float:
        """
        获取总持仓市值

        Args:
            portfolio: 投资组合

        Returns:
            总持仓市值
        """
        positions = portfolio.get("positions", {})
        return sum(pos.get("market_value", 0.0) for pos in positions.values())
