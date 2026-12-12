"""Quét lịch sử giá thật để dựng kho đề luyện tín hiệu (drills.json).

Chạy: ``python -m app.build_drills`` (đọc MARKET_DATA_DIR, ghi drills.json vào đó).

Quét H1, H4 từ 2013 và M15 từ 2022-09 bằng các hàm dò mẫu trong
``app.services.drill_pool``; cần 130 nến trước và 60 nến sau mỗi điểm tín hiệu;
cùng loại cách nhau tối thiểu 12 nến. Thống kê (tỷ lệ thắng, R trung bình,
baseline vào lệnh ngẫu nhiên cùng chiều) tính trên TOÀN BỘ mẫu tìm được; kho
đề chỉ giữ tối đa 200 mẫu mỗi loại, chọn cách đều theo thời gian.
"""

import json
import os
import time
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path

from app.config import get_settings
from app.services import drill_pool, market_data

TIMEFRAMES = ("H1", "H4", "M15")
# M15 chỉ có dữ liệu từ 2022-09; H1, H4 dùng từ PRACTICE_START (2013-01-01).
M15_START = 1661990400
MIN_BARS_BEFORE = 130
MIN_BARS_AFTER = 60
GAP_BARS = 12  # hai mẫu cùng loại cách nhau ít nhất 12 nến
BASELINE_STEP = 12  # khoảng cách nến vào của đường cơ sở
MAX_PER_TYPE = 200
DRILLS_NAME = "drills.json"


def _row_time(row: tuple) -> int:
    return row[0]


def _trade_outcome(
    rows: list[tuple], i: int, atr_value: float, direction: int, spread: float
) -> tuple[bool, float]:
    """Kết quả giả định vào lệnh ở giá đóng nến i (mua cộng spread).

    SL 1,5A, TP 3A, tối đa 60 nến; cùng nến chạm cả hai thì tính SL trước.
    Trả (thắng, R); chưa phân xử trong 60 nến thì tính R theo giá đóng cuối.
    """
    entry = rows[i][4] + (spread if direction > 0 else 0.0)
    sl = entry - direction * 1.5 * atr_value
    tp = entry + direction * 3.0 * atr_value
    end = min(i + MIN_BARS_AFTER, len(rows) - 1)
    for j in range(i + 1, end + 1):
        high, low = rows[j][2], rows[j][3]
        hit_sl = low <= sl if direction > 0 else high >= sl
        hit_tp = high >= tp if direction > 0 else low <= tp
        if hit_sl:
            return False, -1.0
        if hit_tp:
            return True, 2.0
    close = rows[end][4]
    return False, direction * (close - entry) / (1.5 * atr_value)


def _make_sample(timeframe: str, rows: list[tuple], i: int, type_id: str, match: dict) -> dict:
    """Mẫu thô dùng nội bộ: đủ thông tin để thống kê và ghi đề."""
    detail = match["detail"]
    sample = {
        "type": type_id,
        "timeframe": timeframe,
        "t": rows[i][0],
        "dir": match["dir"],
        "atr": round(float(detail["atr"]), 4),
        "zone_from": i - int(detail["zone_from"]),
        "level": match.get("level"),
        "direction": {"buy": 1, "sell": -1}.get(match["dir"]),
        # giữ lại các số phụ của mẫu (rsi1, rsi2, gap, ...) cho phần giải thích
        "extra": {key: value for key, value in detail.items() if key not in ("atr", "zone_from")},
    }
    if sample["direction"]:
        win, r = _trade_outcome(rows, i, sample["atr"], sample["direction"], rows[i][6])
        sample["win"] = win
        sample["r"] = r
    return sample


def _scan_timeframe(timeframe: str, rows: list[tuple]) -> tuple[list[dict], dict[int, float]]:
    """Quét một khung: trả (mẫu tìm thấy, baseline theo chiều ±1)."""
    start_ts = M15_START if timeframe == "M15" else market_data.PRACTICE_START
    rows = rows[bisect_left(rows, start_ts, key=_row_time) :]
    if len(rows) < MIN_BARS_BEFORE + MIN_BARS_AFTER + 1:
        return [], {}
    ctx = drill_pool.make_context(rows)
    last_index: dict[str, int] = {}
    samples: list[dict] = []
    for i in range(MIN_BARS_BEFORE, len(rows) - MIN_BARS_AFTER):
        fired = []
        for type_id, detect in drill_pool.DIRECTIONAL_PATTERNS:
            match = detect(ctx, i)
            if match is not None:
                fired.append((type_id, match))
        # choppy chỉ nhận khi không mẫu nào khác xuất hiện tại cùng nến.
        if not fired:
            chop = drill_pool.detect_choppy(ctx, i)
            if chop is not None:
                fired.append(("choppy_no_trade", chop))
        for type_id, match in fired:
            if i - last_index.get(type_id, -(GAP_BARS + 1)) < GAP_BARS:
                continue
            last_index[type_id] = i
            samples.append(_make_sample(timeframe, rows, i, type_id, match))
    baseline: dict[int, float] = {}
    for direction in (1, -1):
        total = wins = 0
        for i in range(MIN_BARS_BEFORE, len(rows) - MIN_BARS_AFTER, BASELINE_STEP):
            atr_value = ctx.atr14[i]
            if not atr_value:
                continue
            win, _r = _trade_outcome(rows, i, float(atr_value), direction, rows[i][6])
            total += 1
            wins += win
        if total:
            baseline[direction] = 100.0 * wins / total
    return samples, baseline


def _select_evenly(samples: list[dict], limit: int) -> list[dict]:
    """Chọn tối đa `limit` mẫu cách đều theo thời gian (danh sách đã sắp theo t)."""
    ordered = sorted(samples, key=lambda s: s["t"])
    if len(ordered) <= limit:
        return ordered
    chosen = []
    for k in range(limit):
        position = round(k * (len(ordered) - 1) / (limit - 1))
        candidate = ordered[position]
        if not chosen or candidate is not chosen[-1]:
            chosen.append(candidate)
    return chosen


def _to_item(sample: dict) -> dict:
    """Mẫu thô → mục drills.json đúng hợp đồng {type,timeframe,t,dir,level?,detail}."""
    detail = {"atr": sample["atr"], "zone_from": sample["zone_from"], **sample["extra"]}
    item = {
        "type": sample["type"],
        "timeframe": sample["timeframe"],
        "t": sample["t"],
        "dir": sample["dir"],
        "detail": detail,
    }
    if sample.get("level") is not None:
        item["level"] = round(float(sample["level"]), 4)
    return item


def _write_json(path: Path, data: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
        newline="\n",
    )
    os.replace(temporary, path)


def run() -> dict:
    """Quét toàn bộ khung, ghi drills.json, in bảng thống kê; trả tổng kết."""
    started = time.monotonic()
    all_samples: list[dict] = []
    baselines: dict[tuple[str, int], float] = {}
    scanned: list[str] = []
    for timeframe in TIMEFRAMES:
        rows = market_data.real_rows(timeframe)
        if not rows:
            print(f"Bỏ qua {timeframe}: chưa có dữ liệu giá thật.")
            continue
        samples, baseline = _scan_timeframe(timeframe, rows)
        all_samples.extend(samples)
        for direction, pct in baseline.items():
            baselines[(timeframe, direction)] = pct
        scanned.append(timeframe)
        print(f"Đã quét {timeframe}: {len(rows)} nến, {len(samples)} mẫu.")

    by_type: dict[str, list[dict]] = defaultdict(list)
    for sample in all_samples:
        by_type[sample["type"]].append(sample)

    items: list[dict] = []
    stats: dict[str, dict] = {}
    for type_id in drill_pool.PATTERN_IDS:
        samples = by_type.get(type_id, [])
        if not samples:
            continue
        items.extend(_to_item(sample) for sample in _select_evenly(samples, MAX_PER_TYPE))
        directional = [s for s in samples if s["direction"]]
        if directional:
            n = len(directional)
            wins = sum(1 for s in directional if s["win"])
            r_sum = sum(s["r"] for s in directional)
            base_sum = sum(
                baselines.get((s["timeframe"], s["direction"]), 0.0) for s in directional
            )
            stats[type_id] = {
                "n": n,
                "win_pct": round(100.0 * wins / n, 1),
                "avg_r": round(r_sum / n, 3),
                "baseline_win_pct": round(base_sum / n, 1),
            }
        else:  # choppy_no_trade: không có lệnh, không có tỷ lệ thắng
            stats[type_id] = {
                "n": len(samples),
                "win_pct": None,
                "avg_r": None,
                "baseline_win_pct": None,
            }

    out_dir = Path(get_settings().market_data_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "built_at": int(time.time()),
        "items": sorted(items, key=lambda item: (item["t"], item["timeframe"])),
        "stats": stats,
    }
    _write_json(out_dir / DRILLS_NAME, payload)

    _print_report(all_samples, baselines, scanned)
    elapsed = time.monotonic() - started
    print(f"Ghi {out_dir / DRILLS_NAME}: {len(payload['items'])} đề, {elapsed:.1f}s.")
    return {"scanned": scanned, "samples": len(all_samples), "drills": len(payload["items"])}


def _print_report(
    samples: list[dict], baselines: dict[tuple[str, int], float], scanned: list[str]
) -> None:
    """Bảng loại | khung | n | win_pct | baseline_win_pct | avg_r."""
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for sample in samples:
        grouped[(sample["type"], sample["timeframe"])].append(sample)
    header = f"{'loại':26} {'khung':5} {'n':>7} {'win_pct':>8} {'baseline':>9} {'avg_r':>7}"
    print(header)
    print("-" * len(header))
    for type_id in drill_pool.PATTERN_IDS:
        for timeframe in scanned:
            group = grouped.get((type_id, timeframe))
            if not group:
                continue
            directional = [s for s in group if s["direction"]]
            if directional:
                n = len(directional)
                win = 100.0 * sum(1 for s in directional if s["win"]) / n
                avg_r = sum(s["r"] for s in directional) / n
                base = sum(baselines.get((timeframe, s["direction"]), 0.0) for s in directional) / n
                print(f"{type_id:26} {timeframe:5} {n:7d} {win:8.1f} {base:9.1f} {avg_r:7.3f}")
            else:
                print(f"{type_id:26} {timeframe:5} {len(group):7d} {'—':>8} {'—':>9} {'—':>7}")


def main() -> int:
    summary = run()
    return 0 if summary["scanned"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
