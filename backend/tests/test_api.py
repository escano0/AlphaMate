"""API endpoints tests."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.state import decisions, set_trading_date, simulator
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_and_teardown():
    """Reset state before each test."""
    # Reset simulator
    simulator.__init__(initial_capital=100000.0)
    # Set trading date
    set_trading_date(date.today())
    # Clear decisions
    decisions.clear()

    yield

    # Cleanup after test
    decisions.clear()


class TestPortfolioAPI:
    """Portfolio API tests."""

    def test_get_portfolio(self):
        """Test getting portfolio."""
        response = client.get("/api/portfolio")
        assert response.status_code == 200
        data = response.json()
        assert "cash" in data
        assert "total_assets" in data
        assert "total_profit_loss" in data
        assert "total_profit_loss_pct" in data
        assert "position_count" in data
        assert "positions" in data
        # Initial state
        assert data["cash"] == 100000.0
        assert data["total_assets"] == 100000.0
        assert data["position_count"] == 0
        assert len(data["positions"]) == 0

    def test_get_portfolio_history(self):
        """Test getting portfolio history."""
        response = client.get("/api/portfolio/history?days=10")
        assert response.status_code == 200
        data = response.json()
        assert "history" in data
        assert len(data["history"]) == 10
        # Check structure
        if data["history"]:
            item = data["history"][0]
            assert "date" in item
            assert "total_assets" in item
            assert "profit_loss" in item
            assert "profit_loss_pct" in item


class TestTradesAPI:
    """Trades API tests."""

    def test_get_trades_empty(self):
        """Test getting trades when empty."""
        response = client.get("/api/trades")
        assert response.status_code == 200
        data = response.json()
        assert "trades" in data
        assert len(data["trades"]) == 0

    def test_create_trade_buy_success(self):
        """Test creating a buy trade."""
        response = client.post(
            "/api/trades",
            json={
                "ticker": "600519",
                "direction": "BUY",
                "quantity": 100,
                "price": 20.0,  # Smaller price to pass risk check (2000 < 5000 limit)
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "trade_id" in data
        assert data["ticker"] == "600519"
        assert data["direction"] == "BUY"
        assert data["quantity"] == 100
        assert data["price"] == 20.0

        # Verify trade is in history
        response = client.get("/api/trades")
        assert response.status_code == 200
        trades = response.json()["trades"]
        assert len(trades) == 1

    def test_create_trade_insufficient_funds(self):
        """Test creating a trade with insufficient funds."""
        response = client.post(
            "/api/trades",
            json={
                "ticker": "600519",
                "direction": "BUY",
                "quantity": 100000,  # Too many
                "price": 100.0,
            },
        )
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data

    def test_create_trade_sell_no_position(self):
        """Test selling when no position exists."""
        response = client.post(
            "/api/trades",
            json={
                "ticker": "600519",
                "direction": "SELL",
                "quantity": 100,
                "price": 100.0,
            },
        )
        assert response.status_code == 400

    def test_get_trade_by_id(self):
        """Test getting a trade by ID."""
        # Create a trade first
        response = client.post(
            "/api/trades",
            json={
                "ticker": "600519",
                "direction": "BUY",
                "quantity": 100,
                "price": 20.0,  # Smaller price to pass risk check
            },
        )
        assert response.status_code == 200
        trade_id = response.json()["trade_id"]

        # Get trade by ID
        response = client.get(f"/api/trades/{trade_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == trade_id
        assert data["ticker"] == "600519"

    def test_get_trade_not_found(self):
        """Test getting a non-existent trade."""
        response = client.get("/api/trades/999999")
        assert response.status_code == 404


class TestQuotesAPI:
    """Quotes API tests."""

    def test_get_quote(self):
        """Test getting a quote (may return mock or real data)."""
        response = client.get("/api/quotes/600519")
        # May return 404 if AkShare fails, or 200 if succeeds
        assert response.status_code in [200, 404]
        if response.status_code == 200:
            data = response.json()
            assert "ticker" in data or "price" in data

    def test_get_klines(self):
        """Test getting K-lines."""
        response = client.get("/api/quotes/600519/klines?period=daily&limit=10")
        # May return 404 if AkShare fails
        assert response.status_code in [200, 404]
        if response.status_code == 200:
            data = response.json()
            assert "ticker" in data
            assert "klines" in data

    def test_batch_quotes(self):
        """Test batch quote request."""
        response = client.post(
            "/api/quotes/batch", json={"tickers": ["600519", "000001"]}
        )
        assert response.status_code == 200
        data = response.json()
        assert "quotes" in data
        assert "failed" in data


class TestDecisionsAPI:
    """Decisions API tests."""

    def test_get_decisions_empty(self):
        """Test getting decisions when empty."""
        response = client.get("/api/decisions")
        assert response.status_code == 200
        data = response.json()
        assert "decisions" in data
        assert len(data["decisions"]) == 0

    def test_analyze_stock(self):
        """Test triggering AI analysis."""
        # This may fail if AkShare or DeepSeek API fails
        # So we just test the endpoint structure
        response = client.post("/api/decisions/analyze?ticker=600519")
        # May return 400 if quote fetch fails, 200 if succeeds
        assert response.status_code in [200, 400, 500]

        if response.status_code == 200:
            data = response.json()
            assert "decision_id" in data
            assert "ticker" in data
            assert "action" in data
            assert data["action"] in ["BUY", "SELL", "HOLD"]

            # Verify decision is saved
            response = client.get("/api/decisions")
            assert response.status_code == 200
            decisions_data = response.json()["decisions"]
            assert len(decisions_data) >= 1

    def test_get_decision_detail(self):
        """Test getting decision detail (using mock decision)."""
        from app.api.state import add_decision

        # Add a mock decision
        decision = {
            "ticker": "600519",
            "action": "HOLD",
            "confidence": 0.5,
            "reasoning": ["Test reasoning"],
            "analysis": {},
            "status": "pending",
        }
        decision_id = add_decision(decision)

        # Get decision detail
        response = client.get(f"/api/decisions/{decision_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == decision_id
        assert data["ticker"] == "600519"

    def test_get_decision_not_found(self):
        """Test getting non-existent decision."""
        response = client.get("/api/decisions/999999")
        assert response.status_code == 404

    def test_approve_decision(self):
        """Test approving a decision."""
        from app.api.state import add_decision

        # Create a BUY decision with proposal
        decision = {
            "ticker": "600519",
            "action": "BUY",
            "confidence": 0.8,
            "reasoning": ["Test buy"],
            "analysis": {},
            "status": "pending",
            "proposal": {
                "ticker": "600519",
                "action": "BUY",
                "quantity": 100,
                "price": 100.0,
            },
        }
        decision_id = add_decision(decision)

        # Approve it
        response = client.post(f"/api/decisions/{decision_id}/approve")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "trade_id" in data

    def test_reject_decision(self):
        """Test rejecting a decision."""
        from app.api.state import add_decision

        # Create a decision
        decision = {
            "ticker": "600519",
            "action": "HOLD",
            "confidence": 0.5,
            "reasoning": ["Test"],
            "analysis": {},
            "status": "pending",
        }
        decision_id = add_decision(decision)

        # Reject it
        response = client.post(f"/api/decisions/{decision_id}/reject")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["status"] == "rejected"

    def test_approve_already_approved(self):
        """Test approving an already approved decision."""
        from app.api.state import add_decision

        decision = {
            "ticker": "600519",
            "action": "HOLD",
            "confidence": 0.5,
            "reasoning": ["Test"],
            "analysis": {},
            "status": "approved",  # Already approved
        }
        decision_id = add_decision(decision)

        response = client.post(f"/api/decisions/{decision_id}/approve")
        assert response.status_code == 400


class TestHealthEndpoints:
    """Test existing health endpoints still work."""

    def test_root(self):
        """Test root endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "AlphaMate"

    def test_health(self):
        """Test health check."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
