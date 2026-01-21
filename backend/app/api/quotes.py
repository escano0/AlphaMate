"""Quotes API endpoints."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .state import quote_service

router = APIRouter(prefix="/api/quotes", tags=["quotes"])


@router.get("/{ticker}")
async def get_quote(ticker: str):
    """
    Get real-time quote for a single stock.

    Args:
        ticker: Stock ticker

    Returns:
        Quote data
    """
    quote = quote_service.get_quote(ticker)
    if not quote:
        raise HTTPException(
            status_code=404, detail=f"Failed to fetch quote for {ticker}"
        )

    return quote


@router.get("/{ticker}/klines")
async def get_klines(ticker: str, period: str = "daily", limit: int = 100):
    """
    Get K-line data.

    Args:
        ticker: Stock ticker
        period: K-line period (daily, weekly, etc.)
        limit: Number of K-lines to return

    Returns:
        K-line data list
    """
    klines = quote_service.get_klines(ticker, period, limit)
    if not klines:
        raise HTTPException(
            status_code=404, detail=f"Failed to fetch K-lines for {ticker}"
        )

    return {"ticker": ticker, "period": period, "klines": klines}


class BatchQuoteRequest(BaseModel):
    """Batch quote request model."""

    tickers: list[str]


@router.post("/batch")
async def get_batch_quotes(request: BatchQuoteRequest):
    """
    Get quotes for multiple stocks.

    Args:
        request: Batch quote request with ticker list

    Returns:
        Dictionary of ticker -> quote data
    """
    quotes = quote_service.get_batch_quotes(request.tickers)

    # Separate successful and failed tickers
    successful = {k: v for k, v in quotes.items() if v is not None}
    failed = [k for k, v in quotes.items() if v is None]

    return {"quotes": successful, "failed": failed}
