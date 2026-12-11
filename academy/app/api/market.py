from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request

from app.services import market_data, price_feed
from app.services.rate_limit import RateLimiter

router = APIRouter()

PRICE_LIMIT_PER_MINUTE = 60

limiter = RateLimiter(limit=PRICE_LIMIT_PER_MINUTE, window_seconds=60.0)

Timeframe = Literal["M15", "H1", "H4", "D1"]
Regime = Literal["auto", "trend_up", "trend_down", "range", "volatile"]
Source = Literal["sim", "real"]
Window = Literal["latest", "random"]


def _enforce_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    if not limiter.check(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Quá nhiều yêu cầu giá. Vui lòng thử lại sau ít phút.",
        )


@router.get("/api/price")
async def api_price(request: Request) -> dict:
    _enforce_rate_limit(request)
    return await price_feed.get_price()


@router.get("/api/history")
def api_history(
    timeframe: Timeframe = Query(default="H1"),
    bars: int = Query(default=200, ge=50, le=2000),
    seed: int = Query(default=0, ge=0, le=2147483647),
    regime: Regime = Query(default="auto"),
    source: Source = Query(default="sim"),
    window: Window = Query(default="latest"),
) -> dict:
    result = market_data.load_history_with_source(
        timeframe, bars, seed, regime, source=source, window=window
    )
    return {
        "timeframe": timeframe,
        "simulated": result["simulated"],
        "source": result["source"],
        "notice": result["notice"],
        "period": result["period"],
        "bars": result["bars"],
    }


@router.get("/api/market/sources")
def api_market_sources() -> dict:
    return market_data.real_sources()
