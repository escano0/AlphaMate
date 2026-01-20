"""模拟交易引擎 - 实现A股模拟交易"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, List, Literal, Optional

from .cost_calculator import CNStockCostCalculator
from .t_plus_one import TPlusOneTracker


@dataclass
class SimulatedPosition:
    """模拟持仓"""

    ticker: str
    name: str = ""
    quantity: int = 0
    available_quantity: int = 0
    cost_price: float = 0.0
    current_price: float = 0.0

    @property
    def cost_amount(self) -> float:
        """持仓成本"""
        return self.quantity * self.cost_price

    @property
    def market_value(self) -> float:
        """市值"""
        return self.quantity * self.current_price

    @property
    def profit_loss(self) -> float:
        """盈亏金额"""
        return self.market_value - self.cost_amount

    @property
    def profit_loss_pct(self) -> float:
        """盈亏比例"""
        if self.cost_amount == 0:
            return 0.0
        return (self.profit_loss / self.cost_amount) * 100


@dataclass
class TradeRecord:
    """交易记录"""

    id: int
    ticker: str
    direction: str
    quantity: int
    price: float
    amount: float
    commission: float
    stamp_duty: float
    total_cost: float
    trade_date: date
    created_at: datetime


class TradingSimulator:
    """模拟交易引擎 - 实现A股模拟交易

    Features:
    - T+1交易规则
    - 交易成本计算
    - 持仓管理
    - 盈亏统计
    """

    def __init__(
        self,
        initial_capital: float = 100000.0,
        cost_calculator: Optional[CNStockCostCalculator] = None,
    ):
        """初始化模拟交易引擎

        Args:
            initial_capital: 初始资金
            cost_calculator: 成本计算器
        """
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.cost_calculator = cost_calculator or CNStockCostCalculator()
        self.t_plus_one = TPlusOneTracker()
        self.positions: Dict[str, SimulatedPosition] = {}
        self.trades: List[TradeRecord] = []
        self._trade_counter = 0
        self._current_date: Optional[date] = None

    @property
    def total_assets(self) -> float:
        """总资产 = 现金 + 持仓市值"""
        position_value = sum(pos.market_value for pos in self.positions.values())
        return self.cash + position_value

    @property
    def total_profit_loss(self) -> float:
        """总盈亏金额"""
        return self.total_assets - self.initial_capital

    @property
    def total_profit_loss_pct(self) -> float:
        """总盈亏比例"""
        if self.initial_capital == 0:
            return 0.0
        return (self.total_profit_loss / self.initial_capital) * 100

    def set_current_date(self, d: date) -> None:
        """设置当前日期，跨日时自动更新T+1

        Args:
            d: 日期
        """
        if self._current_date is not None and d > self._current_date:
            # 跨日，更新T+1
            self.t_plus_one.next_day(d)
            # 更新持仓可卖数量
            self._sync_available_quantities()

        self._current_date = d

    def update_price(self, ticker: str, price: float) -> None:
        """更新股票价格

        Args:
            ticker: 股票代码
            price: 价格
        """
        if ticker in self.positions:
            self.positions[ticker].current_price = price

    def execute_order(
        self,
        ticker: str,
        direction: Literal["BUY", "SELL"],
        quantity: int,
        price: float,
        trade_date: date,
        name: str = "",
    ) -> dict:
        """执行交易

        Args:
            ticker: 股票代码
            direction: 方向 (BUY/SELL)
            quantity: 数量
            price: 价格
            trade_date: 交易日期
            name: 股票名称

        Returns:
            dict: {
                success: bool,
                reason: str (if failed),
                trade_id, amount, cost, cash_after (if success),
                pnl (if SELL)
            }
        """
        # 更新当前日期
        self.set_current_date(trade_date)

        # 计算成本
        cost_info = self.cost_calculator.calculate(quantity, price, direction)
        amount = cost_info["amount"]
        total_cost = cost_info["total"]

        if direction == "BUY":
            return self._execute_buy(
                ticker, quantity, price, trade_date, name, amount, total_cost, cost_info
            )
        else:
            return self._execute_sell(
                ticker, quantity, price, trade_date, amount, total_cost, cost_info
            )

    def _execute_buy(
        self,
        ticker: str,
        quantity: int,
        price: float,
        trade_date: date,
        name: str,
        amount: float,
        total_cost: float,
        cost_info: dict,
    ) -> dict:
        """执行买入"""
        # 验证: 数量必须是100的倍数
        if quantity % 100 != 0:
            return {"success": False, "reason": "数量必须是100的倍数 (1手=100股)"}

        # 验证: 资金充足
        required = amount + total_cost
        if self.cash < required:
            return {
                "success": False,
                "reason": f"资金不足，需要{required:.2f}元，可用{self.cash:.2f}元",
            }

        # 扣除资金
        self.cash -= required

        # 更新T+1持仓
        self.t_plus_one.buy(ticker, quantity, trade_date)

        # 更新持仓
        if ticker not in self.positions:
            self.positions[ticker] = SimulatedPosition(
                ticker=ticker, name=name, current_price=price
            )

        position = self.positions[ticker]
        # 更新成本价 (加权平均)
        old_cost = position.quantity * position.cost_price
        new_cost = amount + total_cost
        position.cost_price = (old_cost + new_cost) / (position.quantity + quantity)
        position.quantity += quantity
        position.available_quantity = self.t_plus_one.get_available_quantity(ticker)

        # 记录交易
        trade_id = self._add_trade_record(
            ticker, direction="BUY", quantity=quantity, price=price,
            amount=amount, cost_info=cost_info, trade_date=trade_date
        )

        return {
            "success": True,
            "trade_id": trade_id,
            "amount": amount,
            "cost": total_cost,
            "cash_after": self.cash,
        }

    def _execute_sell(
        self,
        ticker: str,
        quantity: int,
        price: float,
        trade_date: date,
        amount: float,
        total_cost: float,
        cost_info: dict,
    ) -> dict:
        """执行卖出"""
        # 验证: 持仓存在
        if ticker not in self.positions:
            return {"success": False, "reason": "未持有该股票"}

        position = self.positions[ticker]

        # 验证: 可卖数量充足 (T+1)
        available = self.t_plus_one.get_available_quantity(ticker)
        if available < quantity:
            return {
                "success": False,
                "reason": f"可卖数量不足，需要{quantity}股，可用{available}股 (T+1规则)",
            }

        # 执行T+1卖出
        if not self.t_plus_one.sell(ticker, quantity):
            return {"success": False, "reason": "卖出失败"}

        # 增加资金
        received = amount - total_cost
        self.cash += received

        # 计算盈亏
        cost_amount = quantity * position.cost_price
        pnl = received - cost_amount

        # 更新持仓
        position.quantity -= quantity
        position.available_quantity = self.t_plus_one.get_available_quantity(ticker)

        # 清理空持仓
        if position.quantity == 0:
            del self.positions[ticker]

        # 记录交易
        trade_id = self._add_trade_record(
            ticker, direction="SELL", quantity=quantity, price=price,
            amount=amount, cost_info=cost_info, trade_date=trade_date
        )

        return {
            "success": True,
            "trade_id": trade_id,
            "amount": amount,
            "cost": total_cost,
            "cash_after": self.cash,
            "pnl": pnl,
        }

    def _add_trade_record(
        self,
        ticker: str,
        direction: str,
        quantity: int,
        price: float,
        amount: float,
        cost_info: dict,
        trade_date: date,
    ) -> int:
        """添加交易记录"""
        self._trade_counter += 1
        trade = TradeRecord(
            id=self._trade_counter,
            ticker=ticker,
            direction=direction,
            quantity=quantity,
            price=price,
            amount=amount,
            commission=cost_info["commission"],
            stamp_duty=cost_info["stamp_duty"],
            total_cost=cost_info["total"],
            trade_date=trade_date,
            created_at=datetime.now(),
        )
        self.trades.append(trade)
        return trade.id

    def _sync_available_quantities(self) -> None:
        """同步可卖数量 (跨日后调用)"""
        for ticker, position in self.positions.items():
            position.available_quantity = self.t_plus_one.get_available_quantity(ticker)

    def get_portfolio_summary(self) -> dict:
        """获取组合摘要

        Returns:
            dict: {
                cash: 现金,
                total_assets: 总资产,
                total_profit_loss: 总盈亏,
                total_profit_loss_pct: 总盈亏比例,
                positions: [{...}]
            }
        """
        positions = [
            {
                "ticker": pos.ticker,
                "name": pos.name,
                "quantity": pos.quantity,
                "available_quantity": pos.available_quantity,
                "cost_price": round(pos.cost_price, 2),
                "current_price": round(pos.current_price, 2),
                "cost_amount": round(pos.cost_amount, 2),
                "market_value": round(pos.market_value, 2),
                "profit_loss": round(pos.profit_loss, 2),
                "profit_loss_pct": round(pos.profit_loss_pct, 2),
            }
            for pos in self.positions.values()
        ]

        return {
            "cash": round(self.cash, 2),
            "total_assets": round(self.total_assets, 2),
            "total_profit_loss": round(self.total_profit_loss, 2),
            "total_profit_loss_pct": round(self.total_profit_loss_pct, 2),
            "positions": positions,
        }

    def get_trades(self, limit: int = 50) -> List[dict]:
        """获取交易记录

        Args:
            limit: 数量限制

        Returns:
            list[dict]: 交易记录列表
        """
        recent_trades = self.trades[-limit:] if limit else self.trades
        return [
            {
                "id": trade.id,
                "ticker": trade.ticker,
                "direction": trade.direction,
                "quantity": trade.quantity,
                "price": round(trade.price, 2),
                "amount": round(trade.amount, 2),
                "commission": round(trade.commission, 2),
                "stamp_duty": round(trade.stamp_duty, 2),
                "total_cost": round(trade.total_cost, 2),
                "trade_date": trade.trade_date.isoformat(),
                "created_at": trade.created_at.isoformat(),
            }
            for trade in reversed(recent_trades)
        ]
