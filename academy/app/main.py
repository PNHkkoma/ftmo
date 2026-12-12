from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.api import analysis, context, explain, health, library, market, scenarios, signals

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

_FALLBACK_HTML = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gold Academy</title>
</head>
<body>
<h1>Gold Academy</h1>
<p>Giao diện đang được xây dựng. Các API đang hoạt động:
<code>/health</code>, <code>/api/price</code>, <code>/api/history</code>.</p>
<p>Mọi kết quả chỉ mang tính giáo dục, không phải khuyến nghị đầu tư.</p>
</body>
</html>"""

app = FastAPI(title="Gold Academy", version="0.1.0")

app.include_router(health.router)
app.include_router(market.router)
app.include_router(context.router)
app.include_router(explain.router)
app.include_router(scenarios.router)
app.include_router(analysis.router)
app.include_router(library.router)
app.include_router(signals.router)


@app.middleware("http")
async def revalidate_static(request, call_next):
    # Trang/asset luôn được trình duyệt kiểm tra lại (ETag) để bản cập nhật hiện ngay.
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.mount("/static", StaticFiles(directory=STATIC_DIR, check_dir=False), name="static")


@app.get("/", include_in_schema=False, response_model=None)
def index() -> FileResponse | HTMLResponse:
    index_file = STATIC_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(index_file, media_type="text/html; charset=utf-8")
    return HTMLResponse(_FALLBACK_HTML)
