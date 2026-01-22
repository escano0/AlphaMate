"""Trades API endpoints."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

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
):
    """
    Get trade history.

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
async def get_trade(trade_id: int):
    """
    Get single trade details.

    Args:
        trade_id: Trade ID

    Returns:
        Trade details
    """
    trades = simulator.get_trades(limit=0)  # Get all trades
    for trade in trades:
        if trade["id"] == trade_id:
            return trade

    raise HTTPException(status_code=404, detail=f"Trade {trade_id} not found")


@router.post("")
async def create_trade(request: TradeRequest):
    """
    Create a manual trade.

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
