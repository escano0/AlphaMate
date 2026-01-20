"""Tests for AlphaMate database models."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Market,
    Position,
    Trade,
    TradeDirection,
    TradeStatus,
    Decision,
    DecisionAction,
    RiskDecision,
    TriggerType,
    TradingMode,
)


class TestMarket:
    """Tests for Market model."""

    @pytest.mark.asyncio
    async def test_create_market(self, db_session: AsyncSession):
        """Test creating a market with basic fields."""
        # Create market
        market = Market(
            id="CN_SH",
            name="Shanghai Stock Exchange",
            currency="CNY",
            settlement="T+1",
            has_price_limit=True,
            price_limit_pct=10.0,
            min_lot_size=100,
            stamp_duty_rate=0.0005,
            commission_rate=0.00025,
            data_source="akshare",
        )

        db_session.add(market)
        await db_session.commit()
        await db_session.refresh(market)

        # Verify fields
        assert market.id == "CN_SH"
        assert market.name == "Shanghai Stock Exchange"
        assert market.currency == "CNY"
        assert market.settlement == "T+1"
        assert market.has_price_limit is True
        assert market.price_limit_pct == 10.0
        assert market.min_lot_size == 100
        assert market.stamp_duty_rate == 0.0005
        assert market.commission_rate == 0.00025
        assert market.data_source == "akshare"
        assert market.created_at is not None
        assert market.updated_at is not None


class TestPosition:
    """Tests for Position model."""

    @pytest.mark.asyncio
    async def test_create_position(self, db_session: AsyncSession):
        """Test creating a position and verify property calculations."""
        # Create market first (FK constraint)
        market = Market(
            id="CN_SZ",
            name="Shenzhen Stock Exchange",
            currency="CNY",
        )
        db_session.add(market)
        await db_session.commit()

        # Create position
        position = Position(
            market_id="CN_SZ",
            ticker="000001",
            name="Ping An Bank",
            quantity=1000,
            available_quantity=500,
            cost_price=15.50,
            current_price=16.80,
        )

        db_session.add(position)
        await db_session.commit()
        await db_session.refresh(position)

        # Verify basic fields
        assert position.market_id == "CN_SZ"
        assert position.ticker == "000001"
        assert position.name == "Ping An Bank"
        assert position.quantity == 1000
        assert position.available_quantity == 500
        assert position.cost_price == 15.50
        assert position.current_price == 16.80

        # Verify calculated properties
        assert position.cost_amount == 15500.0  # 1000 * 15.50
        assert position.market_value == 16800.0  # 1000 * 16.80
        assert position.profit_loss == 1300.0  # 16800 - 15500
        assert abs(position.profit_loss_pct - 8.387) < 0.01  # (1300 / 15500) * 100

    @pytest.mark.asyncio
    async def test_position_profit_loss_pct_zero_cost(self, db_session: AsyncSession):
        """Test profit_loss_pct property when cost is zero (division by zero)."""
        # Create market first
        market = Market(id="CN_TEST", name="Test Market", currency="CNY")
        db_session.add(market)
        await db_session.commit()

        # Create position with zero cost
        position = Position(
            market_id="CN_TEST",
            ticker="000000",
            quantity=0,
            cost_price=0.0,
            current_price=10.0,
        )

        db_session.add(position)
        await db_session.commit()

        # Should return 0.0 instead of raising error
        assert position.profit_loss_pct == 0.0


class TestTrade:
    """Tests for Trade model."""

    @pytest.mark.asyncio
    async def test_create_trade(self, db_session: AsyncSession):
        """Test creating a trade and verify property calculations."""
        # Create market first
        market = Market(id="CN_SH_TRADE", name="Shanghai", currency="CNY")
        db_session.add(market)
        await db_session.commit()

        # Create trade
        trade = Trade(
            market_id="CN_SH_TRADE",
            ticker="600000",
            direction=TradeDirection.BUY,
            quantity=500,
            price=20.50,
            filled_quantity=500,
            filled_price=20.52,
            commission=25.65,
            stamp_duty=0.0,  # No stamp duty on buy
            other_fees=1.0,
            status=TradeStatus.FILLED,
        )

        db_session.add(trade)
        await db_session.commit()
        await db_session.refresh(trade)

        # Verify fields
        assert trade.market_id == "CN_SH_TRADE"
        assert trade.ticker == "600000"
        assert trade.direction == TradeDirection.BUY
        assert trade.quantity == 500
        assert trade.price == 20.50
        assert trade.filled_quantity == 500
        assert trade.filled_price == 20.52
        assert trade.commission == 25.65
        assert trade.stamp_duty == 0.0
        assert trade.other_fees == 1.0
        assert trade.status == TradeStatus.FILLED

        # Verify calculated properties
        assert trade.amount == 10250.0  # 500 * 20.50
        assert trade.total_fees == 26.65  # 25.65 + 0.0 + 1.0


class TestDecision:
    """Tests for Decision model."""

    @pytest.mark.asyncio
    async def test_create_decision(self, db_session: AsyncSession):
        """Test creating a decision with JSON reasoning field."""
        # Create market first
        market = Market(id="CN_SZ_DEC", name="Shenzhen", currency="CNY")
        db_session.add(market)
        await db_session.commit()

        # Create decision with JSON data
        reasoning_data = {
            "technical_signals": ["MACD golden cross", "Volume surge"],
            "fundamental_score": 8.5,
            "market_sentiment": "bullish",
        }

        proposal_data = {
            "action": "BUY",
            "quantity": 1000,
            "target_price": 18.50,
            "stop_loss": 16.80,
        }

        decision = Decision(
            market_id="CN_SZ_DEC",
            ticker="000001",
            action=DecisionAction.BUY,
            confidence=0.85,
            reasoning=reasoning_data,
            proposal=proposal_data,
            risk_decision=RiskDecision.APPROVED,
            risk_comment="Risk within acceptable range",
            trigger_type=TriggerType.EVENT,
            trigger_event="Volume surge detected: +150% above average",
            mode=TradingMode.MANUAL,
        )

        db_session.add(decision)
        await db_session.commit()
        await db_session.refresh(decision)

        # Verify fields
        assert decision.market_id == "CN_SZ_DEC"
        assert decision.ticker == "000001"
        assert decision.action == DecisionAction.BUY
        assert decision.confidence == 0.85
        assert decision.risk_decision == RiskDecision.APPROVED
        assert decision.risk_comment == "Risk within acceptable range"
        assert decision.trigger_type == TriggerType.EVENT
        assert "Volume surge" in decision.trigger_event
        assert decision.mode == TradingMode.MANUAL

        # Verify JSON fields
        assert decision.reasoning is not None
        assert decision.reasoning["fundamental_score"] == 8.5
        assert "MACD golden cross" in decision.reasoning["technical_signals"]

        assert decision.proposal is not None
        assert decision.proposal["action"] == "BUY"
        assert decision.proposal["quantity"] == 1000
        assert decision.proposal["target_price"] == 18.50

    @pytest.mark.asyncio
    async def test_decision_enums(self, db_session: AsyncSession):
        """Test decision with various enum values."""
        # Create market
        market = Market(id="CN_TEST_ENUM", name="Test", currency="CNY")
        db_session.add(market)
        await db_session.commit()

        # Test HOLD action
        decision_hold = Decision(
            market_id="CN_TEST_ENUM",
            ticker="000002",
            action=DecisionAction.HOLD,
            confidence=0.60,
            risk_decision=RiskDecision.PENDING,
            trigger_type=TriggerType.SCHEDULED,
            mode=TradingMode.AUTO,
        )
        db_session.add(decision_hold)

        # Test SELL action with REJECTED risk
        decision_sell = Decision(
            market_id="CN_TEST_ENUM",
            ticker="000003",
            action=DecisionAction.SELL,
            confidence=0.75,
            risk_decision=RiskDecision.REJECTED,
            trigger_type=TriggerType.MANUAL,
            mode=TradingMode.MANUAL,
        )
        db_session.add(decision_sell)

        await db_session.commit()

        # Verify
        await db_session.refresh(decision_hold)
        await db_session.refresh(decision_sell)

        assert decision_hold.action == DecisionAction.HOLD
        assert decision_hold.risk_decision == RiskDecision.PENDING
        assert decision_hold.trigger_type == TriggerType.SCHEDULED
        assert decision_hold.mode == TradingMode.AUTO

        assert decision_sell.action == DecisionAction.SELL
        assert decision_sell.risk_decision == RiskDecision.REJECTED
        assert decision_sell.trigger_type == TriggerType.MANUAL
