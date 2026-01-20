"""
Tests for Decision Agents
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.agents.researcher import ResearcherAgent
from app.agents.risk_manager import RiskManager


class TestResearcherAgent:
    """Test ResearcherAgent"""

    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLM client for testing"""
        client = MagicMock()
        client.chat = MagicMock()
        client.chat.completions = MagicMock()
        client.chat.completions.create = AsyncMock(
            return_value=MagicMock(
                choices=[
                    MagicMock(
                        message=MagicMock(
                            content='{"action": "BUY", "confidence": 0.75, "reasoning": ["test reason"], "analysis": {}}'
                        )
                    )
                ]
            )
        )
        return client

    @pytest.fixture
    def agent(self, mock_llm_client):
        """Create agent with mock client"""
        return ResearcherAgent(llm_client=mock_llm_client)

    @pytest.mark.asyncio
    async def test_analyze_returns_decision(self, agent):
        """Test that analyze returns valid decision"""
        context = {
            "ticker": "600519",
            "market_data": {"price": 1800.0, "change_pct": 2.5},
        }
        decision = await agent.analyze(context)

        assert decision["ticker"] == "600519"
        assert decision["action"] in ["BUY", "SELL", "HOLD"]
        assert 0 <= decision["confidence"] <= 1
        assert isinstance(decision["reasoning"], list)
        assert len(decision["reasoning"]) > 0
        assert isinstance(decision["analysis"], dict)
        assert "is_fallback" in decision

    @pytest.mark.asyncio
    async def test_analyze_with_full_context(self, agent):
        """Test analyze with all optional context"""
        context = {
            "ticker": "000001",
            "market_data": {
                "price": 10.5,
                "change_pct": -1.2,
                "volume": 1000000,
                "turnover": 10500000,
            },
            "news_summary": "Positive earnings report",
            "position_context": "Currently holding 1000 shares",
        }
        decision = await agent.analyze(context)

        assert decision["action"] in ["BUY", "SELL", "HOLD"]
        assert decision["is_fallback"] is False

    @pytest.mark.asyncio
    async def test_fallback_on_api_error(self, agent, mock_llm_client):
        """Test fallback decision on LLM API error"""
        mock_llm_client.chat.completions.create = AsyncMock(
            side_effect=Exception("API Error")
        )

        context = {"ticker": "600519", "market_data": {}}
        decision = await agent.analyze(context)

        assert decision["action"] == "HOLD"
        assert decision["confidence"] == 0.0
        assert decision["is_fallback"] is True
        assert "API Error" in decision["reasoning"][0]

    @pytest.mark.asyncio
    async def test_fallback_on_invalid_json(self, agent, mock_llm_client):
        """Test fallback on invalid JSON response"""
        mock_llm_client.chat.completions.create = AsyncMock(
            return_value=MagicMock(
                choices=[MagicMock(message=MagicMock(content="invalid json"))]
            )
        )

        context = {"ticker": "600519", "market_data": {}}
        decision = await agent.analyze(context)

        assert decision["action"] == "HOLD"
        assert decision["confidence"] == 0.0
        assert decision["is_fallback"] is True

    @pytest.mark.asyncio
    async def test_parse_json_in_markdown(self, agent, mock_llm_client):
        """Test parsing JSON from markdown code block"""
        mock_llm_client.chat.completions.create = AsyncMock(
            return_value=MagicMock(
                choices=[
                    MagicMock(
                        message=MagicMock(
                            content='```json\n{"action": "SELL", "confidence": 0.6, "reasoning": ["test"], "analysis": {}}\n```'
                        )
                    )
                ]
            )
        )

        context = {"ticker": "600519", "market_data": {}}
        decision = await agent.analyze(context)

        assert decision["action"] == "SELL"
        assert decision["confidence"] == 0.6
        assert decision["is_fallback"] is False

    @pytest.mark.asyncio
    async def test_missing_ticker_returns_fallback(self, agent):
        """Test that missing ticker returns fallback"""
        context = {"market_data": {"price": 100}}
        decision = await agent.analyze(context)

        assert decision["action"] == "HOLD"
        assert decision["is_fallback"] is True


class TestRiskManager:
    """Test RiskManager"""

    @pytest.fixture
    def risk_manager(self):
        """Create risk manager with default config"""
        return RiskManager()

    @pytest.fixture
    def portfolio(self):
        """Sample portfolio"""
        return {
            "cash": 150000.0,
            "total_assets": 200000.0,
            "initial_capital": 200000.0,
            "positions": {
                "600519": {
                    "quantity": 100,
                    "available_quantity": 50,  # 50 shares locked (T+1)
                    "current_price": 500.0,
                    "market_value": 50000.0,  # 25% position
                },
            },
        }

    def test_approve_valid_buy_proposal(self, risk_manager, portfolio):
        """Test approval of valid buy proposal"""
        proposal = {
            "ticker": "000001",
            "action": "BUY",
            "quantity": 100,
            "price": 10.0,  # 1000 total, well under all limits
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "APPROVED"

    def test_reject_buy_insufficient_funds(self, risk_manager, portfolio):
        """Test rejection when insufficient cash"""
        proposal = {
            "ticker": "000001",
            "action": "BUY",
            "quantity": 10000,
            "price": 100.0,  # Need 1M, only have 100k
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Insufficient funds" in result["reason"]

    def test_reject_buy_single_trade_limit(self, risk_manager, portfolio):
        """Test rejection when single trade exceeds 5% limit"""
        proposal = {
            "ticker": "000001",
            "action": "BUY",
            "quantity": 1200,
            "price": 10.0,  # 12k is 6% of 200k total assets
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Single trade exceeds" in result["reason"]

    def test_reject_buy_single_position_limit(self, risk_manager):
        """Test rejection when single position exceeds 30% limit"""
        # Total assets = 200k, 30% = 60k, 5% single trade = 10k
        # Current position = 56k (28%), buy 10k (5%) = 66k > 60k (exceeds 30%)
        portfolio = {
            "cash": 144000.0,
            "total_assets": 200000.0,
            "initial_capital": 200000.0,
            "positions": {
                "600519": {
                    "quantity": 100,
                    "available_quantity": 50,
                    "current_price": 560.0,
                    "market_value": 56000.0,  # 28% position
                },
            },
        }
        proposal = {
            "ticker": "600519",
            "action": "BUY",
            "quantity": 20,
            "price": 500.0,  # 10k = 5% of total assets, new position = 66k > 60k
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Single position exceeds" in result["reason"]

    def test_reject_buy_total_position_limit(self, risk_manager):
        """Test rejection when total position exceeds 90% limit"""
        # Total assets = 100k, 90% limit = 90k
        # Current position = 87k, buy 4.5k = 91.5k > 90k
        # 4.5k is 4.5% < 5% (passes single trade limit)
        # New position for 000001 = 4.5k which is 4.5% < 30% (passes single position limit)
        portfolio = {
            "cash": 13000.0,  # Have enough cash
            "total_assets": 100000.0,
            "initial_capital": 100000.0,
            "positions": {
                "600519": {
                    "quantity": 100,
                    "available_quantity": 100,
                    "current_price": 870.0,
                    "market_value": 87000.0,
                },
            },
        }
        proposal = {
            "ticker": "000001",
            "action": "BUY",
            "quantity": 450,
            "price": 10.0,  # 4500 = 4.5% of 100k
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Total position exceeds" in result["reason"]

    def test_reject_daily_drawdown(self, risk_manager):
        """Test rejection when daily drawdown >= 2%"""
        portfolio = {
            "cash": 100000.0,
            "total_assets": 195000.0,  # Lost 5k = 2.5% drawdown
            "initial_capital": 200000.0,
            "positions": {},
        }
        proposal = {
            "ticker": "000001",
            "action": "BUY",
            "quantity": 100,
            "price": 10.0,
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Daily drawdown" in result["reason"]

    def test_approve_valid_sell_proposal(self, risk_manager, portfolio):
        """Test approval of valid sell proposal"""
        proposal = {
            "ticker": "600519",
            "action": "SELL",
            "quantity": 50,  # Have 50 available
            "price": 1800.0,
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "APPROVED"

    def test_reject_sell_no_position(self, risk_manager, portfolio):
        """Test rejection when no position to sell"""
        proposal = {
            "ticker": "000001",
            "action": "SELL",
            "quantity": 100,
            "price": 10.0,
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "No position" in result["reason"]

    def test_reject_sell_insufficient_available(self, risk_manager, portfolio):
        """Test rejection when insufficient available quantity (T+1)"""
        proposal = {
            "ticker": "600519",
            "action": "SELL",
            "quantity": 100,  # Have 100 total but only 50 available
            "price": 1800.0,
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Insufficient available quantity" in result["reason"]
        assert "T+1" in result["reason"]

    def test_approve_hold_action(self, risk_manager, portfolio):
        """Test that HOLD is always approved"""
        proposal = {
            "ticker": "600519",
            "action": "HOLD",
            "quantity": 0,
            "price": 0,
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "APPROVED"

    def test_reject_invalid_action(self, risk_manager, portfolio):
        """Test rejection of invalid action"""
        proposal = {
            "ticker": "600519",
            "action": "INVALID",
            "quantity": 100,
            "price": 10.0,
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Unknown action" in result["reason"]

    def test_reject_invalid_quantity(self, risk_manager, portfolio):
        """Test rejection of invalid quantity"""
        proposal = {
            "ticker": "000001",
            "action": "BUY",
            "quantity": 0,
            "price": 10.0,
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Invalid quantity" in result["reason"]

    def test_reject_invalid_price(self, risk_manager, portfolio):
        """Test rejection of invalid price"""
        proposal = {
            "ticker": "000001",
            "action": "BUY",
            "quantity": 100,
            "price": 0,
        }
        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "Invalid quantity or price" in result["reason"]
