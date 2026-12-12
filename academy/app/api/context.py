from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.services import context

router = APIRouter()

Timeframe = Literal["M15", "H1", "H4", "D1"]


@router.get("/api/context")
def api_context(
    timeframe: Timeframe = Query(default="H1"),
    t_from: int = Query(alias="from"),
    t_to: int = Query(alias="to"),
) -> dict:
    """Lịch kinh tế + sự kiện lớn + vĩ mô cho một khoảng thời gian (tối đa 60 ngày)."""
    if t_to <= t_from:
        raise HTTPException(
            status_code=422, detail="Khoảng thời gian không hợp lệ: 'to' phải sau 'from'."
        )
    if t_to - t_from > context.MAX_CONTEXT_SECONDS:
        raise HTTPException(status_code=422, detail="Khoảng thời gian tối đa là 60 ngày.")
    try:
        return context.build_context(timeframe, t_from, t_to)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
