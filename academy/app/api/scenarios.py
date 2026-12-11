from fastapi import APIRouter, HTTPException

from app.services import scenarios

router = APIRouter()


@router.get("/api/scenarios")
def api_list_scenarios() -> list[dict]:
    return scenarios.list_scenarios()


@router.get("/api/scenarios/{scenario_id}")
def api_get_scenario(scenario_id: str) -> dict:
    data = scenarios.get_scenario(scenario_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tình huống giả lập này.")
    return data
