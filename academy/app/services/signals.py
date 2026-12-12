"""Đề luyện tín hiệu dựng từ kho mẫu thật (drills.json) và nến thật XAU/USD.

Kho đề do ``python -m app.build_drills`` quét từ lịch sử giá thật (xem
``app.services.drill_pool``). Ở đây KHÔNG sinh nến ở bất kỳ đâu: đề trỏ tới một
mẫu có thật, nến hiển thị và đoạn tương lai cắt trực tiếp từ dữ liệu thật.
Thiếu drills.json hoặc thiếu nến thật → DataUnavailable (API trả 503).
"""

import hashlib
import json
import random
import threading
from bisect import bisect_left
from pathlib import Path

from app.config import get_settings
from app.services.market_data import (
    MIN_SPREAD,
    DataUnavailable,
    real_rows,
)

BARS_IN_DRILL = 100  # số nến bối cảnh, nến tín hiệu là nến cuối
FUTURE_BARS = 60  # số nến tương lai dùng để chấm điểm
DRILLS_NAME = "drills.json"

# Cache nội dung drills.json theo (đường dẫn, mtime): file mới thì nạp lại.
_drills_cache: dict[tuple[str, float], dict] = {}
_cache_lock = threading.Lock()

# Thông tin hiển thị cho từng loại mẫu; explanation/checklist khớp định nghĩa
# trong THIET-KE-V2.md mục "Luyện tín hiệu".
TYPE_INFO: dict[str, dict] = {
    "breakout_retest": {
        "name": "Phá vỡ và test lại",
        "bias": "long",
        "description": (
            "Kháng cự từng chặn giá ít nhất hai lần bị nến đóng cửa vượt qua, "
            "rồi giá quay về test lại và vẫn giữ trên mức — mẫu mua sau cú phá vỡ thật."
        ),
        "explanation": (
            "Kháng cự {level} USD là đỉnh pivot đã được test lại bởi một đỉnh khác "
            "cách nhau dưới 0,3 ATR. Nến phá vỡ đóng cửa trên mức thêm 0,2 ATR, "
            "các nến giữa đỉnh và cú phá đều đóng dưới mức cộng 0,1 ATR, và từ lúc "
            "phá tới nay chưa nến nào đóng dưới mức trừ 0,1 ATR. Nến hiện tại chạm "
            "vùng trên mức không quá 0,3 ATR, đóng cửa trên mức và là nến xanh — "
            "đúng cấu trúc test lại thành công."
        ),
        "checklist": [
            "Kháng cự là đỉnh pivot (đã có 3 nến xác nhận), từng được test ở gần đúng giá cũ.",
            "Nến phá vỡ nằm trong 12 nến gần nhất, đóng cửa trên mức thêm 0,2 ATR.",
            "Từ nến phá vỡ tới nay không nến nào đóng cửa dưới mức trừ 0,1 ATR.",
            "Nến tín hiệu chạm vùng mức + 0,3 ATR, đóng trên mức và đóng trên giá mở.",
        ],
    },
    "pinbar_support": {
        "name": "Pin bar tại hỗ trợ",
        "bias": "long",
        "description": (
            "Nến bóng dưới rất dài (từ 2 lần thân, chiếm 60% biên) chạm vùng hỗ trợ "
            "tạo bởi ít nhất hai đáy pivot gần nhau rồi đóng cửa trở lại phía trên."
        ),
        "explanation": (
            "Vùng hỗ trợ {level} USD được tạo bởi ít nhất hai đáy pivot cách nhau "
            "dưới 0,4 ATR. Nến hiện tại có bóng dưới dài tối thiểu 2 lần thân và "
            "chiếm 60% chiều dài nến, chọc xuống chạm vùng hỗ trợ (cách mức không "
            "quá 0,2 ATR) nhưng đóng cửa trở lại phía trên. Bóng dài cho thấy phe "
            "bán đã đẩy giá xuống nhưng không giữ được mức giá đó."
        ),
        "checklist": [
            "Hỗ trợ là vùng có ít nhất hai đáy pivot cách nhau dưới 0,4 ATR.",
            "Bóng dưới của nến dài tối thiểu 2 lần thân và 60% chiều dài nến.",
            "Bóng trên không vượt 25% chiều dài nến; biên nến từ 0,8 ATR trở lên.",
            "Nến chạm vùng hỗ trợ (low trong vòng 0,2 ATR quanh mức) và đóng trên mức.",
        ],
    },
    "pinbar_resistance": {
        "name": "Pin bar tại kháng cự",
        "bias": "short",
        "description": (
            "Nến bóng trên rất dài (từ 2 lần thân, chiếm 60% biên) chạm vùng kháng cự "
            "tạo bởi ít nhất hai đỉnh pivot gần nhau rồi đóng cửa trở lại phía dưới."
        ),
        "explanation": (
            "Vùng kháng cự {level} USD được tạo bởi ít nhất hai đỉnh pivot cách nhau "
            "dưới 0,4 ATR. Nến hiện tại có bóng trên dài tối thiểu 2 lần thân và "
            "chiếm 60% chiều dài nến, chọc lên chạm vùng kháng cự (cách mức không "
            "quá 0,2 ATR) nhưng đóng cửa trở lại phía dưới. Bóng dài cho thấy phe "
            "mua đã đẩy giá lên nhưng không giữ được mức giá đó."
        ),
        "checklist": [
            "Kháng cự là vùng có ít nhất hai đỉnh pivot cách nhau dưới 0,4 ATR.",
            "Bóng trên của nến dài tối thiểu 2 lần thân và 60% chiều dài nến.",
            "Bóng dưới không vượt 25% chiều dài nến; biên nến từ 0,8 ATR trở lên.",
            "Nến chạm vùng kháng cự (high trong vòng 0,2 ATR quanh mức) và đóng dưới mức.",
        ],
    },
    "rsi_bull_divergence": {
        "name": "Phân kỳ tăng RSI",
        "bias": "long",
        "description": (
            "Đáy pivot sau thấp hơn đáy trước ít nhất 0,1 ATR nhưng RSI tại đáy sau "
            "lại cao hơn từ 4 điểm, với RSI cũ dưới 35 — lực bán yếu đi."
        ),
        "explanation": (
            "Hai đáy pivot gần nhất cách nhau {gap} nến: đáy sau thấp hơn đáy trước "
            "(giá {level} USD) nhưng RSI đã nhô lên từ {rsi1} lên {rsi2} điểm, trong "
            "khi RSI tại đáy cũ còn dưới 35. Giá lập đáy mới thấp hơn trong khi chỉ "
            "báo động lượng không xác nhận — đây là phân kỳ tăng theo sách. Nến "
            "hiện tại đóng cửa xanh xác nhận cú bật."
        ),
        "checklist": [
            "Hai đáy pivot gần nhất, đáy sau cách nến tín hiệu đúng 3 nến.",
            "Hai đáy cách nhau 8–50 nến; đáy sau thấp hơn ít nhất 0,1 ATR.",
            "RSI tại đáy sau cao hơn đáy trước từ 4 điểm trở lên.",
            "RSI tại đáy cũ dưới 35 (vùng quá bán) và nến tín hiệu đóng trên giá mở.",
        ],
    },
    "rsi_bear_divergence": {
        "name": "Phân kỳ giảm RSI",
        "bias": "short",
        "description": (
            "Đỉnh pivot sau cao hơn đỉnh trước ít nhất 0,1 ATR nhưng RSI tại đỉnh sau "
            "lại thấp hơn từ 4 điểm, với RSI cũ trên 65 — lực mua yếu đi."
        ),
        "explanation": (
            "Hai đỉnh pivot gần nhất cách nhau {gap} nến: đỉnh sau cao hơn đỉnh trước "
            "(giá {level} USD) nhưng RSI đã tụt từ {rsi1} xuống {rsi2} điểm, trong "
            "khi RSI tại đỉnh cũ còn trên 65. Giá lập đỉnh mới cao hơn trong khi chỉ "
            "báo động lượng không xác nhận — đây là phân kỳ giảm theo sách. Nến "
            "hiện tại đóng cửa đỏ xác nhận cú quay xuống."
        ),
        "checklist": [
            "Hai đỉnh pivot gần nhất, đỉnh sau cách nến tín hiệu đúng 3 nến.",
            "Hai đỉnh cách nhau 8–50 nến; đỉnh sau cao hơn ít nhất 0,1 ATR.",
            "RSI tại đỉnh sau thấp hơn đỉnh trước từ 4 điểm trở lên.",
            "RSI tại đỉnh cũ trên 65 (vùng quá mua) và nến tín hiệu đóng dưới giá mở.",
        ],
    },
    "ema_pullback_up": {
        "name": "Kéo về EMA trong xu hướng tăng",
        "bias": "long",
        "description": (
            "EMA20 trên EMA50 suốt 20 nến, EMA50 nghiêng lên rõ (trên 0,5 ATR trong "
            "20 nến); giá từng dạt xa EMA20 rồi kéo về chạm đường EMA và bật lên."
        ),
        "explanation": (
            "Xu hướng tăng lành mạnh: EMA20 nằm trên EMA50 suốt 20 nến và EMA50 đã "
            "đi lên hơn 0,5 ATR so với 20 nến trước. Trong 5 nến gần nhất giá từng "
            "đóng cửa cao hơn EMA20 ít nhất 0,8 ATR, sau đó kéo về chạm EMA20 tại "
            "{level} USD (low không thủng sâu về EMA50). Nến hiện tại đóng cửa trở "
            "lại trên EMA20 và trên giá mở — điểm mua theo sóng xu hướng."
        ),
        "checklist": [
            "EMA20 trên EMA50 suốt 20 nến; EMA50 tăng hơn 0,5 ATR trong 20 nến.",
            "Trong 5 nến trước có nến đóng cửa cao hơn EMA20 ít nhất 0,8 ATR.",
            "Nến tín hiệu chạm EMA20 (low trong vòng 0,1 ATR) nhưng không thủng sâu về EMA50.",
            "Nến đóng cửa trên EMA20 và trên giá mở.",
        ],
    },
    "ema_pullback_down": {
        "name": "Hồi về EMA trong xu hướng giảm",
        "bias": "short",
        "description": (
            "EMA20 dưới EMA50 suốt 20 nến, EMA50 nghiêng xuống rõ (dưới −0,5 ATR trong "
            "20 nến); giá từng dạt xa EMA20 rồi hồi lên chạm đường EMA và quay xuống."
        ),
        "explanation": (
            "Xu hướng giảm lành mạnh: EMA20 nằm dưới EMA50 suốt 20 nến và EMA50 đã "
            "đi xuống hơn 0,5 ATR so với 20 nến trước. Trong 5 nến gần nhất giá từng "
            "đóng cửa thấp hơn EMA20 ít nhất 0,8 ATR, sau đó hồi lên chạm EMA20 tại "
            "{level} USD (high không vọt sâu về EMA50). Nến hiện tại đóng cửa trở "
            "lại dưới EMA20 và dưới giá mở — điểm bán theo sóng xu hướng."
        ),
        "checklist": [
            "EMA20 dưới EMA50 suốt 20 nến; EMA50 giảm hơn 0,5 ATR trong 20 nến.",
            "Trong 5 nến trước có nến đóng cửa thấp hơn EMA20 ít nhất 0,8 ATR.",
            "Nến tín hiệu chạm EMA20 (high trong vòng 0,1 ATR) nhưng không vọt sâu về EMA50.",
            "Nến đóng cửa dưới EMA20 và dưới giá mở.",
        ],
    },
    "macd_cross": {
        "name": "Giao cắt MACD tăng",
        "bias": "long",
        "description": (
            "Histogram MACD âm suốt 8 nến rồi chuyển dương tại nến tín hiệu, trong "
            "khi đường MACD còn dưới 0 — động lượng đổi chiều từ mức giá thấp."
        ),
        "explanation": (
            "Histogram MACD đã âm liên tục 8 nến trước đó, tức đợt giảm vừa đi qua. "
            "Tại nến tín hiệu histogram chuyển sang dương lần đầu (đường MACD cắt "
            "lên trên đường tín hiệu), trong khi đường MACD còn dưới 0 nên giá chưa "
            "đi xa khỏi vùng đáy. Nến tín hiệu đóng cửa xanh — cấu trúc giao cắt "
            "MACD tăng đúng theo sách."
        ),
        "checklist": [
            "Histogram MACD âm liên tục 8 nến trước nến tín hiệu.",
            "Histogram tại nến tín hiệu chuyển sang dương.",
            "Đường MACD còn dưới 0 (chưa đu theo đợt tăng).",
            "Nến tín hiệu đóng cửa trên giá mở.",
        ],
    },
    "bollinger_squeeze_break": {
        "name": "Bóp nén Bollinger rồi bung lên",
        "bias": "long",
        "description": (
            "Độ rộng dải Bollinger nằm trong nhóm hẹp nhất (15%) của 120 nến, rồi "
            "nến tín hiệu đóng cửa trên dải trên với thân chiếm 60% biên."
        ),
        "explanation": (
            "Trước đó biến động co hẹp dần: độ rộng dải Bollinger tại nến trước nằm "
            "trong nhóm 15% hẹp nhất của 120 nến — thị trường đang tích lũy. Nến "
            "hiện tại đóng cửa trên dải trên ({level} USD) với thân chiếm tối thiểu "
            "60% biên nến, tức giá bung ra bằng thân thật chứ không chỉ râu nến. "
            "Biến động thấp trước đó cũng giúp đặt SL sát hơn."
        ),
        "checklist": [
            "Độ rộng dải Bollinger tại nến trước thuộc nhóm 15% hẹp nhất của 120 nến.",
            "Nến tín hiệu đóng cửa trên dải trên.",
            "Thân nến chiếm tối thiểu 60% chiều dài nến.",
            "Đặt SL dưới giữa dải hoặc đáy nến bung; mục tiêu 2–3 ATR.",
        ],
    },
    "false_breakout": {
        "name": "Phá vỡ giả (bẫy phá vỡ)",
        "bias": "short",
        "description": (
            "Nến chọc qua mức đỉnh/đáy pivot cũ trong 3 nến gần nhất nhưng không "
            "giữ được, nến tín hiệu đóng cửa quay trở lại phía trong — bẫy phá vỡ."
        ),
        "explanation": (
            "Mức {level} USD là đỉnh/đáy pivot đã được test ít nhất hai lần. Một "
            "nến trong 3 nến gần nhất chọc qua mức (đóng ngoài vùng cũ hơn 0,1 ATR) "
            "nhưng nến tín hiệu đóng cửa quay trở lại trong vùng, lệch quá 0,1 ATR "
            "về phía ngược và đóng ngược hướng nến chọc. Đây là bẫy phá vỡ: người "
            "đu theo cú chọc giá dễ bị kẹt, cẩn thận đọc theo sách là đứng ngoài "
            "hoặc giao dịch ngược hướng cú chọc."
        ),
        "checklist": [
            "Mức là đỉnh/đáy pivot có thêm pivot khác cách nhau dưới 0,3 ATR.",
            "Có nến chọc qua mức trong 3 nến trước (đóng ngoài vùng cũ 0,1 ATR).",
            "Nến tín hiệu đóng cửa trở lại trong vùng, lệch quá 0,1 ATR, ngược hướng nến chọc.",
            "Nếu giao dịch ngược: SL ngoài đỉnh/đáy bẫy (khoảng 1,5 ATR), mục tiêu 2–3 ATR.",
        ],
    },
    "choppy_no_trade": {
        "name": "Thị trường nhiễu — đứng ngoài",
        "bias": "none",
        "description": (
            "Hệ số hiệu quả Kaufman 40 nến dưới 0,12, EMA20 và EMA50 dính nhau "
            "(dưới 0,3 ATR), biên 40 nến dưới 6 ATR — không có lợi thế, đứng ngoài."
        ),
        "explanation": (
            "Giá đi ngang kiểu nhiễu: hệ số hiệu quả Kaufman trên 40 nến dưới 0,12, "
            "tức giá gần như không di chuyển thực so với tổng độ rung lắc. EMA20 "
            "và EMA50 cách nhau dưới 0,3 ATR, biên dao động 40 nến dưới 6 ATR. Trong "
            "trạng thái này các tín hiệu mua/bán liên tục mâu thuẫn và SL dễ bị quét "
            "bởi nhịp rung — lựa chọn đúng theo sách là đứng ngoài chờ thị trường "
            "chọn hướng."
        ),
        "checklist": [
            "Hệ số hiệu quả Kaufman 40 nến dưới 0,12.",
            "EMA20 và EMA50 cách nhau dưới 0,3 ATR.",
            "Biên dao động 40 nến dưới 6 ATR.",
            "Không có mẫu giao dịch nào khác xuất hiện tại nến này.",
        ],
    },
}

TYPE_ORDER = tuple(TYPE_INFO)


def signal_type_ids() -> list[str]:
    return list(TYPE_ORDER)


def list_signal_types() -> list[dict]:
    return [
        {
            "id": type_id,
            "name": meta["name"],
            "description": meta["description"],
            "bias": meta["bias"],
        }
        for type_id, meta in TYPE_INFO.items()
    ]


def clear_cache() -> None:
    """Xóa cache drills.json (dùng khi test hoặc sau khi quét lại kho đề)."""
    with _cache_lock:
        _drills_cache.clear()


def load_drills() -> dict:
    """Nội dung drills.json (cache theo mtime); DataUnavailable nếu chưa có/không đọc được."""
    path = Path(get_settings().market_data_dir) / DRILLS_NAME
    try:
        mtime = path.stat().st_mtime
    except OSError as error:
        raise DataUnavailable(
            "Chưa có kho đề luyện (drills.json). Hãy chạy python -m app.build_drills."
        ) from error
    key = (str(path), mtime)
    with _cache_lock:
        cached = _drills_cache.get(key)
    if cached is not None:
        return cached
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise DataUnavailable("Kho đề luyện (drills.json) không đọc được.") from error
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise DataUnavailable("Kho đề luyện (drills.json) không đúng định dạng.")
    with _cache_lock:
        if len(_drills_cache) >= 8:
            _drills_cache.clear()
        _drills_cache[key] = data
    return data


def _fmt_price(value: float) -> str:
    """Số kiểu Việt Nam: 2.650,35."""
    text = f"{value:,.2f}"
    return text.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _drill_id(item: dict) -> str:
    """ID tất định dạng m-<số>, không lộ tên loại."""
    raw = f"{item['type']}|{item['timeframe']}|{item['t']}".encode("utf-8")
    number = int(hashlib.sha256(raw).hexdigest()[:12], 16) % 1_000_000_000
    return f"m-{number}"


def _row_dict(row: tuple) -> dict:
    t, o, h, low, c, v, spread = row
    return {
        "t": int(t),
        "o": o,
        "h": h,
        "l": low,
        "c": c,
        "v": v,
        "s": round(max(spread, MIN_SPREAD), 2),
    }


def _index_of_t(rows: list[tuple], ts: int) -> int | None:
    index = bisect_left(rows, ts, key=lambda row: row[0])
    if index < len(rows) and rows[index][0] == ts:
        return index
    return None


def _stats_of(pool: dict, type_id: str) -> dict:
    raw = pool.get("stats", {}).get(type_id) or {}
    return {
        "n": int(raw.get("n") or 0),
        "win_pct": raw.get("win_pct"),
        "avg_r": raw.get("avg_r"),
        "baseline_win_pct": raw.get("baseline_win_pct"),
    }


def _zone_of(detail: dict, bars: list[dict]) -> dict:
    signal_index = len(bars) - 1
    back = int(detail.get("zone_from") or 0)
    from_index = max(0, signal_index - back)
    zone_bars = bars[from_index : signal_index + 1]
    return {
        "from_index": from_index,
        "to_index": signal_index,
        "price_low": min(bar["l"] for bar in zone_bars),
        "price_high": max(bar["h"] for bar in zone_bars),
    }


_DETAIL_MISSING = (
    "Mẫu đề luyện thiếu số liệu để tạo lời giải thích; hãy chạy lại python -m app.build_drills."
)


def _explanation_of(item: dict) -> str:
    meta = TYPE_INFO[item["type"]]
    detail = item.get("detail") or {}
    values: dict[str, object] = {}
    if "{level}" in meta["explanation"]:
        level = item.get("level")
        if level is None:
            raise DataUnavailable(_DETAIL_MISSING)
        values["level"] = _fmt_price(float(level))
    if "{gap}" in meta["explanation"]:
        gap, rsi1, rsi2 = detail.get("gap"), detail.get("rsi1"), detail.get("rsi2")
        if gap is None or rsi1 is None or rsi2 is None:
            raise DataUnavailable(_DETAIL_MISSING)
        values["gap"] = int(gap)
        values["rsi1"] = rsi1
        values["rsi2"] = rsi2
    return meta["explanation"].format(**values)


def _drill_from_item(item: dict, pool: dict) -> dict:
    timeframe = item["timeframe"]
    meta = TYPE_INFO.get(item["type"])
    if meta is None:
        raise DataUnavailable("Kho đề luyện chứa loại mẫu không nhận diện được.")
    rows = real_rows(timeframe)
    if not rows:
        raise DataUnavailable(f"Chưa có dữ liệu giá XAU/USD cho khung {timeframe}.")
    ts = int(item["t"])
    index = _index_of_t(rows, ts)
    if index is None or index + 1 < BARS_IN_DRILL:
        raise DataUnavailable("Nến thật cho đề luyện không còn đủ dữ liệu quá khứ.")
    if len(rows) - index - 1 < FUTURE_BARS:
        raise DataUnavailable("Nến thật cho đề luyện không còn đủ dữ liệu tương lai.")
    detail = item.get("detail") or {}
    atr_value = float(detail.get("atr") or 0.0)
    if atr_value <= 0:
        raise DataUnavailable("Mẫu đề luyện thiếu ATR.")
    bars = [_row_dict(row) for row in rows[index - BARS_IN_DRILL + 1 : index + 1]]
    future = [_row_dict(row) for row in rows[index + 1 : index + FUTURE_BARS + 1]]
    return {
        "id": _drill_id(item),
        "type": item["type"],
        "name": meta["name"],
        "timeframe": timeframe,
        "bars": bars,
        "future": future,
        "signal_index": len(bars) - 1,
        "atr": round(atr_value, 4),
        "correct": item["dir"],
        "zone": _zone_of(detail, bars),
        "explanation": _explanation_of(item),
        "checklist": list(meta["checklist"]),
        "time": ts,
        "stats": _stats_of(pool, item["type"]),
        "spread": round(max(rows[index][6], MIN_SPREAD), 2),
    }


def build_drill(type_id: str, seed: int) -> dict:
    """Một đề luyện: chọn mẫu từ drills.json, cắt nến thật quanh mẫu đó.

    Với type="random": chọn loại đều nhau (trong các loại đang có mẫu) rồi
    chọn mẫu theo seed. Cùng seed luôn ra cùng đề.
    """
    pool = load_drills()
    items = pool["items"]
    if type_id == "random":
        available = sorted({item["type"] for item in items if item["type"] in TYPE_INFO})
        if not available:
            raise DataUnavailable("Kho đề luyện trống, chưa có mẫu nào.")
        type_id = available[random.Random(f"random|{seed}").randrange(len(available))]
    meta = TYPE_INFO.get(type_id)
    if meta is None:
        raise KeyError(type_id)
    mine = [item for item in items if item.get("type") == type_id]
    if not mine:
        raise DataUnavailable(f"Chưa có mẫu nào cho loại “{meta['name']}” trong kho đề.")
    rng = random.Random(f"{type_id}|{seed}")
    item = mine[rng.randrange(len(mine))]
    return _drill_from_item(item, pool)
