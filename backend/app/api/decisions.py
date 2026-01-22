"""Decisions API endpoints."""

from datetime import date, datetime

from fastapi import APIRouter, HTTPException

from .state import (
    add_decision,
    decisions,
    get_decision,
    quote_service,
    researcher,
    risk_manager,
    simulator,
    update_decision_status,
)

router = APIRouter(prefix="/api/decisions", tags=["decisions"])


@router.get("")
async def get_decisions(
    page: int = 1,
    page_size: int = 50,
    status: str = None,
    action: str = None,
    limit: int = None,  # Backward compatibility
):
    """
    Get AI decision history.

    Args:
        page: Page number (starting from 1)
        page_size: Number of items per page
        status: Optional status filter (pending/approved/rejected)
        action: Optional action filter (BUY/SELL/HOLD)
        limit: Backward compatibility param

    Returns:
        Paginated list of recent decisions
    """
    # Use limit for backward compatibility if specified
    if limit is not None:
        page_size = limit
        page = 1

    all_decisions = list(reversed(decisions))

    # Apply filters
    filtered = all_decisions
    if status:
        filtered = [d for d in filtered if d.get("status") == status]
    if action:
        filtered = [d for d in filtered if d.get("action") == action]

    # Pagination
    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size
    paginated = filtered[start:end]

    return {
        "decisions": paginated,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{decision_id}")
async def get_decision_detail(decision_id: int):
    """
    Get decision details including reasoning chain.

    Args:
        decision_id: Decision ID

    Returns:
        Full decision details
    """
    decision = get_decision(decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail=f"Decision {decision_id} not found")

    return decision


@router.post("/{decision_id}/approve")
async def approve_decision(decision_id: int):
    """
    Manually approve and execute a decision.

    Args:
        decision_id: Decision ID

    Returns:
        Execution result
    """
    decision = get_decision(decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail=f"Decision {decision_id} not found")

    if decision.get("status") != "pending":
        raise HTTPException(
            status_code=400, detail=f"Decision already {decision.get('status')}"
        )

    # Execute the proposal
    proposal = decision.get("proposal")
    if not proposal:
        raise HTTPException(status_code=400, detail="No proposal in decision")

    result = simulator.execute_order(
        ticker=proposal["ticker"],
        direction=proposal["action"],
        quantity=proposal["quantity"],
        price=proposal["price"],
        trade_date=date.today(),
        name="",
    )

    if not result["success"]:
        raise HTTPException(
            status_code=400,
            detail={"error": "Execution failed", "reason": result["reason"]},
        )

    # Update decision status
    update_decision_status(decision_id, "approved")
    decision["executed_at"] = datetime.now().isoformat()
    decision["trade_id"] = result["trade_id"]

    return {
        "success": True,
        "decision_id": decision_id,
        "trade_id": result["trade_id"],
        "result": result,
    }


@router.post("/{decision_id}/reject")
async def reject_decision(decision_id: int):
    """
    Manually reject a decision.

    Args:
        decision_id: Decision ID

    Returns:
        Success status
    """
    decision = get_decision(decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail=f"Decision {decision_id} not found")

    if decision.get("status") != "pending":
        raise HTTPException(
            status_code=400, detail=f"Decision already {decision.get('status')}"
        )

    update_decision_status(decision_id, "rejected")
    decision["rejected_at"] = datetime.now().isoformat()

    return {"success": True, "decision_id": decision_id, "status": "rejected"}


@router.post("/analyze")
async def analyze_stock(ticker: str):
    """
    Trigger AI analysis for a stock.

    Args:
        ticker: Stock ticker

    Returns:
        AI decision

    Process:
        1. Fetch market data
        2. Call ResearcherAgent
        3. Risk control review
        4. Save decision record
        5. Return decision
    """
    # 1. Fetch market data
    quote = quote_service.get_quote(ticker)
    if not quote:
        raise HTTPException(
            status_code=400, detail=f"Failed to fetch quote for {ticker}"
        )

    # 2. Get portfolio context
    portfolio = simulator.get_portfolio_summary()
    position_context = ""
    for pos in portfolio["positions"]:
        if pos["ticker"] == ticker:
            position_context = (
                f"当前持仓: {pos['quantity']}股, "
                f"成本{pos['cost_price']}元, "
                f"盈亏{pos['profit_loss_pct']:.2f}%"
            )
            break

    # Build context for researcher
    context = {
        "ticker": ticker,
        "market_data": quote,
        "news_summary": "",  # Phase 1: no news
        "position_context": position_context,
    }

    # 3. Call ResearcherAgent
    ai_decision = await researcher.analyze(context)

    # 4. Risk control review
    portfolio_for_risk = {
        "cash": portfolio["cash"],
        "total_assets": portfolio["total_assets"],
        "initial_capital": simulator.initial_capital,
        "positions": {pos["ticker"]: pos for pos in portfolio["positions"]},
    }

    # Build proposal from AI decision
    if ai_decision["action"] == "HOLD":
        proposal = None
        risk_review = {"decision": "APPROVED", "reason": "HOLD action"}
    else:
        # For BUY/SELL, need to determine quantity
        # Simple strategy: use 10% of cash for BUY, sell all for SELL
        if ai_decision["action"] == "BUY":
            max_amount = portfolio["cash"] * 0.1
            quantity = int(max_amount / quote["price"] / 100) * 100  # Round to 100
            if quantity == 0:
                quantity = 100  # At least 1 lot
        else:  # SELL
            # Find position
            quantity = 0
            for pos in portfolio["positions"]:
                if pos["ticker"] == ticker:
                    quantity = pos["available_quantity"]
                    break

        proposal = {
            "ticker": ticker,
            "action": ai_decision["action"],
            "quantity": quantity,
            "price": quote["price"],
        }

        risk_review = risk_manager.review(proposal, portfolio_for_risk)

    # 5. Save decision record
    decision_record = {
        "ticker": ticker,
        "action": ai_decision["action"],
        "confidence": ai_decision["confidence"],
        "reasoning": ai_decision["reasoning"],
        "analysis": ai_decision["analysis"],
        "is_fallback": ai_decision.get("is_fallback", False),
        "proposal": proposal,
        "risk_review": risk_review,
        "status": "pending" if risk_review["decision"] == "APPROVED" else "rejected",
        "created_at": datetime.now().isoformat(),
        "market_data": {
            "price": quote["price"],
            "change_pct": quote.get("change_pct", 0),
        },
    }

    decision_id = add_decision(decision_record)

    # 6. Return decision
    return {
        "decision_id": decision_id,
        "ticker": ticker,
        "action": ai_decision["action"],
        "confidence": ai_decision["confidence"],
        "reasoning": ai_decision["reasoning"],
        "proposal": proposal,
        "risk_review": risk_review,
        "status": decision_record["status"],
    }
