"""Trading module tests"""

import pytest
from datetime import date, timedelta

from app.services.trading import (
    TPlusOneTracker,
    CNStockCostCalculator,
    TradingSimulator,
)


# ==================== T+1 Tracker Tests ====================


@pytest.fixture
def tracker():
    return TPlusOneTracker()


class TestTPlusOneTracker:
    """T+1持仓追踪器测试"""

    def test_buy_creates_pending_position(self, tracker):
        """买入创建待交收持仓"""
        today = date(2024, 1, 15)
        tracker.buy("600000.SH", 100, today)

        holding = tracker.get_holding("600000.SH")
        assert holding["total"] == 100
        assert holding["available"] == 0  # 当日买入不可卖
        assert len(holding["pending"]) == 1
        assert holding["pending"][0]["quantity"] == 100

    def test_sell_only_available(self, tracker):
        """只能卖出可卖数量"""
        today = date(2024, 1, 15)
        tracker.buy("600000.SH", 100, today)

        # 当日买入，不能卖出
        assert tracker.sell("600000.SH", 100) is False
        assert tracker.get_total_quantity("600000.SH") == 100

    def test_next_day_makes_available(self, tracker):
        """跨日后持仓变为可卖"""
        day1 = date(2024, 1, 15)
        day2 = date(2024, 1, 16)

        # Day 1: 买入
        tracker.buy("600000.SH", 100, day1)
        assert tracker.get_available_quantity("600000.SH") == 0

        # Day 2: 跨日
        tracker.next_day(day2)
        assert tracker.get_available_quantity("600000.SH") == 100
        assert tracker.get_total_quantity("600000.SH") == 100

        # 现在可以卖出
        assert tracker.sell("600000.SH", 100) is True
        assert tracker.get_total_quantity("600000.SH") == 0

    def test_partial_sell(self, tracker):
        """部分卖出"""
        day1 = date(2024, 1, 15)
        day2 = date(2024, 1, 16)

        tracker.buy("600000.SH", 200, day1)
        tracker.next_day(day2)

        # 卖出一部分
        assert tracker.sell("600000.SH", 100) is True
        assert tracker.get_total_quantity("600000.SH") == 100
        assert tracker.get_available_quantity("600000.SH") == 100

    def test_multiple_buy_same_day(self, tracker):
        """同日多次买入"""
        today = date(2024, 1, 15)
        tracker.buy("600000.SH", 100, today)
        tracker.buy("600000.SH", 200, today)

        holding = tracker.get_holding("600000.SH")
        assert holding["total"] == 300
        assert holding["available"] == 0
        assert len(holding["pending"]) == 2

    def test_multiple_days_buy(self, tracker):
        """多日买入"""
        day1 = date(2024, 1, 15)
        day2 = date(2024, 1, 16)
        day3 = date(2024, 1, 17)

        # Day 1: 买入100
        tracker.buy("600000.SH", 100, day1)

        # Day 2: 买入200
        tracker.next_day(day2)
        assert tracker.get_available_quantity("600000.SH") == 100
        tracker.buy("600000.SH", 200, day2)
        assert tracker.get_available_quantity("600000.SH") == 100

        # Day 3: 全部可卖
        tracker.next_day(day3)
        assert tracker.get_available_quantity("600000.SH") == 300

    def test_clear(self, tracker):
        """清空持仓"""
        today = date(2024, 1, 15)
        tracker.buy("600000.SH", 100, today)
        tracker.buy("000001.SZ", 200, today)

        tracker.clear()
        assert tracker.get_total_quantity("600000.SH") == 0
        assert tracker.get_total_quantity("000001.SZ") == 0


# ==================== Cost Calculator Tests ====================


@pytest.fixture
def calculator():
    return CNStockCostCalculator()


class TestCostCalculator:
    """交易成本计算器测试"""

    def test_buy_cost(self, calculator):
        """买入成本计算"""
        # 100股 * 1800元 = 180000元
        result = calculator.calculate(100, 1800.0, "BUY")

        assert result["amount"] == 180000.0
        # 佣金: 180000 * 0.00025 = 45元
        assert result["commission"] == 45.0
        # 印花税: 买入不收
        assert result["stamp_duty"] == 0.0
        # 过户费: 180000 * 0.00001 = 1.8元
        assert result["transfer_fee"] == 1.8
        # 总成本: 45 + 0 + 1.8 = 46.8
        assert result["total"] == 46.8

    def test_sell_cost(self, calculator):
        """卖出成本计算"""
        # 100股 * 1800元 = 180000元
        result = calculator.calculate(100, 1800.0, "SELL")

        assert result["amount"] == 180000.0
        # 佣金: 180000 * 0.00025 = 45元
        assert result["commission"] == 45.0
        # 印花税: 180000 * 0.0005 = 90元 (仅卖出)
        assert result["stamp_duty"] == 90.0
        # 过户费: 180000 * 0.00001 = 1.8元
        assert result["transfer_fee"] == 1.8
        # 总成本: 45 + 90 + 1.8 = 136.8
        assert result["total"] == 136.8

    def test_min_commission(self, calculator):
        """最低佣金"""
        # 100股 * 10元 = 1000元
        result = calculator.calculate(100, 10.0, "BUY")

        assert result["amount"] == 1000.0
        # 佣金: max(1000 * 0.00025, 5) = 5元 (最低值)
        assert result["commission"] == 5.0

    def test_custom_rates(self):
        """自定义费率"""
        calculator = CNStockCostCalculator(
            commission_rate=0.0001,  # 0.01%
            min_commission=1.0,
            stamp_duty_rate=0.001,  # 0.1%
            transfer_fee_rate=0.00002,  # 0.002%
        )

        result = calculator.calculate(100, 1000.0, "SELL")

        assert result["amount"] == 100000.0
        assert result["commission"] == 10.0  # 100000 * 0.0001
        assert result["stamp_duty"] == 100.0  # 100000 * 0.001
        assert result["transfer_fee"] == 2.0  # 100000 * 0.00002
        assert result["total"] == 112.0


# ==================== Trading Simulator Tests ====================


@pytest.fixture
def simulator():
    return TradingSimulator(initial_capital=100000.0)


class TestTradingSimulator:
    """模拟交易引擎测试"""

    def test_initial_state(self, simulator):
        """初始状态"""
        assert simulator.cash == 100000.0
        assert simulator.total_assets == 100000.0
        assert simulator.total_profit_loss == 0.0
        assert len(simulator.positions) == 0

    def test_buy_order(self, simulator):
        """买入订单"""
        today = date(2024, 1, 15)
        result = simulator.execute_order(
            ticker="600000.SH",
            direction="BUY",
            quantity=100,
            price=18.0,
            trade_date=today,
            name="浦发银行",
        )

        assert result["success"] is True
        assert result["amount"] == 1800.0
        assert result["cost"] > 0  # 有交易成本
        assert simulator.cash < 100000.0

        # 检查持仓
        assert "600000.SH" in simulator.positions
        position = simulator.positions["600000.SH"]
        assert position.quantity == 100
        assert position.available_quantity == 0  # T+1，当日不可卖
        assert position.name == "浦发银行"

    def test_insufficient_funds(self, simulator):
        """资金不足"""
        today = date(2024, 1, 15)
        result = simulator.execute_order(
            ticker="600000.SH",
            direction="BUY",
            quantity=100000,  # 大量买入
            price=100.0,
            trade_date=today,
        )

        assert result["success"] is False
        assert "资金不足" in result["reason"]

    def test_invalid_quantity(self, simulator):
        """数量不是100的倍数"""
        today = date(2024, 1, 15)
        result = simulator.execute_order(
            ticker="600000.SH",
            direction="BUY",
            quantity=150,  # 不是100的倍数
            price=18.0,
            trade_date=today,
        )

        assert result["success"] is False
        assert "100的倍数" in result["reason"]

    def test_sell_t_plus_one(self, simulator):
        """T+1卖出限制"""
        day1 = date(2024, 1, 15)
        day2 = date(2024, 1, 16)

        # Day 1: 买入
        buy_result = simulator.execute_order(
            ticker="600000.SH",
            direction="BUY",
            quantity=100,
            price=18.0,
            trade_date=day1,
        )
        assert buy_result["success"] is True

        # 当日无法卖出
        sell_result = simulator.execute_order(
            ticker="600000.SH",
            direction="SELL",
            quantity=100,
            price=18.5,
            trade_date=day1,
        )
        assert sell_result["success"] is False
        assert "T+1" in sell_result["reason"]

        # Day 2: 可以卖出
        simulator.set_current_date(day2)
        sell_result = simulator.execute_order(
            ticker="600000.SH",
            direction="SELL",
            quantity=100,
            price=18.5,
            trade_date=day2,
        )
        assert sell_result["success"] is True
        assert "pnl" in sell_result  # 有盈亏

    def test_sell_profit(self, simulator):
        """卖出盈利"""
        day1 = date(2024, 1, 15)
        day2 = date(2024, 1, 16)

        # 买入
        simulator.execute_order(
            ticker="600000.SH",
            direction="BUY",
            quantity=100,
            price=18.0,
            trade_date=day1,
        )

        initial_cash = simulator.cash

        # 次日卖出
        simulator.set_current_date(day2)
        sell_result = simulator.execute_order(
            ticker="600000.SH",
            direction="SELL",
            quantity=100,
            price=20.0,  # 盈利
            trade_date=day2,
        )

        assert sell_result["success"] is True
        assert sell_result["pnl"] > 0  # 盈利
        assert simulator.cash > initial_cash  # 现金增加

    def test_multiple_positions(self, simulator):
        """多个持仓"""
        today = date(2024, 1, 15)

        simulator.execute_order(
            ticker="600000.SH", direction="BUY", quantity=100, price=18.0, trade_date=today
        )
        simulator.execute_order(
            ticker="000001.SZ", direction="BUY", quantity=200, price=15.0, trade_date=today
        )

        assert len(simulator.positions) == 2
        summary = simulator.get_portfolio_summary()
        assert len(summary["positions"]) == 2

    def test_update_price(self, simulator):
        """更新价格"""
        today = date(2024, 1, 15)

        simulator.execute_order(
            ticker="600000.SH", direction="BUY", quantity=100, price=18.0, trade_date=today
        )

        # 更新价格
        simulator.update_price("600000.SH", 20.0)

        position = simulator.positions["600000.SH"]
        assert position.current_price == 20.0
        assert position.profit_loss > 0  # 盈利

    def test_portfolio_summary(self, simulator):
        """组合摘要"""
        today = date(2024, 1, 15)

        simulator.execute_order(
            ticker="600000.SH", direction="BUY", quantity=100, price=18.0, trade_date=today
        )
        simulator.update_price("600000.SH", 20.0)

        summary = simulator.get_portfolio_summary()

        assert "cash" in summary
        assert "total_assets" in summary
        assert "total_profit_loss" in summary
        assert "positions" in summary
        assert len(summary["positions"]) == 1

        position = summary["positions"][0]
        assert position["ticker"] == "600000.SH"
        assert position["quantity"] == 100
        assert position["current_price"] == 20.0

    def test_trade_records(self, simulator):
        """交易记录"""
        today = date(2024, 1, 15)

        simulator.execute_order(
            ticker="600000.SH", direction="BUY", quantity=100, price=18.0, trade_date=today
        )

        trades = simulator.get_trades()
        assert len(trades) == 1

        trade = trades[0]
        assert trade["ticker"] == "600000.SH"
        assert trade["direction"] == "BUY"
        assert trade["quantity"] == 100
        assert trade["price"] == 18.0

    def test_average_cost_price(self, simulator):
        """成本价加权平均"""
        day1 = date(2024, 1, 15)
        day2 = date(2024, 1, 16)

        # 第一次买入: 100股 * 18元
        simulator.execute_order(
            ticker="600000.SH", direction="BUY", quantity=100, price=18.0, trade_date=day1
        )

        # 第二次买入: 200股 * 20元
        simulator.set_current_date(day2)
        simulator.execute_order(
            ticker="600000.SH", direction="BUY", quantity=200, price=20.0, trade_date=day2
        )

        position = simulator.positions["600000.SH"]
        # 加权平均成本: (100*18 + cost1 + 200*20 + cost2) / 300
        # 约等于 (1800 + 4000 + costs) / 300
        assert position.quantity == 300
        assert position.cost_price > 18.0
        assert position.cost_price < 20.0

    def test_partial_sell(self, simulator):
        """部分卖出"""
        day1 = date(2024, 1, 15)
        day2 = date(2024, 1, 16)

        # 买入200股
        simulator.execute_order(
            ticker="600000.SH", direction="BUY", quantity=200, price=18.0, trade_date=day1
        )

        # 次日卖出100股
        simulator.set_current_date(day2)
        simulator.execute_order(
            ticker="600000.SH", direction="SELL", quantity=100, price=20.0, trade_date=day2
        )

        position = simulator.positions["600000.SH"]
        assert position.quantity == 100
        assert position.available_quantity == 100

    def test_sell_all_removes_position(self, simulator):
        """卖出全部后移除持仓"""
        day1 = date(2024, 1, 15)
        day2 = date(2024, 1, 16)

        simulator.execute_order(
            ticker="600000.SH", direction="BUY", quantity=100, price=18.0, trade_date=day1
        )

        simulator.set_current_date(day2)
        simulator.execute_order(
            ticker="600000.SH", direction="SELL", quantity=100, price=20.0, trade_date=day2
        )

        assert "600000.SH" not in simulator.positions

    def test_sell_nonexistent_stock(self, simulator):
        """卖出未持有的股票"""
        today = date(2024, 1, 15)

        result = simulator.execute_order(
            ticker="600000.SH", direction="SELL", quantity=100, price=18.0, trade_date=today
        )

        assert result["success"] is False
        assert "未持有" in result["reason"]
