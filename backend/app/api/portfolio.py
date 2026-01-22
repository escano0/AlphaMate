"""Portfolio API endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user_optional
from app.models.position import Position
from app.models.user import User

from .state import quote_service, simulator

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


@router.get("")
async def get_portfolio(
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """
    Get current portfolio.

    If authenticated, returns user-specific portfolio from database.
    If not authenticated, falls back to global simulator (Phase 1 compatibility).

    Returns:
        Portfolio summary with cash, positions, and P&L
        Format matches frontend PortfolioResponse interface
    """
    if current_user:
        # Query user-specific positions from database
        result = await db.execute(
            select(Position).where(Position.user_id == current_user.id)
        )
        db_positions = result.scalars().all()

        # Calculate portfolio from user data
        positions = []
        positions_value = 0.0

        for pos in db_positions:
            # Get current price from quote service
            try:
                quote = await quote_service.get_quote(pos.ticker)
                current_price = quote.get("price", pos.cost_price) if quote else pos.cost_price
            except Exception:
                current_price = pos.cost_price

            market_value = pos.quantity * current_price
            cost_amount = pos.quantity * pos.cost_price
            profit_loss = market_value - cost_amount
            profit_loss_pct = (profit_loss / cost_amount * 100) if cost_amount > 0 else 0

            positions_value += market_value
            positions.append({
                "ticker": pos.ticker,
                "name": pos.name or "",
                "quantity": pos.quantity,
                "available_quantity": pos.available_quantity,
                "cost_price": pos.cost_price,
                "current_price": current_price,
                "cost_amount": cost_amount,
                "market_value": market_value,
                "profit_loss": profit_loss,
                "profit_loss_pct": profit_loss_pct,
            })

        total_assets = current_user.cash + positions_value
        total_profit_loss = total_assets - current_user.initial_capital
        total_profit_loss_pct = (total_profit_loss / current_user.initial_capital * 100) if current_user.initial_capital > 0 else 0

        summary = {
            "total_value": total_assets,
            "cash": current_user.cash,
            "positions_value": positions_value,
            "total_profit_loss": total_profit_loss,
            "total_profit_loss_pct": total_profit_loss_pct,
            "today_profit_loss": total_profit_loss,  # Simplified for now
            "today_profit_loss_pct": total_profit_loss_pct,
            "position_count": len(positions),
        }

        # Add weight to each position
        for pos in positions:
            if total_assets > 0:
                pos["weight"] = (pos.get("market_value", 0) / total_assets) * 100
            else:
                pos["weight"] = 0

        return {
            "summary": summary,
            "positions": positions,
        }
    else:
        # Fallback to global simulator (Phase 1 compatibility)
        portfolio = simulator.get_portfolio_summary()

        # Calculate additional metrics
        position_count = len(portfolio["positions"])
        positions_value = portfolio["total_assets"] - portfolio["cash"]

        # Build summary object matching frontend interface
        summary = {
            "total_value": portfolio["total_assets"],
            "cash": portfolio["cash"],
            "positions_value": positions_value,
            "total_profit_loss": portfolio["total_profit_loss"],
            "total_profit_loss_pct": portfolio["total_profit_loss_pct"],
            "today_profit_loss": portfolio.get("today_profit_loss", portfolio["total_profit_loss"]),
            "today_profit_loss_pct": portfolio.get("today_profit_loss_pct", portfolio["total_profit_loss_pct"]),
            "position_count": position_count,
        }

        # Add weight to each position
        positions = []
        for pos in portfolio["positions"]:
            pos_with_weight = {**pos}
            if portfolio["total_assets"] > 0:
                pos_with_weight["weight"] = (pos.get("market_value", 0) / portfolio["total_assets"]) * 100
            else:
                pos_with_weight["weight"] = 0
            positions.append(pos_with_weight)

        return {
            "summary": summary,
            "positions": positions,
        }


@router.get("/history")
async def get_portfolio_history(
    days: int = 30,
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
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
    import datetime

    today = datetime.date.today()
    history = []

    # Use user's initial capital if authenticated, otherwise default
    initial_capital = current_user.initial_capital if current_user else 100000.0

    for i in range(days, 0, -1):
        d = today - datetime.timedelta(days=i)
        # Simple mock: oscillating around initial capital
        value = initial_capital + (i % 10 - 5) * 1000
        history.append(
            {
                "date": d.isoformat(),
                "total_assets": value,
                "profit_loss": value - initial_capital,
                "profit_loss_pct": ((value - initial_capital) / initial_capital) * 100,
            }
        )

    return {"history": history}
