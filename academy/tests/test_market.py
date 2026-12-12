import asyncio
import os

import httpx
import pytest

from app.services import market_data, price_feed
from app.services.rate_limit import RateLimiter


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_serves_html(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def _write_h1_csv(path, rows):
    """rows: list of (time, o, h, l, c, v, spread)."""
    lines = ["time,open,high,low,close,volume,spread"]
    lines += [f"{t},{o},{h},{low},{c},{v},{s}" for t, o, h, low, c, v, s in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_api_history_returns_real_bars_with_spread(tmp_path, monkeypatch, client):
    base = 1704067200  # 2024-01-01T00:00Z
    rows = [(base + i * 3600, 2000, 2005, 1998, 2002, 100, 0.35) for i in range(60)]
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", rows)
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    response = client.get("/api/history?timeframe=H1&bars=50")
    assert response.status_code == 200
    data = response.json()
    assert data["timeframe"] == "H1"
    assert len(data["bars"]) == 50
    assert set(data["bars"][0]) == {"t", "o", "h", "l", "c", "v", "s"}
    assert data["bars"][0]["s"] == 0.35
    assert data["period"] == {
        "from": "2024-01-01T10:00:00Z",
        "to": "2024-01-03T11:00:00Z",
    }


def test_api_history_clamps_spread_to_minimum(tmp_path, monkeypatch, client):
    base = 1704067200
    rows = [(base + i * 3600, 2000, 2005, 1998, 2002, 100, 0.0) for i in range(55)]
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", rows)
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    data = client.get("/api/history?timeframe=H1&bars=50").json()
    assert all(bar["s"] == 0.2 for bar in data["bars"])


def test_api_history_503_when_no_data(tmp_path, monkeypatch, client):
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    response = client.get("/api/history?timeframe=H1&bars=60")
    assert response.status_code == 503
    assert "Chưa có dữ liệu" in response.json()["detail"]


def test_api_history_503_when_year_has_no_data(tmp_path, monkeypatch, client):
    base = 1704067200  # 2024
    rows = [(base + i * 3600, 2000, 2005, 1998, 2002, 100, 0.2) for i in range(55)]
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", rows)
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    response = client.get("/api/history?timeframe=H1&bars=60&year=2013")
    assert response.status_code == 503
    assert "2013" in response.json()["detail"]


def test_api_history_422_on_bad_params(client):
    bad_urls = [
        "/api/history?timeframe=X1",
        "/api/history?timeframe=h1",
        "/api/history?bars=49",
        "/api/history?bars=2001",
        "/api/history?bars=abc",
        "/api/history?seed=-1",
        "/api/history?seed=2147483648",
        "/api/history?window=newest",
        "/api/history?year=abc",
        "/api/history?year=2012",
    ]
    for url in bad_urls:
        response = client.get(url)
        assert response.status_code == 422, url


def test_api_history_ignores_legacy_params(tmp_path, monkeypatch, client):
    base = 1704067200
    rows = [(base + i * 3600, 2000, 2005, 1998, 2002, 100, 0.2) for i in range(55)]
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", rows)
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    response = client.get("/api/history?timeframe=H1&bars=50&source=file&regime=hyper")
    assert response.status_code == 200


def test_api_history_clips_to_practice_start(tmp_path, monkeypatch, client):
    before = 1356994800  # 2012-12-31T23:00Z, trước PRACTICE_START
    rows = [
        (before, 1690, 1695, 1688, 1692, 100, 0.2),
        (1356998400, 1692, 1697, 1690, 1695, 100, 0.2),  # 2013-01-01T00:00Z
    ]
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", rows)
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    data = client.get("/api/history?timeframe=H1&bars=50").json()
    assert [bar["t"] for bar in data["bars"]] == [1356998400]
    assert data["period"]["from"] == "2013-01-01T00:00:00Z"


def test_api_history_random_window_deterministic(tmp_path, monkeypatch, client):
    base = 1704067200
    rows = [(base + i * 3600, 2000, 2005, 1998, 2002, 100, 0.2) for i in range(400)]
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", rows)
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    url = "/api/history?timeframe=H1&bars=50&seed=99&window=random"
    first = client.get(url).json()
    second = client.get(url).json()
    assert first["bars"] == second["bars"]
    times = [bar["t"] for bar in first["bars"]]
    assert times == [times[0] + i * 3600 for i in range(50)]
    assert base <= times[0] <= base + 350 * 3600
    other = client.get("/api/history?timeframe=H1&bars=50&seed=12345&window=random").json()
    other_times = [bar["t"] for bar in other["bars"]]
    assert base <= other_times[0] <= base + 350 * 3600
    assert other_times != times


def test_api_status_returns_meta_and_ranges(tmp_path, monkeypatch, client):
    base = 1704067200
    rows = [(base + i * 3600, 2000, 2005, 1998, 2002, 100, 0.2) for i in range(4)]
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", rows)
    (tmp_path / "meta.json").write_text(
        '{"price_to": 1797022800, "calendar_actual_to": 1797021000, "updated_at": 1797075685}',
        encoding="utf-8",
    )
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert data["meta"]["price_to"] == 1797022800
    assert data["ranges"]["H1"] == {
        "from": "2024-01-01T00:00:00Z",
        "to": "2024-01-01T03:00:00Z",
        "bars": 4,
    }
    assert "M15" not in data["ranges"]


def test_api_status_empty_when_no_data(tmp_path, monkeypatch, client):
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    data = client.get("/api/status").json()
    assert data["meta"] == {}
    assert data["ranges"] == {}


def test_real_csv_cache_reuses_until_mtime_changes(tmp_path, monkeypatch):
    csv_path = tmp_path / "XAUUSD_H1.csv"
    csv_path.write_text(
        "time,open,high,low,close,volume\n"
        "1735689600,2000,2010,1995,2005,120\n"
        "1735693200,2005,2012,2000,2010,110\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    first = market_data.real_rows("H1")
    second = market_data.real_rows("H1")
    assert first is second

    old_mtime = csv_path.stat().st_mtime
    csv_path.write_text(
        "time,open,high,low,close,volume\n"
        "1735689600,2000,2010,1995,2005,120\n"
        "1735693200,2005,2012,2000,2008,110\n",
        encoding="utf-8",
    )
    os.utime(csv_path, (old_mtime, old_mtime))
    third = market_data.real_rows("H1")
    assert third is second

    os.utime(csv_path, (old_mtime + 10, old_mtime + 10))
    fourth = market_data.real_rows("H1")
    assert fourth[-1][4] == 2008
    market_data.clear_cache()


def test_api_market_sources_endpoint(tmp_path, monkeypatch, client):
    lines = ["time,open,high,low,close,volume"]
    base = 1735689600
    for i in range(4):
        lines.append(f"{base + i * 3600},{2000},{2005},{1998},{2002},100")
    (tmp_path / "XAUUSD_H1.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (tmp_path / "XAUUSD_M15.csv").write_text(
        "time,open,high,low,close,volume\nkhong,ro,ang,ro,ai,0\n", encoding="utf-8"
    )
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    response = client.get("/api/market/sources")
    assert response.status_code == 200
    data = response.json()
    assert data["real_available"] == {"M15": False, "H1": True, "H4": False, "D1": False}
    assert data["ranges"]["H1"]["from"] == "2025-01-01T00:00:00Z"
    assert data["ranges"]["H1"]["to"] == "2025-01-01T03:00:00Z"
    assert data["ranges"]["H1"]["bars"] == 4
    assert "M15" not in data["ranges"]


def test_api_analysis_source_real_uses_csv(tmp_path, monkeypatch, client):
    lines = ["time,open,high,low,close,volume"]
    base = 1735689600
    for i in range(50):
        lines.append(f"{base + i * 3600},{2000},{2005},{1998},{2002},100")
    lines.append(f"{base + 50 * 3600},2050,2060,2040,2055,100")
    (tmp_path / "XAUUSD_H1.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    response = client.post("/api/analysis", json={"timeframe": "H1", "seed": 5, "source": "real"})
    assert response.status_code == 200
    data = response.json()
    last = {"h": 2060.0, "l": 2040.0, "c": 2055.0}
    expected_p = round((last["h"] + last["l"] + last["c"]) / 3.0, 2)
    assert data["pivots"]["p"] == expected_p


def test_api_analysis_real_without_csv_returns_503(tmp_path, monkeypatch, client):
    # Hợp đồng V2: /api/analysis chỉ dùng nến thật; thiếu dữ liệu trả 503.
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    try:
        response = client.post("/api/analysis", json={"timeframe": "H1"})
        assert response.status_code == 503
        assert "dữ liệu" in response.json()["detail"].lower()
    finally:
        market_data.clear_cache()


def test_api_analysis_unknown_timeframe_is_422(client):
    # Hợp đồng V2: request chỉ có timeframe, at, fundamentals; timeframe lạ trả 422.
    response = client.post("/api/analysis", json={"timeframe": "file"})
    assert response.status_code == 422


def test_price_feed_success():
    def handler(request):
        return httpx.Response(200, json={"name": "XAU", "price": 2650.25})

    async def run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            price_feed.clear_cache()
            return await price_feed.get_price(client=http_client, use_cache=False)

    result = asyncio.run(run())
    assert result["price"] == 2650.25
    assert result["error"] is None
    assert result["currency"] == "USD"
    assert result["unit"] == "oz"
    assert result["source"]
    assert result["as_of"]


@pytest.mark.parametrize(
    "failure",
    ["timeout", "status_503", "bad_json", "missing_price", "bad_price"],
)
def test_price_feed_errors_return_error_payload(failure):
    def handler(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("hết giờ")
        if failure == "status_503":
            return httpx.Response(503)
        if failure == "bad_json":
            return httpx.Response(200, content=b"khong phai json")
        if failure == "missing_price":
            return httpx.Response(200, json={"name": "XAU"})
        return httpx.Response(200, json={"price": "khong phai so"})

    async def run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            price_feed.clear_cache()
            return await price_feed.get_price(client=http_client, use_cache=False)

    result = asyncio.run(run())
    assert result["price"] is None
    assert result["error"]
    assert result["as_of"] is None


def test_price_feed_caches_successful_result():
    calls = []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(200, json={"price": 2600.0})

    async def run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            price_feed.clear_cache()
            first = await price_feed.get_price(client=http_client, use_cache=True)
            second = await price_feed.get_price(client=http_client, use_cache=True)
            return first, second

    first, second = asyncio.run(run())
    assert len(calls) == 1
    assert first == second
    price_feed.clear_cache()


def test_api_price_error_is_not_500(client, monkeypatch):
    async def fake_get_price():
        return {
            "price": None,
            "currency": "USD",
            "unit": "oz",
            "source": "api.gold-api.com",
            "as_of": None,
            "error": "Nguồn giá không phản hồi.",
        }

    monkeypatch.setattr(price_feed, "get_price", fake_get_price)
    response = client.get("/api/price")
    assert response.status_code == 200
    data = response.json()
    assert data["price"] is None
    assert data["error"]
    assert data["currency"] == "USD"


def test_api_price_ok(client, monkeypatch):
    async def fake_get_price():
        return {
            "price": 2650.5,
            "currency": "USD",
            "unit": "oz",
            "source": "api.gold-api.com",
            "as_of": "2025-01-01T00:00:00+00:00",
            "error": None,
        }

    monkeypatch.setattr(price_feed, "get_price", fake_get_price)
    response = client.get("/api/price")
    assert response.status_code == 200
    data = response.json()
    assert data["price"] == 2650.5
    assert data["error"] is None


def test_api_price_rate_limit(client, monkeypatch):
    from app.api import market as market_api

    monkeypatch.setattr(market_api, "limiter", RateLimiter(limit=3, window_seconds=60.0))

    async def fake_get_price():
        return {
            "price": 2650.5,
            "currency": "USD",
            "unit": "oz",
            "source": "test",
            "as_of": None,
            "error": None,
        }

    monkeypatch.setattr(price_feed, "get_price", fake_get_price)
    for _ in range(3):
        assert client.get("/api/price").status_code == 200
    response = client.get("/api/price")
    assert response.status_code == 429


class _FakeClock:
    def __init__(self, start: float) -> None:
        self.now = start

    def monotonic(self) -> float:
        return self.now


def test_rate_limiter_sweep_removes_expired_keys(monkeypatch):
    from app.services import rate_limit as rate_limit_module

    clock = _FakeClock(1000.0)
    monkeypatch.setattr(rate_limit_module, "time", clock)
    limiter = RateLimiter(limit=60, window_seconds=60.0)
    assert limiter.check("10.0.0.1")
    assert limiter.check("10.0.0.2")
    clock.now = 1030.0
    assert limiter.sweep() == 0
    assert set(limiter._hits) == {"10.0.0.1", "10.0.0.2"}
    clock.now = 100000.0
    assert limiter.sweep() == 2
    assert limiter._hits == {}


def test_rate_limiter_sweeps_automatically(monkeypatch):
    from app.services import rate_limit as rate_limit_module

    clock = _FakeClock(1000.0)
    monkeypatch.setattr(rate_limit_module, "time", clock)
    limiter = RateLimiter(limit=100, window_seconds=60.0, sweep_every=5)
    for i in range(10):
        assert limiter.check(f"10.0.0.{i}")
    assert len(limiter._hits) == 10
    clock.now = 100000.0
    for i in range(5):
        assert limiter.check(f"10.1.0.{i}")
    assert set(limiter._hits) == {f"10.1.0.{i}" for i in range(5)}
    assert limiter.check("10.1.0.0")
