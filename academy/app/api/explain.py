from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import explain
from app.services.market_data import DataUnavailable

router = APIRouter()


class ExplainRequest(BaseModel):
    timeframe: Literal["M15", "H1", "H4", "D1"]
    side: Literal["buy", "sell"]
    entry_time: int
    exit_time: int
    entry: float
    exit: float
    sl: float | None = None
    tp: float | None = None
    reason: Literal["sl", "tp", "manual", "stopout", "end"]
    # Giờ mở nến hiện tại của phiên phát lại (tùy chọn): máy chủ giấu mọi diễn
    # biến sau mốc này — tin chưa công bố, số thực tế chưa phát hành, nến sau
    # khi thoát lệnh. Bỏ trống nghĩa là phiên đã kết thúc, trả đầy đủ.
    now: int | None = None


@router.post("/api/explain")
def api_explain(payload: ExplainRequest) -> dict:
    """Giải thích một lệnh đã đóng dựa trên nến thật và kho tin."""
    try:
        return explain.explain_trade(payload.model_dump())
    except DataUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
