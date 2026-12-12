from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request

from app.services import market_data, price_feed
from app.services.market_data import DataUnavailable
from app.services.rate_limit import RateLimiter

router = APIRouter()

PRICE_LIMIT_PER_MINUTE = 60

limiter = RateLimiter(limit=PRICE_LIMIT_PER_MINUTE, window_seconds=60.0)

Timeframe = Literal["M15", "H1", "H4", "D1"]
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
    window: Window = Query(default="latest"),
    year: int | None = Query(default=None, ge=2013, le=2100),
) -> dict:
    """Nến thật cho luyện tập; thiếu dữ liệu trả 503 với lời giải thích tiếng Việt."""
    try:
        result = market_data.history(timeframe, bars, seed, window=window, year=year)
    except DataUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {
        "timeframe": timeframe,
        "period": result["period"],
        "bars": result["bars"],
    }


@router.get("/api/status")
def api_status() -> dict:
    return market_data.status()


@router.get("/api/market/sources")
def api_market_sources() -> dict:
    return market_data.real_sources()
