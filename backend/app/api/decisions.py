"""Decisions API endpoints."""

from datetime import date, datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user, get_current_user_optional
from app.models.decision import Decision
from app.models.user import User
from app.models.watchlist import Watchlist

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
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """
    Get AI decision history.

    If authenticated, returns user-specific decisions from database.
    If not authenticated, falls back to global in-memory decisions (Phase 1 compatibility).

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

    if current_user:
        # Query user-specific decisions from database
        query = select(Decision).where(Decision.user_id == current_user.id)
        if status:
            query = query.where(Decision.status == status)
        if action:
            query = query.where(Decision.action == action)
        query = query.order_by(Decision.created_at.desc())

        result = await db.execute(query)
        db_decisions = result.scalars().all()

        # Convert to dict format
        all_decisions = []
        for d in db_decisions:
            all_decisions.append({
                "id": d.id,
                "ticker": d.ticker,
                "action": d.action,
                "confidence": d.confidence,
                "reasoning": d.reasoning,
                "analysis": d.analysis,
                "proposal": d.proposal,
                "risk_review": d.risk_review,
                "status": d.status,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            })

        # Pagination
        total = len(all_decisions)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = all_decisions[start:end]

        return {
            "decisions": paginated,
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    else:
        # Fallback to global in-memory decisions (Phase 1 compatibility)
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
async def analyze_stock(
    ticker: str | None = None,
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger AI analysis for a stock or user's watchlist.

    If authenticated and no ticker specified, analyzes all stocks in user's watchlist.
    Otherwise, analyzes the specified ticker.

    Args:
        ticker: Stock ticker (optional if authenticated - will use watchlist)

    Returns:
        AI decision(s)

    Process:
        1. Determine tickers to analyze (single ticker or watchlist)
        2. Fetch market data
        3. Call ResearcherAgent
        4. Risk control review
        5. Save decision record
        6. Return decision
    """
    # Determine which tickers to analyze
    if ticker:
        tickers_to_analyze = [ticker]
    elif current_user:
        # Use user's watchlist as stock pool
        result = await db.execute(
            select(Watchlist.ticker).where(Watchlist.user_id == current_user.id)
        )
        tickers_to_analyze = [row[0] for row in result.all()]
        if not tickers_to_analyze:
            raise HTTPException(
                status_code=400,
                detail="No stocks in watchlist. Add stocks to watchlist or specify a ticker."
            )
    else:
        raise HTTPException(
            status_code=400,
            detail="Ticker is required when not authenticated"
        )

    # Analyze each ticker and collect results
    analysis_results: List[dict] = []

    for analyze_ticker in tickers_to_analyze:
        # 1. Fetch market data
        quote = quote_service.get_quote(analyze_ticker)
        if not quote:
            # Skip stocks we can't get quotes for
            analysis_results.append({
                "ticker": analyze_ticker,
                "error": f"Failed to fetch quote for {analyze_ticker}",
            })
            continue

        # 2. Get portfolio context
        portfolio = simulator.get_portfolio_summary()
        position_context = ""
        for pos in portfolio["positions"]:
            if pos["ticker"] == analyze_ticker:
                position_context = (
                    f"当前持仓: {pos['quantity']}股, "
                    f"成本{pos['cost_price']}元, "
                    f"盈亏{pos['profit_loss_pct']:.2f}%"
                )
                break

        # Build context for researcher
        context = {
            "ticker": analyze_ticker,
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
                    if pos["ticker"] == analyze_ticker:
                        quantity = pos["available_quantity"]
                        break

            proposal = {
                "ticker": analyze_ticker,
                "action": ai_decision["action"],
                "quantity": quantity,
                "price": quote["price"],
            }

            risk_review = risk_manager.review(proposal, portfolio_for_risk)

        # 5. Save decision record
        decision_record = {
            "ticker": analyze_ticker,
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

        # If authenticated, also persist to database
        if current_user:
            db_decision = Decision(
                user_id=current_user.id,
                market_id="A",  # Default to A-share market
                ticker=analyze_ticker,
                action=ai_decision["action"],
                confidence=ai_decision["confidence"],
                reasoning=ai_decision["reasoning"],
                analysis=ai_decision["analysis"],
                proposal=proposal,
                risk_review=risk_review,
                status=decision_record["status"],
            )
            db.add(db_decision)

        analysis_results.append({
            "decision_id": decision_id,
            "ticker": analyze_ticker,
            "action": ai_decision["action"],
            "confidence": ai_decision["confidence"],
            "reasoning": ai_decision["reasoning"],
            "proposal": proposal,
            "risk_review": risk_review,
            "status": decision_record["status"],
        })

    # Commit any database changes
    if current_user:
        await db.commit()

    # Return single result if single ticker, else return list
    if len(tickers_to_analyze) == 1 and len(analysis_results) == 1:
        return analysis_results[0]
    else:
        return {
            "analyzed_count": len(analysis_results),
            "decisions": analysis_results,
        }
