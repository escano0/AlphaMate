"""Portfolio API endpoints."""

from fastapi import APIRouter

from .state import quote_service, simulator

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


@router.get("")
async def get_portfolio():
    """
    Get current portfolio.

    Returns:
        Portfolio summary with cash, positions, and P&L
    """
    portfolio = simulator.get_portfolio_summary()

    # Calculate additional metrics
    position_count = len(portfolio["positions"])

    return {
        "cash": portfolio["cash"],
        "total_assets": portfolio["total_assets"],
        "total_profit_loss": portfolio["total_profit_loss"],
        "total_profit_loss_pct": portfolio["total_profit_loss_pct"],
        "position_count": position_count,
        "positions": portfolio["positions"],
    }


@router.get("/history")
async def get_portfolio_history(days: int = 30):
    """
    Get portfolio history curve.

    Args:
        days: Number of days to look back

    Returns:
        Mock portfolio history data (Phase 1 simplified)

    Note:
        In Phase 1, this returns mock data.
        Phase 2 will implement real historical tracking.
    """
    # Mock data for now
    import datetime

    today = datetime.date.today()
    history = []

    for i in range(days, 0, -1):
        d = today - datetime.timedelta(days=i)
        # Simple mock: oscillating around initial capital
        value = 100000 + (i % 10 - 5) * 1000
        history.append(
            {
                "date": d.isoformat(),
                "total_assets": value,
                "profit_loss": value - 100000,
                "profit_loss_pct": ((value - 100000) / 100000) * 100,
            }
        )

    return {"history": history}
