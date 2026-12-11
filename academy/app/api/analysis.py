from typing import Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from app.services import analysis as analysis_service
from app.services import market_data

router = APIRouter()

Timeframe = Literal["M15", "H1", "H4", "D1"]
Source = Literal["sim", "real"]


class Candle(BaseModel):
    t: int
    o: float
    h: float
    l: float  # noqa: E741
    c: float
    v: float = 0.0

    @model_validator(mode="after")
    def _check_ohlc(self):
        if self.t < 0:
            raise ValueError("Thời gian nến không được âm.")
        if min(self.o, self.h, self.l, self.c) <= 0:
            raise ValueError("Giá nến phải là số dương.")
        if self.h < self.l:
            raise ValueError("Nến không hợp lệ: high phải lớn hơn hoặc bằng low.")
        if self.h < max(self.o, self.c) - 1e-9 or self.l > min(self.o, self.c) + 1e-9:
            raise ValueError(
                "Nến không hợp lệ: high phải ≥ max(open, close) và low ≤ min(open, close)."
            )
        return self


class Fundamentals(BaseModel):
    real_yield: Literal["up", "down", "flat"] = "flat"
    dxy: Literal["up", "down", "flat"] = "flat"
    fed: Literal["hawkish", "dovish", "neutral"] = "neutral"
    geopolitics: Literal["high", "normal", "low"] = "normal"
    cb_buying: Literal["strong", "normal", "weak"] = "normal"


class AnalysisRequest(BaseModel):
    timeframe: Timeframe = "H1"
    seed: int = Field(default=0, ge=0, le=2147483647)
    bars: Optional[list[Candle]] = None
    fundamentals: Optional[Fundamentals] = None
    source: Source = "sim"

    @model_validator(mode="after")
    def _check_bars(self):
        if self.bars is not None:
            if len(self.bars) < analysis_service.MIN_BARS:
                raise ValueError(
                    f"Cần ít nhất {analysis_service.MIN_BARS} nến để phân tích."
                )
            if len(self.bars) > analysis_service.MAX_BARS:
                raise ValueError(f"Tối đa {analysis_service.MAX_BARS} nến mỗi yêu cầu.")
        return self


@router.post("/api/analysis")
def api_analysis(body: AnalysisRequest) -> dict:
    bars = [candle.model_dump() for candle in body.bars] if body.bars is not None else None
    if bars is None and body.source == "real":
        loaded = market_data.load_history_with_source(
            body.timeframe,
            analysis_service.HISTORY_BARS,
            body.seed,
            source="real",
            window="latest",
        )
        if not loaded["simulated"] and len(loaded["bars"]) >= analysis_service.MIN_BARS:
            bars = loaded["bars"]
    fundamentals = body.fundamentals.model_dump() if body.fundamentals is not None else None
    return analysis_service.analyze(body.timeframe, body.seed, bars, fundamentals)
