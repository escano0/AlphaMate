"""Global state for Phase 1 single-user mode."""

from datetime import date

from app.agents.researcher import ResearcherAgent
from app.agents.risk_manager import RiskManager
from app.services.data import QuoteService
from app.services.trading import TradingSimulator

# Global instances (Phase 1 single-user mode)
simulator = TradingSimulator(initial_capital=100000.0)
quote_service = QuoteService()
researcher = ResearcherAgent()
risk_manager = RiskManager()

# Decision history (in-memory)
decisions: list[dict] = []
decision_counter = 0


def add_decision(decision: dict) -> int:
    """Add a decision to history and return its ID."""
    global decision_counter
    decision_counter += 1
    decision["id"] = decision_counter
    decisions.append(decision)
    return decision_counter


def get_decision(decision_id: int) -> dict | None:
    """Get decision by ID."""
    for decision in decisions:
        if decision.get("id") == decision_id:
            return decision
    return None


def update_decision_status(decision_id: int, status: str) -> bool:
    """Update decision status (approved/rejected)."""
    decision = get_decision(decision_id)
    if decision:
        decision["status"] = status
        return True
    return False


# Helper to set trading date (for testing)
def set_trading_date(d: date) -> None:
    """Set current trading date for simulator."""
    simulator.set_current_date(d)
