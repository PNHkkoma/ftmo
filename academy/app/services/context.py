"""Bối cảnh tin tức: lịch kinh tế, sự kiện lớn đã kiểm nguồn, số liệu vĩ mô.

Tất cả số liệu đọc từ file và cache theo mtime: file mới thì nạp lại, không thì
dùng bản trong bộ nhớ. Thiếu file lịch/vĩ mô vẫn trả kết quả (kho tin trống),
chỉ giá thật mới bắt buộc.
"""

import json
import threading
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.config import get_settings
from app.services import market_data

TF_SECONDS = market_data.TF_SECONDS
MAX_CONTEXT_SECONDS = 60 * 86400

# Sự kiện lớn đã kiểm nguồn nằm trong repo (app/data/events.json).
EVENTS_PATH = Path(__file__).resolve().parent.parent / "data" / "events.json"

# Cache JSON theo (đường dẫn, mtime) để chỉ nạp lại khi file đổi.
_json_cache: dict[tuple[str, float], object] = {}
_cache_lock = threading.Lock()

# Từ điển số đếm và đơn vị theo quy ước file calendar.json của app.ingest.
_MULT_VI = {0: "", 1: "nghìn", 2: "triệu", 3: "tỷ", 4: "nghìn tỷ"}
_UNIT_VI = {0: "", 1: "%", 2: "USD", 4: "", 6: "USD", 7: "người", 10: "thùng", 12: "vị thế"}

# Tên tiếng Việt cho các mã sự kiện Mỹ phổ biến; mã lạ giữ nguyên tên tiếng Anh.
EVENT_NAMES_VI = {
    "adp-nonfarm-employment-change": "Việc làm phi nông nghiệp ADP",
    "average-hourly-earnings-mm": "Lương theo giờ, thay đổi theo tháng",
    "average-hourly-earnings-yy": "Lương theo giờ, thay đổi theo năm",
    "building-permits": "Giấy phép xây dựng",
    "business-inventories-mm": "Hàng tồn kho doanh nghiệp theo tháng",
    "chicago-pmi": "PMI Chicago",
    "boe-interest-rate-decision": "Quyết định lãi suất Anh (BoE)",
    "boj-interest-rate-decision": "Quyết định lãi suất Nhật Bản (BoJ)",
    "consumer-confidence-index": "Niềm tin người tiêu dùng (Conference Board)",
    "consumer-credit-mm": "Tín dụng tiêu dùng theo tháng",
    "consumer-price-index": "Chỉ số giá tiêu dùng CPI",
    "consumer-price-index-ex-food-energy-mm": "CPI lõi theo tháng",
    "consumer-price-index-ex-food-energy-nsa-mm": "CPI lõi theo tháng (chưa điều chỉnh mùa)",
    "consumer-price-index-ex-food-energy-yy": "CPI lõi theo năm",
    "consumer-price-index-mm": "CPI theo tháng",
    "consumer-price-index-yy": "CPI theo năm",
    "construction-spending-mm": "Chi tiêu xây dựng theo tháng",
    "continuing-jobless-claims": "Đơn trợ cấp thất nghiệp đang nhận",
    "core-pce-price-index-mm": "PCE lõi theo tháng",
    "core-pce-price-index-yy": "PCE lõi theo năm",
    "cpi-ex-food-and-energy-mm": "CPI lõi theo tháng",
    "durable-goods-orders": "Đơn hàng hàng lâu bền",
    "ecb-monetary-policy-press-conference": "Họp báo chính sách tiền tệ ECB",
    "durable-goods-orders-ex-transportation": "Đơn hàng hàng lâu bền (trừ vận tải)",
    "ecb-interest-rate-decision": "Quyết định lãi suất ECB",
    "existing-home-sales": "Bán nhà cũ",
    "existing-home-sales-mm": "Bán nhà cũ theo tháng",
    "factory-orders": "Đơn hàng nhà máy",
    "federal-budget-balance": "Cán cân ngân sách liên bang",
    "fed-chair-powell-speech": "Phát biểu của Chủ tịch Fed Powell",
    "fed-chair-powell-testimony": "Điều trần trước Quốc hội của Powell",
    "fed-chair-yellen-speech": "Phát biểu của Chủ tịch Fed Yellen",
    "fed-chair-yellen-testimony": "Điều trần trước Quốc hội của Yellen",
    "fed-interest-rate-decision": "Quyết định lãi suất Fed",
    "fomc-press-conference": "Họp báo Fed sau họp FOMC",
    "gdp-sales-qq": "GDP theo quý (tổng chi tiêu)",
    "gdp-yy|CN": "GDP Trung Quốc theo năm",
    "gross-domestic-product-qq": "GDP theo quý (tính theo tỷ lệ năm)",
    "housing-starts": "Khởi công nhà ở",
    "import-price-index-mm": "Giá nhập khẩu theo tháng",
    "industrial-production-mm": "Sản xuất công nghiệp theo tháng",
    "initial-jobless-claims": "Đơn trợ cấp thất nghiệp tuần",
    "ism-manufacturing-pmi": "PMI sản xuất ISM",
    "ism-non-manufacturing-pmi": "PMI dịch vụ ISM",
    "ism-non-manufacturing-prices": "Giá đầu vào ISM dịch vụ",
    "ism-prices-paid": "Giá đầu vào ISM sản xuất",
    "jolts-job-openings": "Việc làm trống JOLTS",
    "labor-force-participation-rate": "Tỷ lệ tham gia lực lượng lao động",
    "leading-economic-index": "Chỉ số kinh tế dẫn dắt",
    "manufacturing-pmi": "PMI sản xuất Trung Quốc",
    "markit-composite-pmi": "PMI tổng hợp (S&P Global)",
    "markit-manufacturing-pmi": "PMI sản xuất (S&P Global)",
    "markit-services-pmi": "PMI dịch vụ (S&P Global)",
    "michigan-5-year-inflation-expectations": "Kỳ vọng lạm phát 5 năm (Michigan)",
    "michigan-consumer-expectations": "Kỳ vọng người tiêu dùng (Michigan)",
    "michigan-consumer-sentiment": "Niềm tin người tiêu dùng (Michigan)",
    "michigan-inflation-expectations": "Kỳ vọng lạm phát 1 năm (Michigan)",
    "new-home-sales": "Bán nhà mới",
    "new-home-sales-mm": "Bán nhà mới theo tháng",
    "nonfarm-payrolls": "Việc làm phi nông nghiệp (NFP)",
    "ny-empire-state-manufacturing-index": "Chỉ số sản xuất NY Empire State",
    "pce-price-index-mm": "PCE theo tháng",
    "pce-price-index-yy": "PCE theo năm",
    "pending-home-sales-mm": "Bán nhà đã ký theo tháng",
    "philadelphia-fed-manufacturing-index": "Chỉ số sản xuất Fed Philadelphia",
    "private-nonfarm-payrolls": "Việc làm phi nông nghiệp khu vực tư",
    "producer-price-index-ex-food-energy-mm": "PPI lõi theo tháng",
    "producer-price-index-mm": "PPI theo tháng",
    "retail-inventories-ex-autos-mm": "Tồn kho bán lẻ (trừ ô tô) theo tháng",
    "retail-inventories-mm": "Tồn kho bán lẻ theo tháng",
    "retail-sales-ex-autos-mm": "Bán lẻ (trừ ô tô) theo tháng",
    "retail-sales-mm": "Bán lẻ theo tháng",
    "sp-case-shiller-home-price-index-composite-20-yy": (
        "Giá nhà Case-Shiller 20 thành phố theo năm"
    ),
    "tic-net-long-term-transactions": "Dòng vốn dài hạn TIC",
    "trade-balance": "Cán cân thương mại",
    "u6-unemployment-rate": "Tỷ lệ thất nghiệp mở rộng U6",
    "unemployment-rate": "Tỷ lệ thất nghiệp",
    "cftc-gold-non-commercial-net-positions": "Vị thế vàng CFTC (nhóm đầu cơ)",
    "consumer-price-index-yy|EU": "CPI khu vực euro theo năm",
    "fomc-economic-projections": "Dự báo kinh tế FOMC",
    "fomc-minutes": "Biên bản họp FOMC",
}

# Danh sách trắng mã tin liên quan tới vàng của Mỹ: chỉ những mã này được giữ
# lại ở mọi nơi trả lịch (context, explain, scenarios, analysis). Tra theo
# calendar.json thật; đấu giá trái phiếu, dầu EIA, giàn khoan và CFTC của các
# tài sản khác tự động rơi ra ngoài.
_RELEVANT_US = frozenset(
    {
        "adp-nonfarm-employment-change",
        "average-hourly-earnings-mm",
        "cftc-gold-non-commercial-net-positions",
        "chicago-pmi",
        "consumer-confidence-index",
        "consumer-price-index-ex-food-energy-mm",
        "consumer-price-index-ex-food-energy-nsa-mm",
        "consumer-price-index-ex-food-energy-yy",
        "consumer-price-index-mm",
        "consumer-price-index-yy",
        "core-pce-price-index-mm",
        "core-pce-price-index-yy",
        "durable-goods-orders",
        "existing-home-sales",
        "fed-chair-powell-speech",
        "fed-chair-powell-testimony",
        "fed-chair-yellen-speech",
        "fed-chair-yellen-testimony",
        "fed-interest-rate-decision",
        "fomc-economic-projections",
        "fomc-minutes",
        "fomc-press-conference",
        "gross-domestic-product-qq",
        "industrial-production-mm",
        "initial-jobless-claims",
        "ism-manufacturing-pmi",
        "ism-non-manufacturing-pmi",
        "ism-prices-paid",
        "jolts-job-openings",
        "markit-manufacturing-pmi",
        "markit-services-pmi",
        "michigan-consumer-sentiment",
        "michigan-inflation-expectations",
        "new-home-sales",
        "nonfarm-payrolls",
        "ny-empire-state-manufacturing-index",
        "pce-price-index-mm",
        "pce-price-index-yy",
        "philadelphia-fed-manufacturing-index",
        "producer-price-index-ex-food-energy-mm",
        "producer-price-index-mm",
        "retail-sales-ex-autos-mm",
        "retail-sales-mm",
        "unemployment-rate",
    }
)

# Mã ngoài Mỹ: (quốc gia, mã). Trong calendar.json không có mã quyết định lãi
# suất của BoJ/PBoC và CPI năm của Trung Quốc, nên không thể đưa vào danh sách.
_RELEVANT_OTHER = frozenset(
    {
        ("CN", "gdp-yy"),
        ("CN", "manufacturing-pmi"),
        ("EU", "consumer-price-index-yy"),
        ("EU", "ecb-interest-rate-decision"),
        ("EU", "ecb-monetary-policy-press-conference"),
        ("EU", "ecb-president-draghi-speech"),
        ("EU", "ecb-president-lagarde-speech"),
        ("GB", "boe-interest-rate-decision"),
    }
)

# Tên tiếng Việt cho quốc gia/khu vực của tin.
COUNTRY_NAMES_VI = {
    "US": "Mỹ",
    "EU": "Khu vực euro",
    "GB": "Anh",
    "JP": "Nhật",
    "CN": "Trung Quốc",
}

# Lọc bỏ khỏi bối cảnh: đấu giá trái phiếu, dầu tồn kho EIA, giàn khoan,
# và vị thế CFTC của mọi tài sản trừ vàng.
_EXCLUDE_PATTERNS = ("auction", "crude-oil", "rig-count")

# Quy tắc chung cho mã kết thúc bằng -speech: đổi chức danh trong name tiếng Anh
# (xếp dài trước ngắn để "Fed Vice Chair for Supervision" không bị "Fed Vice Chair" ăn trước).
_SPEECH_TITLES_VI = (
    ("Fed Vice Chair for Supervision ", "Phó Chủ tịch phụ trách giám sát Fed "),
    ("Fed Vice Chairman ", "Phó Chủ tịch Fed "),
    ("Fed Vice Chair ", "Phó Chủ tịch Fed "),
    ("Fed Governor ", "thống đốc Fed "),
    ("Fed Chair ", "Chủ tịch Fed "),
    ("ECB President ", "Chủ tịch ECB "),
    ("FOMC Member ", "thành viên FOMC "),
)
_SPEECH_COUNTRY_VI = {"EU": "Khu vực euro", "CN": "Trung Quốc", "GB": "Anh", "JP": "Nhật"}

# Thứ tự ưu tiên khi nhiều tin ra cùng giờ; tin ngoài danh sách xếp theo impact.
_NEWS_PRIORITY = (
    "nonfarm-payrolls",
    "fed-interest-rate-decision",
    "consumer-price-index-yy",
    "consumer-price-index-mm",
    "consumer-price-index-ex-food-energy-mm",
    "core-pce-price-index-mm",
    "fomc-press-conference",
    "producer-price-index-mm",
    "retail-sales-mm",
    "gross-domestic-product-qq",
    "ism-manufacturing-pmi",
    "ism-non-manufacturing-pmi",
    "adp-nonfarm-employment-change",
)


def _load_json(path: Path):
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    key = (str(path), mtime)
    with _cache_lock:
        cached = _json_cache.get(key)
    if cached is not None:
        return cached
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    with _cache_lock:
        if len(_json_cache) >= 16:
            _json_cache.clear()
        _json_cache[key] = data
    return data


def calendar_events() -> list[dict]:
    """Toàn bộ lịch kinh tế (danh sách tăng dần theo t); [] nếu chưa có file."""
    data = _load_json(Path(get_settings().market_data_dir) / "calendar.json")
    return data if isinstance(data, list) else []


def news_items() -> list[dict]:
    """Sự kiện lớn đã kiểm nguồn từ app/data/events.json; [] nếu chưa có file."""
    data = _load_json(EVENTS_PATH)
    return data if isinstance(data, list) else []


def macro_series() -> dict:
    data = _load_json(Path(get_settings().market_data_dir) / "macro.json")
    return data if isinstance(data, dict) else {}


def is_excluded(event: dict) -> bool:
    """Bỏ đấu giá trái phiếu, dầu EIA, giàn khoan và CFTC trừ vàng."""
    code = str(event.get("code") or "")
    if code.startswith("cftc-") and "gold" not in code:
        return True
    return any(pattern in code for pattern in _EXCLUDE_PATTERNS)


def is_relevant(event: dict) -> bool:
    """Chỉ giữ mã trong danh sách trắng tin liên quan tới vàng.

    Dùng ở mọi nơi trả lịch (context, explain, scenarios, analysis): tin của Mỹ
    phải thuộc _RELEVANT_US, tin nước khác phải khớp cặp (quốc gia, mã) trong
    _RELEVANT_OTHER; những mã khác của lịch đều bị bỏ.
    """
    code = str(event.get("code") or "")
    if not code:
        return False
    country = str(event.get("country") or "")
    if country == "US":
        return code in _RELEVANT_US
    return (country, code) in _RELEVANT_OTHER


def country_name(code: object) -> str | None:
    """Tên tiếng Việt của quốc gia/khu vực (Mỹ, Khu vực euro, Anh, Nhật, Trung Quốc)."""
    return COUNTRY_NAMES_VI.get(str(code or ""))


def calendar_between(t0: int, t1: int) -> list[dict]:
    """Sự kiện lịch liên quan tới vàng trong khoảng [t0, t1] (gồm hai đầu)."""
    return [e for e in calendar_events() if t0 <= e.get("t", 0) <= t1 and is_relevant(e)]


def format_number(value: float, digits: int = 2) -> str:
    """Định dạng số kiểu Việt Nam: dấu phẩy thập phân, dấu chấm ngăn nhóm nghìn."""
    text = f"{value:,.{digits}f}"
    return text.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def format_event_value(event: dict, field: str) -> str | None:
    """Số liệu sự kiện dạng chuỗi đọc được, ví dụ "272 nghìn", "0,5%"."""
    value = event.get(field)
    if value is None:
        return None
    digits = int(event.get("digits") or 0)
    text = format_number(float(value), digits)
    mult = _MULT_VI.get(int(event.get("mult") or 0), "")
    unit = _UNIT_VI.get(int(event.get("unit") or 0), "")
    if unit == "%":
        return f"{text} {mult}%".strip() if mult else f"{text}%"
    suffix = " ".join(part for part in (mult, unit) if part)
    return f"{text} {suffix}".strip() if suffix else text


def _speech_title_vi(event: dict) -> str | None:
    """Tên tiếng Việt cho mã -speech: "Phát biểu của <chức danh> <tên>" kèm quốc gia."""
    name = str(event.get("name") or "").strip()
    if not name:
        return None
    lowered = name.lower()
    if lowered.endswith(" speech"):
        name = name[: -len(" speech")].strip()
    for prefix, vietnamese in _SPEECH_TITLES_VI:
        if name.startswith(prefix):
            name = vietnamese + name[len(prefix) :]
            break
    country = _SPEECH_COUNTRY_VI.get(str(event.get("country") or ""))
    if country:
        name = f"{name} ({country})"
    return f"Phát biểu của {name}"


def event_title(event: dict) -> str:
    """Tiêu đề hiển thị: bảng tiếng Việt (ưu tiên cặp mã+nước), quy tắc -speech, rồi tên gốc.

    Mục events.json không có "code" nên dùng thẳng trường "title" đã viết tiếng Việt.
    """
    code = str(event.get("code") or "")
    if not code:
        return str(event.get("title") or event.get("name") or "")
    country = str(event.get("country") or "")
    named = EVENT_NAMES_VI.get(f"{code}|{country}") or EVENT_NAMES_VI.get(code)
    if named is None and code.endswith("-speech"):
        named = _speech_title_vi(event)
    return named or str(event.get("name") or code)


def pick_key_event(events: list[dict]) -> dict | None:
    """Chọn tin đại diện khi nhiều tin ra cùng giờ: theo danh sách ưu tiên, còn lại theo impact.

    Mục events.json (không có code/impact) xếp sau mọi tin của lịch kinh tế.
    """
    if not events:
        return None

    def rank(event: dict) -> tuple[int, int]:
        code = str(event.get("code") or "")
        if code in _NEWS_PRIORITY:
            return (0, _NEWS_PRIORITY.index(code))
        if event.get("impact") is not None:
            return (1, -int(event["impact"]))
        return (2, 0)

    return min(events, key=rank)


def format_previous(event: dict) -> str | None:
    """Kỳ trước đã định dạng: lấy số đã chỉnh (revised) nếu có, không thì previous."""
    value = event.get("revised")
    if value is None:
        value = event.get("previous")
    if value is None:
        return None
    return format_event_value({**event, "previous": value}, "previous")


def actual_previous_str(event: dict) -> str | None:
    """Chuỗi "(thực tế 261 nghìn, kỳ trước 263 nghìn)" khi tin có cả hai số này.

    Số "dự báo" trong lịch MT5 là ước tính của MetaQuotes, sai rất xa mức đồng
    thuận thị trường, nên mọi câu văn chỉ dùng thực tế và kỳ trước.
    """
    actual = format_event_value(event, "actual")
    previous = format_previous(event)
    if actual is None or previous is None:
        return None
    return f"(thực tế {actual}, kỳ trước {previous})"


def gold_move(timeframe: str, event_t: int) -> float | None:
    """Biến động giá trong nến chứa tin: giá đóng trừ giá mở của nến đó (USD)."""
    rows = market_data.real_rows(timeframe)
    if not rows:
        return None
    index = market_data.index_at(timeframe, event_t)
    if index is None:
        return None
    bar = rows[index]
    if not bar[0] <= event_t < bar[0] + TF_SECONDS[timeframe]:
        return None
    return round(bar[4] - bar[1], 2)


def _bar_index(timeframe: str, anchor_t: int, event_t: int) -> int | None:
    """Số nến thật từ nến đầu tiên có t >= anchor_t tới nến chứa tin; None nếu tin ngoài vùng.

    Đếm bằng chỉ số nến (index_at + bisect), không chia thời gian, vì giữa hai nến
    có thể cách nhau cuối tuần hoặc ngày nghỉ.
    """
    rows = market_data.real_rows(timeframe)
    if not rows:
        return None
    index = market_data.index_at(timeframe, event_t)
    if index is None:
        return None
    bar_t = rows[index][0]
    if bar_t < anchor_t or event_t >= bar_t + TF_SECONDS[timeframe]:
        return None
    first = bisect_left(rows, anchor_t, key=lambda row: row[0])
    return index - first


def calendar_item(event: dict, timeframe: str, anchor_t: int | None = None) -> dict:
    """Một mục lịch đã định dạng cho người dùng (tiêu đề Việt, số kiểu Việt)."""
    item = {
        "t": event["t"],
        "title": event_title(event),
        "country": event.get("country"),
        "country_name": country_name(event.get("country")),
        "impact": event.get("impact"),
        "actual": format_event_value(event, "actual"),
        "previous": format_previous(event),
        "gold_move": gold_move(timeframe, event["t"]),
    }
    if anchor_t is not None:
        item["bar_index"] = _bar_index(timeframe, anchor_t, event["t"])
    return item


def iso_to_epoch(text: str) -> int | None:
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def news_between(t0: int, t1: int) -> list[dict]:
    """Mục events.json giao với khoảng [t0, t1], giữ nguyên trường gốc."""
    out = []
    for item in news_items():
        start = iso_to_epoch(item.get("from", ""))
        end = iso_to_epoch(item.get("to", ""))
        if start is None or end is None:
            continue
        if end >= t0 and start <= t1:
            out.append(item)
    return out


def _macro_point(points, day: str) -> dict:
    """Giá trị gần nhất trước hoặc bằng `day` và thay đổi so với 5 điểm trước đó."""
    empty = {"date": None, "value": None, "change": None}
    if not points:
        return empty
    upto = [p for p in points if p[0] <= day]
    if not upto:
        return empty
    date, value = upto[-1]
    change = round(value - upto[-6][1], 3) if len(upto) >= 6 else None
    return {"date": date, "value": round(float(value), 3), "change": change}


def macro_at(day: str) -> dict:
    """Lợi suất thực (DFII10) và chỉ số USD (DTWEXBGS) tại một ngày "YYYY-MM-DD"."""
    series = macro_series()
    return {
        "real_yield": _macro_point(series.get("DFII10"), day),
        "dxy": _macro_point(series.get("DTWEXBGS"), day),
    }


def calendar_coverage() -> dict:
    """Giờ của sự kiện có số liệu thực tế cuối cùng, để UI ghi "kho tin cập nhật tới"."""
    events = calendar_events()
    latest = max((e["t"] for e in events if e.get("actual") is not None), default=None)
    return {"calendar_to": latest, "has_calendar": bool(events)}


def build_context(timeframe: str, t_from: int, t_to: int) -> dict:
    """Bối cảnh cho khoảng [t_from, t_to]: lịch kinh tế + sự kiện lớn + vĩ mô."""
    if timeframe not in TF_SECONDS:
        raise ValueError(f"Khung thời gian không hỗ trợ: {timeframe}")
    calendar = [
        calendar_item(event, timeframe, anchor_t=t_from)
        for event in calendar_events()
        if t_from <= event.get("t", 0) <= t_to and is_relevant(event)
    ]
    day = datetime.fromtimestamp(t_from, tz=timezone.utc).strftime("%Y-%m-%d")
    return {
        "calendar": calendar,
        "news": news_between(t_from, t_to),
        "macro": macro_at(day),
    }


def local_time_str(ts: int) -> str:
    """Giờ Việt Nam (UTC+7) dạng "HH:MM ngày DD/MM" để đưa vào câu giải thích."""
    local = datetime.fromtimestamp(ts, tz=timezone.utc) + timedelta(hours=7)
    return f"{local:%H:%M} ngày {local:%d/%m}"
