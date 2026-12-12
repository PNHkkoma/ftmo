from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import analysis as analysis_service
from app.services.market_data import DataUnavailable

router = APIRouter()

Timeframe = Literal["M15", "H1", "H4", "D1"]


class Fundamentals(BaseModel):
    real_yield: Literal["up", "down", "flat"] = "flat"
    dxy: Literal["up", "down", "flat"] = "flat"
    fed: Literal["hawkish", "dovish", "neutral"] = "neutral"
    geopolitics: Literal["high", "normal", "low"] = "normal"
    cb_buying: Literal["strong", "normal", "weak"] = "normal"


class AnalysisRequest(BaseModel):
    timeframe: Timeframe = "H1"
    at: Optional[int] = None
    fundamentals: Optional[Fundamentals] = None


@router.post("/api/analysis")
def api_analysis(body: AnalysisRequest) -> dict:
    """Phân tích trên nến thật tại thời điểm `at` (bỏ trống = mới nhất)."""
    fundamentals = body.fundamentals.model_dump() if body.fundamentals is not None else None
    try:
        return analysis_service.analyze(body.timeframe, body.at, fundamentals)
    except DataUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
