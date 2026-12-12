from fastapi import APIRouter

from app.services import library

router = APIRouter()


@router.get("/api/events")
def api_events() -> list[dict]:
    """Kho sự kiện lớn đã kiểm nguồn + biến động giá thật (nến H1)."""
    return library.list_events()


@router.get("/api/legends")
def api_legends() -> list[dict]:
    """Kho huyền thoại + kết quả phép thử; lỗi một phép thử không hỏng trang."""
    return library.list_legends()
