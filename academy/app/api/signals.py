from fastapi import APIRouter, HTTPException, Query

from app.services import signals as signals_service
from app.services.market_data import DataUnavailable

router = APIRouter()


@router.get("/api/signals/types")
def api_signal_types() -> list[dict]:
    return signals_service.list_signal_types()


@router.get("/api/signals/drill")
def api_signal_drill(
    signal_type: str = Query(default="random", alias="type"),
    seed: int = Query(default=0, ge=0, le=2147483647),
) -> dict:
    try:
        return signals_service.build_drill(signal_type, seed)
    except KeyError:
        raise HTTPException(
            status_code=422,
            detail=f"Loại tín hiệu không hỗ trợ: {signal_type}",
        ) from None
    except DataUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
