"""T+1持仓追踪器 - 实现A股T+1交收规则"""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List


@dataclass
class PendingPosition:
    """待交收持仓"""
    quantity: int
    buy_date: date


@dataclass
class Holding:
    """持仓数据"""
    total: int = 0  # 总持仓
    available: int = 0  # 可卖数量
    pending: List[PendingPosition] = field(default_factory=list)  # 待交收


class TPlusOneTracker:
    """T+1持仓追踪器 - 追踪A股T+1交收规则

    A股实行T+1交易制度:
    - 当日买入的股票次日才能卖出
    - total: 总持仓数量
    - available: 可卖数量 (不包含当日买入)
    - pending: 待交收列表 (当日买入)
    """

    def __init__(self):
        self.holdings: Dict[str, Holding] = {}

    def get_holding(self, ticker: str) -> dict:
        """获取持仓信息

        Returns:
            dict: {total, available, pending}
        """
        holding = self.holdings.get(ticker, Holding())
        return {
            "total": holding.total,
            "available": holding.available,
            "pending": [
                {"quantity": p.quantity, "buy_date": p.buy_date.isoformat()}
                for p in holding.pending
            ],
        }

    def buy(self, ticker: str, quantity: int, trade_date: date) -> None:
        """买入股票

        Args:
            ticker: 股票代码
            quantity: 数量
            trade_date: 交易日期

        买入后:
        - total增加
        - 添加到pending
        - available不变 (次日才可卖)
        """
        if ticker not in self.holdings:
            self.holdings[ticker] = Holding()

        holding = self.holdings[ticker]
        holding.total += quantity
        holding.pending.append(PendingPosition(quantity=quantity, buy_date=trade_date))

    def sell(self, ticker: str, quantity: int) -> bool:
        """卖出股票

        Args:
            ticker: 股票代码
            quantity: 数量

        Returns:
            bool: 是否成功 (只能卖available数量)
        """
        if ticker not in self.holdings:
            return False

        holding = self.holdings[ticker]

        # 检查可卖数量
        if holding.available < quantity:
            return False

        # 减少持仓
        holding.total -= quantity
        holding.available -= quantity

        # 清理空持仓
        if holding.total == 0:
            del self.holdings[ticker]

        return True

    def next_day(self, current_date: date) -> None:
        """跨日处理 - 将待交收转为可卖

        Args:
            current_date: 当前日期

        将buy_date < current_date的pending转为available
        """
        for ticker, holding in list(self.holdings.items()):
            settled = []
            remaining = []

            for pending in holding.pending:
                if pending.buy_date < current_date:
                    # 已交收，可以卖出
                    settled.append(pending)
                else:
                    # 未交收，继续等待
                    remaining.append(pending)

            # 更新可卖数量
            settled_quantity = sum(p.quantity for p in settled)
            holding.available += settled_quantity
            holding.pending = remaining

    def get_available_quantity(self, ticker: str) -> int:
        """获取可卖数量"""
        if ticker not in self.holdings:
            return 0
        return self.holdings[ticker].available

    def get_total_quantity(self, ticker: str) -> int:
        """获取总持仓数量"""
        if ticker not in self.holdings:
            return 0
        return self.holdings[ticker].total

    def clear(self) -> None:
        """清空所有持仓"""
        self.holdings.clear()
