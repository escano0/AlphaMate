"""Trades API endpoints."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user_optional
from app.models.trade import Trade
from app.models.user import User

from .state import quote_service, risk_manager, simulator

router = APIRouter(prefix="/api/trades", tags=["trades"])


class TradeRequest(BaseModel):
    """Trade request model."""

    ticker: str
    direction: Literal["BUY", "SELL"]
    quantity: int
    price: float


@router.get("")
async def get_trades(
    page: int = 1,
    page_size: int = 50,
    ticker: str = None,
    direction: str = None,
    limit: int = None,  # Backward compatibility
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """
    Get trade history.

    If authenticated, returns user-specific trades from database.
    If not authenticated, falls back to global simulator (Phase 1 compatibility).

    Args:
        page: Page number (starting from 1)
        page_size: Number of items per page
        ticker: Optional ticker to filter
        direction: Optional direction to filter (BUY/SELL)
        limit: Backward compatibility param

    Returns:
        Paginated list of recent trades
    """
    # Use limit for backward compatibility if specified
    if limit is not None:
        page_size = limit
        page = 1

    if current_user:
        # Query user-specific trades from database
        query = select(Trade).where(Trade.user_id == current_user.id)
        if ticker:
            query = query.where(Trade.ticker == ticker)
        if direction:
            query = query.where(Trade.direction == direction)
        query = query.order_by(Trade.created_at.desc())

        result = await db.execute(query)
        db_trades = result.scalars().all()

        # Convert to dict format
        all_trades = []
        for t in db_trades:
            all_trades.append({
                "id": t.id,
                "ticker": t.ticker,
                "direction": t.direction,
                "quantity": t.quantity,
                "price": t.price,
                "amount": t.amount,
                "commission": t.commission,
                "stamp_duty": t.stamp_duty,
                "total_cost": t.total_cost,
                "trade_date": t.trade_date.isoformat() if t.trade_date else None,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            })

        # Pagination
        total = len(all_trades)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = all_trades[start:end]

        return {
            "trades": paginated,
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    else:
        # Fallback to global simulator (Phase 1 compatibility)
        all_trades = simulator.get_trades(limit=0)  # Get all trades

        # Apply filters
        filtered = all_trades
        if ticker:
            filtered = [t for t in filtered if t.get("ticker") == ticker]
        if direction:
            filtered = [t for t in filtered if t.get("direction") == direction]

        # Pagination
        total = len(filtered)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = filtered[start:end]

        return {
            "trades": paginated,
            "total": total,
            "page": page,
            "page_size": page_size,
        }


@router.get("/{trade_id}")
async def get_trade(
    trade_id: int,
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """
    Get single trade details.

    Args:
        trade_id: Trade ID

    Returns:
        Trade details
    """
    if current_user:
        # Query from database with user check
        result = await db.execute(
            select(Trade).where(
                Trade.id == trade_id,
                Trade.user_id == current_user.id
            )
        )
        trade = result.scalar_one_or_none()

        if trade is None:
            raise HTTPException(status_code=404, detail=f"Trade {trade_id} not found")

        return {
            "id": trade.id,
            "ticker": trade.ticker,
            "direction": trade.direction,
            "quantity": trade.quantity,
            "price": trade.price,
            "amount": trade.amount,
            "commission": trade.commission,
            "stamp_duty": trade.stamp_duty,
            "total_cost": trade.total_cost,
            "trade_date": trade.trade_date.isoformat() if trade.trade_date else None,
            "created_at": trade.created_at.isoformat() if trade.created_at else None,
        }
    else:
        # Fallback to simulator
        trades = simulator.get_trades(limit=0)  # Get all trades
        for trade in trades:
            if trade["id"] == trade_id:
                return trade

        raise HTTPException(status_code=404, detail=f"Trade {trade_id} not found")


@router.post("")
async def create_trade(
    request: TradeRequest,
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a manual trade.

    If authenticated, creates trade in database for the user.
    If not authenticated, falls back to global simulator (Phase 1 compatibility).

    Args:
        request: Trade request

    Returns:
        Trade execution result

    Process:
        1. Risk control check
        2. Execute trade
        3. Return result
    """
    # Get current portfolio for risk check
    portfolio = simulator.get_portfolio_summary()
    portfolio["positions"] = {
        pos["ticker"]: pos for pos in portfolio["positions"]
    }
    portfolio["initial_capital"] = simulator.initial_capital

    # Build proposal
    proposal = {
        "ticker": request.ticker,
        "action": request.direction,
        "quantity": request.quantity,
        "price": request.price,
    }

    # Risk control check
    review_result = risk_manager.review(proposal, portfolio)

    if review_result["decision"] != "APPROVED":
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Risk control rejected",
                "reason": review_result["reason"],
            },
        )

    # Execute trade
    result = simulator.execute_order(
        ticker=request.ticker,
        direction=request.direction,
        quantity=request.quantity,
        price=request.price,
        trade_date=date.today(),
        name="",  # Could fetch from quote service
    )

    if not result["success"]:
        raise HTTPException(
            status_code=400,
            detail={"error": "Trade execution failed", "reason": result["reason"]},
        )

    # If authenticated, also persist to database
    if current_user:
        # Calculate trade details
        amount = request.quantity * request.price
        commission = max(amount * 0.00025, 5.0)  # 0.025%, min 5
        stamp_duty = amount * 0.0005 if request.direction == "SELL" else 0  # 0.05% sell only
        total_cost = commission + stamp_duty

        db_trade = Trade(
            user_id=current_user.id,
            market_id="A",  # Default to A-share market
            ticker=request.ticker,
            direction=request.direction,
            quantity=request.quantity,
            price=request.price,
            amount=amount,
            commission=commission,
            stamp_duty=stamp_duty,
            total_cost=total_cost,
            trade_date=date.today(),
        )
        db.add(db_trade)
        await db.commit()
        await db.refresh(db_trade)

    return {
        "success": True,
        "trade_id": result["trade_id"],
        "ticker": request.ticker,
        "direction": request.direction,
        "quantity": request.quantity,
        "price": request.price,
        "amount": result["amount"],
        "cost": result["cost"],
        "cash_after": result["cash_after"],
        "pnl": result.get("pnl"),
    }
