"""Watchlist API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.models.watchlist import Watchlist

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


# Request/Response schemas
class WatchlistAddRequest(BaseModel):
    """Request to add stock to watchlist."""
    ticker: str
    notes: str | None = None


class WatchlistUpdateRequest(BaseModel):
    """Request to update watchlist item."""
    notes: str | None = None
    alert_enabled: bool | None = None
    alert_price_upper: float | None = None
    alert_price_lower: float | None = None


class WatchlistItemResponse(BaseModel):
    """Watchlist item response."""
    id: int
    ticker: str
    name: str | None
    notes: str | None
    alert_enabled: bool
    alert_price_upper: float | None
    alert_price_lower: float | None
    price: float | None = None
    change_pct: float | None = None

    model_config = {"from_attributes": True}


class WatchlistResponse(BaseModel):
    """Watchlist response."""
    items: list[WatchlistItemResponse]
    total: int


@router.get("", response_model=WatchlistResponse)
async def get_watchlist(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get current user's watchlist."""
    result = await db.execute(
        select(Watchlist)
        .where(Watchlist.user_id == current_user.id)
        .order_by(Watchlist.created_at.desc())
    )
    items = result.scalars().all()

    response_items = []
    for item in items:
        response_items.append({
            "id": item.id,
            "ticker": item.ticker,
            "name": item.name,
            "notes": item.notes,
            "alert_enabled": item.alert_enabled,
            "alert_price_upper": item.alert_price_upper,
            "alert_price_lower": item.alert_price_lower,
            "price": None,
            "change_pct": None,
        })

    return {
        "items": response_items,
        "total": len(response_items),
    }


@router.post("", response_model=WatchlistItemResponse, status_code=status.HTTP_201_CREATED)
async def add_to_watchlist(
    request: WatchlistAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Add a stock to user's watchlist."""
    # Check if already in watchlist
    result = await db.execute(
        select(Watchlist).where(
            Watchlist.user_id == current_user.id,
            Watchlist.ticker == request.ticker
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Stock {request.ticker} already in watchlist"
        )

    # Default market_id for A-shares
    market_id = "cn_a_share"

    item = Watchlist(
        user_id=current_user.id,
        market_id=market_id,
        ticker=request.ticker,
        name=None,
        notes=request.notes,
    )

    db.add(item)
    await db.commit()
    await db.refresh(item)

    return {
        "id": item.id,
        "ticker": item.ticker,
        "name": item.name,
        "notes": item.notes,
        "alert_enabled": item.alert_enabled,
        "alert_price_upper": item.alert_price_upper,
        "alert_price_lower": item.alert_price_lower,
        "price": None,
        "change_pct": None,
    }


@router.delete("/{ticker}")
async def remove_from_watchlist(
    ticker: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Remove a stock from user's watchlist."""
    result = await db.execute(
        select(Watchlist).where(
            Watchlist.user_id == current_user.id,
            Watchlist.ticker == ticker
        )
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stock {ticker} not in watchlist"
        )

    await db.delete(item)
    await db.commit()

    return {"message": f"Removed {ticker} from watchlist"}


@router.put("/{ticker}", response_model=WatchlistItemResponse)
async def update_watchlist_item(
    ticker: str,
    request: WatchlistUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Update a watchlist item."""
    result = await db.execute(
        select(Watchlist).where(
            Watchlist.user_id == current_user.id,
            Watchlist.ticker == ticker
        )
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stock {ticker} not in watchlist"
        )

    if request.notes is not None:
        item.notes = request.notes
    if request.alert_enabled is not None:
        item.alert_enabled = request.alert_enabled
    if request.alert_price_upper is not None:
        item.alert_price_upper = request.alert_price_upper
    if request.alert_price_lower is not None:
        item.alert_price_lower = request.alert_price_lower

    await db.commit()
    await db.refresh(item)

    return {
        "id": item.id,
        "ticker": item.ticker,
        "name": item.name,
        "notes": item.notes,
        "alert_enabled": item.alert_enabled,
        "alert_price_upper": item.alert_price_upper,
        "alert_price_lower": item.alert_price_lower,
        "price": None,
        "change_pct": None,
    }
