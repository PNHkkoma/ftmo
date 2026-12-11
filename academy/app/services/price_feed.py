import math
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx

from app.config import get_settings

HTTP_TIMEOUT = 5.0

_cache: dict[str, tuple[float, dict]] = {}
_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=HTTP_TIMEOUT)
    return _client


def clear_cache() -> None:
    _cache.clear()


def _source_name(url: str) -> str:
    return urlsplit(url).netloc or "unknown"


def _payload(url: str, price: float | None, as_of: str | None, error: str | None) -> dict:
    return {
        "price": price,
        "currency": "USD",
        "unit": "oz",
        "source": _source_name(url),
        "as_of": as_of,
        "error": error,
    }


async def get_price(client: httpx.AsyncClient | None = None, use_cache: bool = True) -> dict:
    settings = get_settings()
    url = settings.price_url
    ttl = settings.price_cache_seconds
    now = time.monotonic()
    if use_cache and ttl > 0:
        cached = _cache.get(url)
        if cached is not None and now < cached[0]:
            return dict(cached[1])
    try:
        http = client if client is not None else _get_client()
        response = await http.get(url)
        response.raise_for_status()
        data = response.json()
        price = float(data["price"])
        if not math.isfinite(price) or price <= 0:
            raise ValueError("giá không hợp lệ")
    except Exception as exc:
        return _payload(
            url, None, None, f"Không lấy được giá vàng từ nguồn ({type(exc).__name__})."
        )
    result = _payload(url, round(price, 2), datetime.now(timezone.utc).isoformat(), None)
    if use_cache and ttl > 0:
        _cache[url] = (now + ttl, result)
    return result
