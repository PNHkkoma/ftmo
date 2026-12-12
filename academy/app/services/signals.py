"""Sinh đề luyện tín hiệu giao dịch cho trang "Luyện tín hiệu".

Mỗi đề gồm: bối cảnh nến sinh tất định theo seed (dùng market_sim), đoạn tín
hiệu được dựng đúng định nghĩa kỹ thuật, và phần tương lai sinh ngẫu nhiên
theo seed với xác suất thắng hợp lý cho tín hiệu tốt. SL gợi ý 1,5 ATR, TP
gợi ý 2,5 ATR — trang luyện dùng cùng hệ số để kết quả theo R khớp.
"""

import random

from app.services import indicators, market_sim

SL_ATR = 1.5
TP_ATR = 2.5
CTX_BARS = 80
FUTURE_MIN_BARS = 30
FUTURE_MAX_BARS = 60
WIN_PROB_MIN = 0.50
WIN_PROB_MAX = 0.65

_SIGNAL_TYPES: list[dict] = [
    {
        "id": "breakout_retest",
        "name": "Phá vỡ và test lại",
        "description": (
            "Giá vượt một vùng kháng cự bằng nến đóng cửa, rồi quay về test "
            "lại mức cũ và được giữ vững — cơ hội mua theo xu hướng mới."
        ),
        "bias": "long",
        "timeframe": "H1",
        "regime": "range",
        "explanation": (
            "Kháng cự {level:.2f} USD từng chặn giá. Nến phá vỡ đã đóng cửa "
            "trên mức này (không chỉ bằng râu nến), sau đó giá quay lại test "
            "và nến test không đóng cửa trở lại dưới mức. Đây là mẫu mua có "
            "xác suất tốt: vùng cũ chuyển từ kháng cự thành hỗ trợ."
        ),
        "checklist": [
            "Vùng giá đã chặn ít nhất một lần trước đó.",
            "Nến phá vỡ đóng cửa trên mức, thân nến vượt rõ ràng.",
            "Nến test lại chạm mức nhưng không đóng cửa dưới mức.",
            "Đặt SL dưới vùng test lại (khoảng 1,5 ATR), mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "pinbar_support",
        "name": "Pin bar tại hỗ trợ",
        "description": (
            "Nến có bóng dưới rất dài chọc thủng vùng hỗ trợ rồi đóng cửa "
            "trở lại phía trên — dấu hiệu người mua đã giành lại quyền kiểm "
            "soát tại hỗ trợ."
        ),
        "bias": "long",
        "timeframe": "M15",
        "regime": "range",
        "explanation": (
            "Vùng hỗ trợ {level:.2f} USD đã được giữ trước đó. Nến cuối cùng "
            "chọc sâu xuống dưới mức nhưng bị đẩy ngược, đóng cửa trở lại "
            "trên hỗ trợ với bóng dưới chiếm tối thiểu 2/3 chiều dài nến. "
            "Bóng dài cho thấy lực bán đã bị hấp thụ."
        ),
        "checklist": [
            "Hỗ trợ từng được test và giữ ít nhất một lần trước đó.",
            "Bóng dưới của nến chiếm tối thiểu 2/3 chiều dài nến.",
            "Nến chọc dưới hỗ trợ nhưng đóng cửa trở lại trên mức.",
            "Đặt SL dưới đáy bóng nến (khoảng 1,5 ATR), mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "pinbar_resistance",
        "name": "Pin bar tại kháng cự",
        "description": (
            "Nến có bóng trên rất dài chọc thủng vùng kháng cự rồi đóng cửa "
            "trở lại phía dưới — dấu hiệu lực mua đã cạn và người bán lấy lại "
            "quyền kiểm soát."
        ),
        "bias": "short",
        "timeframe": "M15",
        "regime": "range",
        "explanation": (
            "Vùng kháng cự {level:.2f} USD đã chặn giá trước đó. Nến cuối "
            "cùng chọc cao vượt mức nhưng bị đẩy ngược, đóng cửa trở lại dưới "
            "kháng cự với bóng trên chiếm tối thiểu 2/3 chiều dài nến. Bóng "
            "dài cho thấy lực mua đã bị hấp thụ."
        ),
        "checklist": [
            "Kháng cự từng được test và giữ ít nhất một lần trước đó.",
            "Bóng trên của nến chiếm tối thiểu 2/3 chiều dài nến.",
            "Nến chọc trên kháng cự nhưng đóng cửa trở lại dưới mức.",
            "Đặt SL trên đỉnh bóng nến (khoảng 1,5 ATR), mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "rsi_bull_divergence",
        "name": "Phân kỳ tăng RSI",
        "description": (
            "Giá lập đáy mới thấp hơn nhưng RSI không xác nhận (đáy RSI cao "
            "hơn) — lực bán đang yếu đi, khả năng đảo chiều tăng."
        ),
        "bias": "long",
        "timeframe": "H1",
        "regime": "trend_down",
        "explanation": (
            "Đáy giá thứ hai thấp hơn đáy thứ nhất, nhưng đáy RSI tương ứng "
            "lại cao hơn: người bán không còn đủ sức ép giá xuống sâu hơn. "
            "Phân kỳ tăng thường xuất hiện ở cuối xu hướng giảm và báo hiệu "
            "cú bật lên. Chờ nến xác nhận bật rồi mua."
        ),
        "checklist": [
            "Giá lập đáy mới thấp hơn đáy trước đó.",
            "RSI tại đáy mới cao hơn RSI tại đáy cũ (không xác nhận).",
            "Phân kỳ xuất hiện sau một đợt giảm kéo dài, RSI vùng dưới 40.",
            "Đặt SL dưới đáy mới (khoảng 1,5 ATR), mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "rsi_bear_divergence",
        "name": "Phân kỳ giảm RSI",
        "description": (
            "Giá lập đỉnh mới cao hơn nhưng RSI không xác nhận (đỉnh RSI "
            "thấp hơn) — lực mua đang yếu đi, khả năng đảo chiều giảm."
        ),
        "bias": "short",
        "timeframe": "H1",
        "regime": "trend_up",
        "explanation": (
            "Đỉnh giá thứ hai cao hơn đỉnh thứ nhất, nhưng đỉnh RSI tương "
            "ứng lại thấp hơn: người mua không còn đủ sức đẩy giá lên cao "
            "hơn một cách lành mạnh. Phân kỳ giảm thường xuất hiện ở cuối xu "
            "hướng tăng và báo hiệu đợt điều chỉnh. Chờ nến xác nhận quay "
            "đầu rồi bán."
        ),
        "checklist": [
            "Giá lập đỉnh mới cao hơn đỉnh trước đó.",
            "RSI tại đỉnh mới thấp hơn RSI tại đỉnh cũ (không xác nhận).",
            "Phân kỳ xuất hiện sau một đợt tăng kéo dài, RSI vùng trên 60.",
            "Đặt SL trên đỉnh mới (khoảng 1,5 ATR), mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "ema_pullback_up",
        "name": "Kéo về EMA trong xu hướng tăng",
        "description": (
            "Xu hướng tăng lành mạnh, giá kéo về chạm đường EMA20 rồi bật "
            "lên — điểm mua theo sóng tiếp theo của xu hướng."
        ),
        "bias": "long",
        "timeframe": "H1",
        "regime": "trend_up",
        "explanation": (
            "Giá đi trên EMA20 trong suốt đợt tăng, rồi điều chỉnh về chạm "
            "EMA20 tại {level:.2f} USD và nến tín hiệu đóng cửa trở lại phía "
            "trên đường EMA. EMA vẫn nghiêng lên nên xu hướng chưa vỡ; đây "
            "là điểm mua với rủi ro thấp vì SL có thể đặt sát dưới EMA."
        ),
        "checklist": [
            "EMA20 nghiêng lên, giá nằm trên EMA trước khi điều chỉnh.",
            "Giá chỉ điều chỉnh về EMA chứ không xuyên thủng sâu.",
            "Nến tín hiệu chạm EMA và đóng cửa trở lại trên đường EMA.",
            "Đặt SL dưới EMA và đáy điều chỉnh, mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "ema_pullback_down",
        "name": "Hồi về EMA trong xu hướng giảm",
        "description": (
            "Xu hướng giảm lành mạnh, giá hồi lên chạm đường EMA20 rồi bị "
            "đẩy xuống — điểm bán theo sóng giảm tiếp theo."
        ),
        "bias": "short",
        "timeframe": "H1",
        "regime": "trend_down",
        "explanation": (
            "Giá đi dưới EMA20 trong suốt đợt giảm, rồi hồi lên chạm EMA20 "
            "tại {level:.2f} USD và nến tín hiệu đóng cửa trở lại phía dưới "
            "đường EMA. EMA vẫn nghiêng xuống nên xu hướng chưa vỡ; đây là "
            "điểm bán với rủi ro thấp vì SL có thể đặt sát trên EMA."
        ),
        "checklist": [
            "EMA20 nghiêng xuống, giá nằm dưới EMA trước khi hồi.",
            "Giá chỉ hồi về EMA chứ không xuyên thủng sâu lên trên.",
            "Nến tín hiệu chạm EMA và đóng cửa trở lại dưới đường EMA.",
            "Đặt SL trên EMA và đỉnh hồi, mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "macd_cross",
        "name": "Giao cắt MACD tăng",
        "description": (
            "Đường MACD cắt lên trên đường tín hiệu sau một đợt giảm — động "
            "lượng đang chuyển từ phe bán sang bên mua."
        ),
        "bias": "long",
        "timeframe": "M15",
        "regime": "range",
        "explanation": (
            "Sau đợt giảm, động lượng hồi phục dần và tại nến tín hiệu đường "
            "MACD đã cắt lên trên đường tín hiệu (histogram chuyển sang dương "
            "lần đầu tiên). Cú giao cắt MACD thường báo hiệu bắt đầu nhịp tăng "
            "mới; kết hợp với giá còn thấp thì điểm mua có tỷ lệ thuận lợi."
        ),
        "checklist": [
            "Histogram MACD âm kéo dài trước đó (đợt giảm đã đi xa).",
            "MACD cắt lên trên đường tín hiệu, histogram chuyển dương.",
            "Crossover xuất hiện khi giá chưa tăng quá xa (không đu đỉnh).",
            "Đặt SL dưới đáy gần nhất (khoảng 1,5 ATR), mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "bollinger_squeeze_break",
        "name": "Bóp nén Bollinger rồi bung lên",
        "description": (
            "Dải Bollinger siết cực hẹp (biến động cạn kiệt) rồi giá bung "
            "lên vượt dải trên với thân nến lớn — đợt tăng mạnh thường theo "
            "sau cú nén như vậy."
        ),
        "bias": "long",
        "timeframe": "M15",
        "regime": "volatile",
        "explanation": (
            "Trước đó biến động co hẹp dần, dải Bollinger siết lại cho thấy "
            "thị trường tích lũy năng lượng. Nến cuối cùng đóng cửa trên dải "
            "trên ({level:.2f} USD) với thân nến lớn vượt rõ dải — tín hiệu "
            "bung nổ theo hướng lên. Biến động thấp trước đó cũng giúp SL "
            "đặt sát hơn."
        ),
        "checklist": [
            "Dải Bollinger siết hẹp rõ rệt so với giai đoạn trước.",
            "Nến bung có thân lớn, đóng cửa ngoài dải (không chỉ râu).",
            "Khối lượng thường tăng lên ở nến bung.",
            "Đặt SL dưới giữa dải hoặc đáy nến bung, mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "false_breakout",
        "name": "Phá vỡ giả (bẫy phá vỡ)",
        "description": (
            "Giá chọc qua kháng cự nhưng không giữ được, nến đóng cửa quay "
            "trở lại dưới mức — bẫy dành cho người mua đu theo cú phá vỡ."
        ),
        "bias": "short",
        "timeframe": "M15",
        "regime": "range",
        "explanation": (
            "Kháng cự {level:.2f} USD bị chọc thủng nhưng nến không đóng cửa "
            "trên mức — {verdict} Khi cú phá vỡ thất bại, đám đông mua đu theo "
            "cú phá vỡ bị mắc kẹt và buộc cắt lỗ, tạo lực đẩy giá xuống. Đứng "
            "ngoài hoặc bán ngược hướng đều là lựa chọn đúng."
        ),
        "checklist": [
            "Nến chọc qua mức nhưng đóng cửa trở lại trong vùng cũ.",
            "Thân nến đóng cửa càng sâu dưới mức, bẫy càng rõ.",
            "Không mua chỉ vì giá chạm mức mới — chờ nến đóng cửa.",
            "Nếu bán: SL trên đỉnh bóng bẫy (khoảng 1,5 ATR), mục tiêu 2-3 ATR.",
        ],
    },
    {
        "id": "choppy_no_trade",
        "name": "Thị trường nhiễu — đứng ngoài",
        "description": (
            "Giá dao động qua lại quanh EMA, không có xu hướng rõ, tín hiệu "
            "liên tục mâu thuẫn — không có lợi thế, đúng nhất là đứng ngoài."
        ),
        "bias": "none",
        "timeframe": "M15",
        "regime": "range",
        "explanation": (
            "Giá chỉ dao động qua lại quanh EMA20, liên tục vượt lên rồi "
            "quay xuống dưới, không lập được đỉnh/đáy cao dần hay thấp dần. "
            "Trong thị trường nhiễu kiểu này, mọi tín hiệu mua/bán đều mâu "
            "thuẫn nhau và SL dễ bị quét bởi các cú rung. Người giao dịch "
            "kỷ luật nhận ra không có lợi thế và đứng ngoài chờ thị trường "
            "chọn hướng."
        ),
        "checklist": [
            "Giá cắt lên xuống EMA liên tục, không giữ được một phía.",
            "Không có chuỗi đỉnh-đáy cao dần hay thấp dần rõ ràng.",
            "Các mẫu giá xuất hiện rồi thất bại chỉ sau vài nến.",
            "Không có lợi thế thì không giao dịch — chờ thị trường chọn hướng.",
        ],
    },
]
_TYPE_MAP = {item["id"]: item for item in _SIGNAL_TYPES}
_BUILDERS: dict[str, object] = {}


def _builder(type_id: str):
    def wrap(fn):
        _BUILDERS[type_id] = fn
        return fn

    return wrap


def signal_type_ids() -> list[str]:
    return [item["id"] for item in _SIGNAL_TYPES]


def list_signal_types() -> list[dict]:
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "description": item["description"],
            "bias": item["bias"],
        }
        for item in _SIGNAL_TYPES
    ]


def _mk_bar(t: int, o: float, c: float, up_extra: float, down_extra: float, volume: float) -> dict:
    c = round(min(max(c, market_sim.MIN_PRICE), market_sim.MAX_PRICE), 2)
    o = round(o, 2)
    high = round(min(max(o, c) + max(up_extra, 0.0), market_sim.MAX_PRICE), 2)
    low = round(max(min(o, c) - max(down_extra, 0.0), market_sim.MIN_PRICE), 2)
    return {
        "t": int(t),
        "o": o,
        "h": high,
        "l": low,
        "c": c,
        "v": max(int(round(volume)), 1),
    }


def _bar_scale(ctx: list[dict]) -> float:
    values = indicators.atr(ctx, 14)
    last = values[-1] if values else None
    price = ctx[-1]["c"] if ctx else 2700.0
    floor = price * 0.0005
    return max(float(last), floor) if last else floor


def _closes(ctx: list[dict], bars: list[dict]) -> list[float]:
    return [bar["c"] for bar in ctx] + [bar["c"] for bar in bars]


@_builder("breakout_retest")
def _build_breakout_retest(ctx, scale, rng, t_start, tf, vol_base):
    level = max(bar["h"] for bar in ctx)
    bars: list[dict] = []

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))

    o = ctx[-1]["c"]
    for _ in range(3):
        step = max(0.08 * scale, (level - o) * 0.45)
        c = min(o + step, level - 0.2 * scale)
        add(
            o,
            c,
            rng.uniform(0.04, 0.1) * scale,
            rng.uniform(0.1, 0.2) * scale,
            vol_base * rng.uniform(0.8, 1.2),
        )
        o = bars[-1]["c"]
    add(o, level + 0.45 * scale, 0.12 * scale, 0.2 * scale, vol_base * 1.9)
    add(bars[-1]["c"], level + 0.18 * scale, 0.08 * scale, 0.28 * scale, vol_base * 1.2)
    add(bars[-1]["c"], level + 0.42 * scale, 0.08 * scale, 0.12 * scale, vol_base * 1.4)
    return bars, 0, "buy", {"level": level}


@_builder("pinbar_support")
def _build_pinbar_support(ctx, scale, rng, t_start, tf, vol_base):
    bars: list[dict] = []

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))

    p0 = ctx[-1]["c"]
    support = p0 - 1.4 * scale
    o = p0
    for step in range(4):
        add(
            o,
            p0 - (0.3 + 0.3 * step) * scale,
            rng.uniform(0.05, 0.1) * scale,
            0.12 * scale,
            vol_base * rng.uniform(1.0, 1.4),
        )
        o = bars[-1]["c"]
    add(o, p0 - 0.85 * scale, 0.1 * scale, 0.12 * scale, vol_base * 0.9)
    o = bars[-1]["c"]
    add(o, p0 - 1.1 * scale, 0.06 * scale, 0.1 * scale, vol_base * 1.1)
    o = bars[-1]["c"]
    add(o, p0 - 1.32 * scale, 0.04 * scale, 0.08 * scale, vol_base * 1.3)
    o = bars[-1]["c"]
    hammer_low = support - 0.55 * scale
    add(o, o + 0.06 * scale, 0.14 * scale, o - hammer_low, vol_base * 1.8)
    return bars, 0, "buy", {"level": support}


@_builder("pinbar_resistance")
def _build_pinbar_resistance(ctx, scale, rng, t_start, tf, vol_base):
    bars: list[dict] = []

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))

    p0 = ctx[-1]["c"]
    resistance = p0 + 1.4 * scale
    o = p0
    for step in range(4):
        add(
            o,
            p0 + (0.3 + 0.3 * step) * scale,
            0.12 * scale,
            rng.uniform(0.05, 0.1) * scale,
            vol_base * rng.uniform(1.0, 1.4),
        )
        o = bars[-1]["c"]
    add(o, p0 + 0.85 * scale, 0.12 * scale, 0.1 * scale, vol_base * 0.9)
    o = bars[-1]["c"]
    add(o, p0 + 1.1 * scale, 0.1 * scale, 0.06 * scale, vol_base * 1.1)
    o = bars[-1]["c"]
    add(o, p0 + 1.32 * scale, 0.08 * scale, 0.04 * scale, vol_base * 1.3)
    o = bars[-1]["c"]
    star_high = resistance + 0.55 * scale
    add(o, o - 0.06 * scale, star_high - max(o, o - 0.06 * scale), 0.14 * scale, vol_base * 1.8)
    return bars, 0, "sell", {"level": resistance}


@_builder("rsi_bull_divergence")
def _build_rsi_bull_divergence(ctx, scale, rng, t_start, tf, vol_base):
    p0 = ctx[-1]["c"]

    def assemble(d1, d2, u):
        bars: list[dict] = []

        def add(o, c, up, down, vol):
            bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))

        o = p0
        for step in range(1, 9):
            add(
                o,
                p0 - d1 * step * scale,
                rng.uniform(0.04, 0.08) * scale,
                0.12 * scale,
                vol_base * rng.uniform(1.0, 1.4),
            )
            o = bars[-1]["c"]
        for step in range(1, 4):
            add(
                o,
                p0 - (8 * d1 - 0.35 * step) * scale,
                rng.uniform(0.08, 0.12) * scale,
                0.1 * scale,
                vol_base * rng.uniform(0.8, 1.1),
            )
            o = bars[-1]["c"]
        moves = [-d2, -d2, u, -d2, -d2, u, -d2, -d2, -d2, -d2]
        for move in moves:
            c = o + move * scale
            up_extra = (
                rng.uniform(0.06, 0.1) * scale
                if move > 0
                else rng.uniform(0.03, 0.06) * scale
            )
            add(o, c, up_extra, 0.12 * scale, vol_base * rng.uniform(0.9, 1.3))
            o = bars[-1]["c"]
        add(o, o + 0.5 * scale, 0.1 * scale, 0.1 * scale, vol_base * 1.4)
        return bars

    best = None
    best_diff = -1e9
    for d1 in (0.5, 0.7, 0.9):
        for d2 in (0.32, 0.38, 0.45):
            for u in (0.4, 0.6):
                candidate = assemble(d1, d2, u)
                rsi_values = indicators.rsi(_closes(ctx, candidate), 14)
                i1 = len(ctx) + 7
                i2 = len(ctx) + 20
                if rsi_values[i1] is None or rsi_values[i2] is None:
                    continue
                diff = rsi_values[i2] - rsi_values[i1]
                if diff > best_diff:
                    best_diff = diff
                    best = candidate
                if diff > 1.5:
                    return candidate, 0, "buy", {}
    return best, 0, "buy", {}


@_builder("rsi_bear_divergence")
def _build_rsi_bear_divergence(ctx, scale, rng, t_start, tf, vol_base):
    p0 = ctx[-1]["c"]

    def assemble(d1, d2, u):
        bars: list[dict] = []

        def add(o, c, up, down, vol):
            bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))

        o = p0
        for step in range(1, 9):
            add(
                o,
                p0 + d1 * step * scale,
                0.12 * scale,
                rng.uniform(0.04, 0.08) * scale,
                vol_base * rng.uniform(1.0, 1.4),
            )
            o = bars[-1]["c"]
        for step in range(1, 4):
            add(
                o,
                p0 + (8 * d1 - 0.35 * step) * scale,
                0.1 * scale,
                rng.uniform(0.08, 0.12) * scale,
                vol_base * rng.uniform(0.8, 1.1),
            )
            o = bars[-1]["c"]
        moves = [d2, d2, -u, d2, d2, -u, d2, d2, d2, d2]
        for move in moves:
            c = o + move * scale
            up_extra = (
                0.12 * scale
                if move > 0
                else rng.uniform(0.03, 0.06) * scale
            )
            add(o, c, up_extra, rng.uniform(0.09, 0.13) * scale, vol_base * rng.uniform(0.9, 1.3))
            o = bars[-1]["c"]
        add(o, o - 0.5 * scale, 0.1 * scale, 0.1 * scale, vol_base * 1.4)
        return bars

    best = None
    best_diff = -1e9
    for d1 in (0.5, 0.7, 0.9):
        for d2 in (0.32, 0.38, 0.45):
            for u in (0.4, 0.6):
                candidate = assemble(d1, d2, u)
                rsi_values = indicators.rsi(_closes(ctx, candidate), 14)
                i1 = len(ctx) + 7
                i2 = len(ctx) + 20
                if rsi_values[i1] is None or rsi_values[i2] is None:
                    continue
                diff = rsi_values[i1] - rsi_values[i2]
                if diff > best_diff:
                    best_diff = diff
                    best = candidate
                if diff > 1.5:
                    return candidate, 0, "sell", {}
    return best, 0, "sell", {}


@_builder("ema_pullback_up")
def _build_ema_pullback_up(ctx, scale, rng, t_start, tf, vol_base):
    bars: list[dict] = []
    closes = [bar["c"] for bar in ctx]

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))
        closes.append(bars[-1]["c"])

    def ema_now():
        values = indicators.ema(closes, 20)
        return values[-1]

    o = ctx[-1]["c"]
    recovered = 0
    while o < ema_now() + 0.3 * scale and recovered < 10:
        add(
            o,
            o + 0.45 * scale,
            rng.uniform(0.08, 0.12) * scale,
            rng.uniform(0.08, 0.12) * scale,
            vol_base * rng.uniform(1.0, 1.4),
        )
        o = bars[-1]["c"]
        recovered += 1
    for _ in range(3):
        add(
            o,
            o + 0.4 * scale,
            rng.uniform(0.1, 0.14) * scale,
            rng.uniform(0.06, 0.1) * scale,
            vol_base * rng.uniform(0.9, 1.2),
        )
        o = bars[-1]["c"]
    gap = max(o - ema_now(), 0.5 * scale)
    for _ in range(2):
        add(
            o,
            o - 0.3 * gap,
            rng.uniform(0.04, 0.08) * scale,
            rng.uniform(0.08, 0.12) * scale,
            vol_base * rng.uniform(0.8, 1.0),
        )
        o = bars[-1]["c"]
    ema = ema_now()
    touch_close = ema + 0.05 * scale
    add(o, touch_close, 0.08 * scale, touch_close - (ema - 0.12 * scale), vol_base * 1.3)
    add(bars[-1]["c"], bars[-1]["c"] + 0.4 * scale, 0.1 * scale, 0.1 * scale, vol_base * 1.4)
    return bars, 0, "buy", {"level": ema}


@_builder("ema_pullback_down")
def _build_ema_pullback_down(ctx, scale, rng, t_start, tf, vol_base):
    bars: list[dict] = []
    closes = [bar["c"] for bar in ctx]

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))
        closes.append(bars[-1]["c"])

    def ema_now():
        return indicators.ema(closes, 20)[-1]

    o = ctx[-1]["c"]
    rolled = 0
    while o > ema_now() - 0.3 * scale and rolled < 10:
        add(
            o,
            o - 0.45 * scale,
            rng.uniform(0.08, 0.12) * scale,
            rng.uniform(0.08, 0.12) * scale,
            vol_base * rng.uniform(1.0, 1.4),
        )
        o = bars[-1]["c"]
        rolled += 1
    for _ in range(3):
        add(
            o,
            o - 0.4 * scale,
            rng.uniform(0.06, 0.1) * scale,
            rng.uniform(0.1, 0.14) * scale,
            vol_base * rng.uniform(0.9, 1.2),
        )
        o = bars[-1]["c"]
    gap = max(ema_now() - o, 0.5 * scale)
    for _ in range(2):
        add(
            o,
            o + 0.3 * gap,
            rng.uniform(0.08, 0.12) * scale,
            rng.uniform(0.04, 0.08) * scale,
            vol_base * rng.uniform(0.8, 1.0),
        )
        o = bars[-1]["c"]
    ema = ema_now()
    touch_close = ema - 0.05 * scale
    add(o, touch_close, (ema + 0.12 * scale) - max(o, touch_close), 0.08 * scale, vol_base * 1.3)
    add(bars[-1]["c"], bars[-1]["c"] - 0.4 * scale, 0.1 * scale, 0.1 * scale, vol_base * 1.4)
    return bars, 0, "sell", {"level": ema}


@_builder("macd_cross")
def _build_macd_cross(ctx, scale, rng, t_start, tf, vol_base):
    bars: list[dict] = []
    closes = [bar["c"] for bar in ctx]

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))
        closes.append(bars[-1]["c"])

    def hist_now():
        return indicators.macd(closes, 12, 26, 9)[2][-1]

    o = ctx[-1]["c"]
    pressed = 0
    while hist_now() > -0.3 * scale and pressed < 12:
        add(
            o,
            o - 0.45 * scale,
            rng.uniform(0.04, 0.08) * scale,
            rng.uniform(0.1, 0.14) * scale,
            vol_base * rng.uniform(1.0, 1.4),
        )
        o = bars[-1]["c"]
        pressed += 1
    size = 0.5 * scale
    lifted = 0
    while hist_now() <= 0.0 and lifted < 16:
        add(
            o,
            o + size,
            rng.uniform(0.08, 0.12) * scale,
            rng.uniform(0.04, 0.08) * scale,
            vol_base * rng.uniform(1.1, 1.6),
        )
        o = bars[-1]["c"]
        size *= 1.18
        lifted += 1
    return bars, 0, "buy", {}


@_builder("bollinger_squeeze_break")
def _build_bollinger_squeeze_break(ctx, scale, rng, t_start, tf, vol_base):
    bars: list[dict] = []
    closes = [bar["c"] for bar in ctx]

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))
        closes.append(bars[-1]["c"])

    o = ctx[-1]["c"]
    for _ in range(20):
        c = o + rng.uniform(-0.06, 0.06) * scale
        add(
            o,
            c,
            rng.uniform(0.02, 0.05) * scale,
            rng.uniform(0.02, 0.05) * scale,
            vol_base * rng.uniform(0.4, 0.7),
        )
        o = bars[-1]["c"]
    upper = indicators.bollinger(closes, 20, 2.0)[0][-1]
    add(o, o + 1.0 * scale, 0.25 * scale, 0.1 * scale, vol_base * 2.2)
    return bars, 0, "buy", {"level": upper}


@_builder("false_breakout")
def _build_false_breakout(ctx, scale, rng, t_start, tf, vol_base):
    level = max(bar["h"] for bar in ctx)
    bars: list[dict] = []

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))

    o = ctx[-1]["c"]
    for _ in range(4):
        step = max(0.08 * scale, (level - o) * 0.45)
        c = min(o + step, level - 0.15 * scale)
        add(
            o,
            c,
            rng.uniform(0.04, 0.1) * scale,
            rng.uniform(0.08, 0.16) * scale,
            vol_base * rng.uniform(0.8, 1.2),
        )
        o = bars[-1]["c"]
    deep = rng.random() < 0.55
    trap_close = level - (0.45 if deep else 0.1) * scale
    trap_high = level + 0.55 * scale
    trap_low = level - 0.55 * scale
    add(
        o,
        trap_close,
        trap_high - max(o, trap_close),
        min(o, trap_close) - trap_low,
        vol_base * 1.9,
    )
    add(
        bars[-1]["c"],
        bars[-1]["c"] - 0.3 * scale,
        0.12 * scale,
        0.15 * scale,
        vol_base * 1.3,
    )
    if deep:
        verdict = "cú phá vỡ thất bại rõ ràng và bán ngược hướng là lựa chọn đúng."
        correct = "sell"
    else:
        verdict = "cú phá vỡ quá yếu để tin tưởng, chọn đứng ngoài là an toàn nhất."
        correct = "stand_aside"
    return bars, 0, correct, {"level": level, "verdict": verdict}


@_builder("choppy_no_trade")
def _build_choppy_no_trade(ctx, scale, rng, t_start, tf, vol_base):
    bars: list[dict] = []
    closes = [bar["c"] for bar in ctx]

    def add(o, c, up, down, vol):
        bars.append(_mk_bar(t_start + len(bars) * tf, o, c, up, down, vol))
        closes.append(bars[-1]["c"])

    def ema_now():
        return indicators.ema(closes, 20)[-1]

    o = ctx[-1]["c"]
    up = True
    for _ in range(12):
        c = ema_now() + (1.0 if up else -1.0) * (
            0.25 * scale + rng.uniform(-0.05, 0.05) * scale
        )
        add(
            o,
            c,
            rng.uniform(0.1, 0.14) * scale,
            rng.uniform(0.1, 0.14) * scale,
            vol_base * rng.uniform(0.7, 1.1),
        )
        o = bars[-1]["c"]
        up = not up
    return bars, 0, "stand_aside", {}


def _future_trend(rng, entry, atr, direction, n_bars):
    tp = entry + direction * TP_ATR * atr
    sl = entry - direction * SL_ATR * atr
    win = rng.random() < rng.uniform(WIN_PROB_MIN, WIN_PROB_MAX)
    drift = direction * atr * (0.22 if win else -0.14)
    raw: list[tuple] = []
    for _ in range(60):
        raw = []
        price = entry
        resolved = False
        for _i in range(n_bars):
            o = price
            step = drift if not resolved else direction * 0.08 * atr
            c = o + step + rng.gauss(0.0, 0.42 * atr)
            up = abs(rng.gauss(0.0, 0.18 * atr))
            down = abs(rng.gauss(0.0, 0.18 * atr))
            if not resolved:
                if direction > 0:
                    if win:
                        c = max(c, sl + 0.1 * atr)
                        up = min(up, max(tp - max(o, c), 0.0))
                        down = min(down, max(min(o, c) - sl - 0.06 * atr, 0.0))
                        resolved = max(o, c) + up >= tp
                    else:
                        c = min(c, tp - 0.1 * atr)
                        up = min(up, max(tp - max(o, c), 0.0))
                        resolved = min(o, c) - down <= sl
                else:
                    if win:
                        c = min(c, sl - 0.1 * atr)
                        down = min(down, max(min(o, c) - tp, 0.0))
                        up = min(up, max(sl - max(o, c) - 0.06 * atr, 0.0))
                        resolved = min(o, c) - down <= tp
                    else:
                        c = max(c, tp + 0.1 * atr)
                        down = min(down, max(min(o, c) - tp - 0.06 * atr, 0.0))
                        resolved = max(o, c) + up >= sl
            raw.append((o, c, up, down))
            price = c
        if resolved:
            break
    return raw


def _future_chop(rng, entry, atr, n_bars):
    anchor = entry - 0.15 * atr
    raw: list[tuple] = []
    price = entry
    for _ in range(n_bars):
        o = price
        c = o + (anchor - o) * 0.3 + rng.gauss(0.0, 0.3 * atr)
        if rng.random() < 0.1:
            c -= rng.uniform(0.4, 0.8) * atr
        raw.append(
            (
                o,
                c,
                abs(rng.gauss(0.0, 0.15 * atr)),
                abs(rng.gauss(0.0, 0.15 * atr)),
            )
        )
        price = c
    return raw


def _raw_to_bars(raw, t_start, tf, vol_base, rng) -> list[dict]:
    bars = []
    for i, (o, c, up, down) in enumerate(raw):
        bars.append(
            _mk_bar(
                t_start + i * tf,
                o,
                c,
                up,
                down,
                vol_base * rng.uniform(0.7, 1.5),
            )
        )
    return bars


def _resolve_type(type_id: str, seed: int) -> dict:
    if type_id == "random":
        picker = random.Random(seed * 7919 + 13)
        return _SIGNAL_TYPES[picker.randrange(len(_SIGNAL_TYPES))]
    meta = _TYPE_MAP.get(type_id)
    if meta is None:
        raise KeyError(type_id)
    return meta


def build_drill(type_id: str, seed: int) -> dict:
    meta = _resolve_type(type_id, seed)
    builder = _BUILDERS.get(meta["id"])
    if builder is None:
        raise KeyError(meta["id"])
    type_index = signal_type_ids().index(meta["id"])
    rng = random.Random((seed * 1000003 + type_index * 31 + 7) % 2147483647)
    tf = meta["timeframe"]
    ctx = market_sim.simulate_candles(
        rng.randrange(1, 2147483647), tf, CTX_BARS, meta["regime"]
    )
    scale = _bar_scale(ctx)
    tf_sec = market_sim.TIMEFRAME_SECONDS[tf]
    t_start = ctx[-1]["t"] + tf_sec
    vol_base = float(market_sim.BASE_VOLUME[tf])
    graft, z0, correct, detail = builder(ctx, scale, rng, t_start, tf_sec, vol_base)
    bars = ctx + graft
    signal_index = len(bars) - 1
    atr_values = indicators.atr(bars, 14)
    atr_value = atr_values[-1] if atr_values and atr_values[-1] else scale
    atr_value = round(float(atr_value), 4)
    entry = bars[-1]["c"]
    n_fut = rng.randint(FUTURE_MIN_BARS, FUTURE_MAX_BARS)
    if correct == "stand_aside":
        raw = _future_chop(rng, entry, atr_value, n_fut)
    else:
        raw = _future_trend(
            rng, entry, atr_value, 1 if correct == "buy" else -1, n_fut
        )
    future = _raw_to_bars(raw, t_start + len(graft) * tf_sec, tf_sec, vol_base, rng)
    zone_bars = bars[len(ctx) + z0 : signal_index + 1]
    zone = {
        "from_index": len(ctx) + z0,
        "to_index": signal_index,
        "price_low": min(bar["l"] for bar in zone_bars),
        "price_high": max(bar["h"] for bar in zone_bars),
    }
    return {
        "id": f"{meta['id']}-{seed}",
        "type": meta["id"],
        "name": meta["name"],
        "timeframe": tf,
        "bars": bars,
        "future": future,
        "signal_index": signal_index,
        "atr": atr_value,
        "correct": correct,
        "zone": zone,
        "explanation": meta["explanation"].format(**detail),
        "checklist": list(meta["checklist"]),
    }
