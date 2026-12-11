from fastapi import APIRouter

from app.config import get_settings

router = APIRouter()


@router.get("/health")
def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "demo_only": settings.demo_only,
        "live_trading": settings.live_trading,
        "symbol": settings.symbol,
    }
