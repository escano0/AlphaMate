"""A股交易成本计算器"""

from typing import Literal


class CNStockCostCalculator:
    """A股交易成本计算器

    A股交易成本包括:
    1. 佣金 (commission): 买卖双向收取，默认0.025%，最低5元
    2. 印花税 (stamp_duty): 仅卖出收取，0.05%
    3. 过户费 (transfer_fee): 买卖双向收取，0.001%
    """

    def __init__(
        self,
        commission_rate: float = 0.00025,  # 0.025% 佣金率
        min_commission: float = 5.0,  # 最低5元
        stamp_duty_rate: float = 0.0005,  # 0.05% 印花税 (仅卖出)
        transfer_fee_rate: float = 0.00001,  # 0.001% 过户费
    ):
        """初始化成本计算器

        Args:
            commission_rate: 佣金率
            min_commission: 最低佣金
            stamp_duty_rate: 印花税率 (仅卖出)
            transfer_fee_rate: 过户费率
        """
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_duty_rate = stamp_duty_rate
        self.transfer_fee_rate = transfer_fee_rate

    def calculate(
        self, quantity: int, price: float, direction: Literal["BUY", "SELL"]
    ) -> dict:
        """计算交易成本

        Args:
            quantity: 数量
            price: 价格
            direction: 方向 (BUY/SELL)

        Returns:
            dict: {
                amount: 交易金额,
                commission: 佣金,
                stamp_duty: 印花税,
                transfer_fee: 过户费,
                total: 总成本
            }
        """
        amount = quantity * price

        # 1. 佣金: 双向收取，有最低值
        commission = max(amount * self.commission_rate, self.min_commission)

        # 2. 印花税: 仅卖出收取
        stamp_duty = amount * self.stamp_duty_rate if direction == "SELL" else 0.0

        # 3. 过户费: 双向收取
        transfer_fee = amount * self.transfer_fee_rate

        # 总成本
        total = commission + stamp_duty + transfer_fee

        return {
            "amount": round(amount, 2),
            "commission": round(commission, 2),
            "stamp_duty": round(stamp_duty, 2),
            "transfer_fee": round(transfer_fee, 2),
            "total": round(total, 2),
        }
