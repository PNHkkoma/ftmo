from fastapi import APIRouter, HTTPException

from app.services import scenarios
from app.services.market_data import DataUnavailable

router = APIRouter()


@router.get("/api/scenarios")
def api_list_scenarios() -> list[dict]:
    return scenarios.list_scenarios()


@router.get("/api/scenarios/{scenario_id}")
def api_get_scenario(scenario_id: str) -> dict:
    """Tình huống thật: thiếu dữ liệu giá trả 503, id lạ trả 404."""
    try:
        data = scenarios.get_scenario(scenario_id)
    except DataUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if data is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tình huống này.")
    return data
