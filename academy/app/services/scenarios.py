"""Danh mục tình huống giả lập và sinh dữ liệu giá tất định theo seed.

Mỗi tình huống định nghĩa các "đoạn" (segments) chuyển động giá: mỗi đoạn có
số nến, xu hướng trung bình (mean), nhiễu (noise), râu nến (wick), hệ số
khối lượng (volume), hệ số hồi về mốc (revert) và gap mở nến đầu đoạn (nếu có).
Dữ liệu sinh bằng random.Random(seed cố định của tình huống) nên chạy lại
bao nhiêu lần cũng cho cùng kết quả.
"""

import random

from app.services.market_sim import ANCHOR_TS, BASE_VOLUME, MAX_PRICE, MIN_PRICE, TIMEFRAME_SECONDS

LEVELS = ("de", "trung_binh", "kho", "sieu_ky_la")

SCENARIOS: list[dict] = [
    # ---------------- Dễ ----------------
    {
        "id": "xu-huong-tang-sach",
        "title": "Xu hướng tăng sạch",
        "level": "de",
        "seed": 4201,
        "timeframe": "H1",
        "base": 2350.0,
        "reveal_from": 24,
        "start_balance": 10000.0,
        "summary": "Xu hướng tăng nhẹ nhàng, ít nhiễu — bài học đầu tiên về việc đi theo xu hướng.",
        "context": (
            "Dữ liệu việc làm Mỹ liên tục yếu hơn kỳ vọng, thị trường định giá lại kỳ vọng Fed "
             "nới lỏng. "
            "Vàng leo dốc đều tay trong ba phiên liền, mỗi đợt điều chỉnh đều nông và được mua "
             "lại nhanh. "
            "Khối lượng tăng dần theo hướng giá, không có tin tức lớn nào đang chờ."
        ),
        "objective": (
            "Luyện nhập lệnh mua theo xu hướng: chờ giá kéo về rồi mua, đặt SL dưới đáy gần nhất "
            "và để TP chạy theo đà tăng. Tránh tâm lý bán sớm vì sợ chốt lời."
        ),
        "segments": [
            {"bars": 120, "mean": 0.0016, "noise": 0.0011, "wick": 0.5, "volume": 1.1},
        ],
        "spread": {"base": 0.35},
        "slippage": {"base": 0.05},
        "events": [
            {"bar": 40, "text": "Bản tin: số việc làm ADP yếu hơn dự kiến, USD giảm nhẹ, vàng được "
                     "mua."},
            {"bar": 70, "text": "Dòng tiền vào ETF vàng tăng tuần thứ ba liên tiếp."},
            {"bar": 95, "text": "Giá lập đỉnh mới của phiên — xu hướng vẫn nguyên vẹn."},
        ],
        "debrief": [
            "Xu hướng là bạn của người giao dịch: phần lớn lệnh thắng trong tình huống này là "
             "lệnh mua theo chiều chính.",
            "Kéo về (pullback) là điểm nhập an toàn hơn đuổi giá khi nến đã dài.",
            "SL đặt dưới đáy kéo về gần nhất, không đặt ngay sát giá vì một râu nến bình thường "
             "cũng quét được.",
            "Khi lệnh lãi, dời SL theo đáy nến mới để bảo vệ lợi nhuận thay vì chốt sớm vì sợ.",
        ],
    },
    {
        "id": "keo-ve-ho-tro",
        "title": "Kéo về hỗ trợ",
        "level": "de",
        "seed": 4202,
        "timeframe": "H1",
        "base": 2480.0,
        "reveal_from": 24,
        "start_balance": 10000.0,
        "summary": "Tăng rồi kéo về đúng vùng hỗ trợ cũ — luyện mua tại vùng giá đã được kiểm "
                    "chứng.",
        "context": (
            "Vàng đã vượt đỉnh cũ và quay về kiểm tra lại vùng hỗ trợ vừa phá xong (vùng "
             "2.530–2.540 USD). "
            "Nhiều nhà giao dịch đang chờ vùng này để mua với rủi ro thấp hơn. "
            "Chưa có tin lớn; dòng chảy chính vẫn nghiêng về phía mua."
        ),
        "objective": (
            "Quan sát giá chạm hỗ trợ, chờ tín hiệu xác nhận (nến bừng khỏi vùng) rồi mua. "
            "SL đặt dưới hỗ trợ một khoảng an toàn, TP đặt tại đỉnh cũ."
        ),
        "segments": [
            {"bars": 42, "mean": 0.0018, "noise": 0.0012, "wick": 0.5},
            {"bars": 26, "mean": -0.0022, "noise": 0.0016, "wick": 0.8},
            {"bars": 44, "mean": 0.0024, "noise": 0.0013, "wick": 0.5, "volume": 1.2},
        ],
        "spread": {"base": 0.35},
        "slippage": {"base": 0.05},
        "events": [
            {"bar": 67, "text": "Giá chạm lại vùng hỗ trợ cũ — nhiều lệnh mua đang chờ ở đây."},
            {"bar": 68, "text": "Xuất hiện nến tăng mạnh rời khỏi hỗ trợ — phe mua quay lại."},
            {"bar": 90, "text": "Giá vượt đỉnh cũ, lập đỉnh mới của phiên — vùng mua hôm nay "
                     "đã thắng."},
        ],
        "debrief": [
            "Mua tại vùng hỗ trợ đã kiểm chứng cho tỷ lệ lời/lỗ tốt hơn nhiều so với mua giữa "
             "trời.",
            "Hỗ trợ không phải đường thẳng: hãy coi nó là một vùng giá và chờ nến xác nhận.",
            "Nếu giá đóng nến dưới hỗ trợ thì kịch bản mua bị vô hiệu hóa — phải chấp nhận cắt "
             "lỗ nhỏ.",
            "Đặt TP tại kháng cự gần nhất thay vì mơ về đỉnh xa: xác suất tới đích cao hơn.",
        ],
    },
    {
        "id": "di-ngang-bien-rong",
        "title": "Đi ngang biên rộng",
        "level": "de",
        "seed": 4203,
        "timeframe": "H4",
        "base": 2600.0,
        "reveal_from": 20,
        "start_balance": 10000.0,
        "summary": "Giá dao động trong biên độ rộng giữa hai vùng giá — luyện mua đáy, bán đỉnh.",
        "context": (
            "Fed tạm dừng, dữ liệu kinh tế thất thường nên thị trường đi ngang trong biên độ rất "
             "rộng "
            "khoảng 2.530–2.680 USD. Cứ chạm đáy biên thì có lực mua, chạm đỉnh biên lại có lực "
             "bán. "
            "Không có tin lớn trong nhiều ngày tới."
        ),
        "objective": (
            "Luyện giao dịch trong biên: mua gần đáy biên, bán gần đỉnh biên, SL đặt ngoài biên. "
            "Tránh mua ở giữa biên — nơi có xác suất lời thấp nhất."
        ),
        "segments": [
            {"bars": 100, "mean": 0.0, "noise": 0.0045, "wick": 0.8, "revert": 0.12},
        ],
        "spread": {"base": 0.4},
        "slippage": {"base": 0.05},
        "events": [
            {"bar": 55, "text": "Giá về mép dưới biên — lực mua quay lại."},
            {"bar": 82, "text": "Giá chạm mép trên biên — xuất hiện lực bán chốt lời."},
            {"bar": 88, "text": "Biên độ vẫn giữ nguyên sau hơn hai tuần đi ngang."},
        ],
        "debrief": [
            "Trong biên độ, biên là bạn: mua đáy bán đỉnh cho xác suất thắng cao, giữa biên là "
             "vùng chết.",
            "Đừng chủ quan coi đây là phá vỡ chỉ vì một nến vượt mép — chờ nến đóng ra ngoài mới "
             "tính.",
            "SL đặt ngoài biên một khoảng bằng nửa độ rộng nến trung bình để không bị râu quét.",
            "Đi ngang kéo dài: ít lệnh nhưng chất lượng, chi phí spread tích lũy rất nhanh nếu "
             "giao dịch dày.",
        ],
    },
    # ---------------- Trung bình ----------------
    {
        "id": "nfp-giat-hai-chieu",
        "title": "Tin NFP giật hai chiều",
        "level": "trung_binh",
        "seed": 4301,
        "timeframe": "M15",
        "base": 2620.0,
        "reveal_from": 36,
        "start_balance": 10000.0,
        "summary": "Số việc làm phi nông nghiệp công bố: giá giật lên rồi lật xuống — bẫy hai "
                    "chiều.",
        "context": (
            "Chưa đầy một giờ nữa sẽ công bố báo cáo việc làm NFP của Mỹ. Giá đang đứng yên, "
             "spread sắp giãn mạnh, "
            "mọi người đang chia phe: phe đọc 'việc làm mạnh' bán vàng, phe đọc 'lương tăng chậm' "
             "mua vàng. "
            "Biến động sau tin thường gấp nhiều lần bình thường."
        ),
        "objective": (
            "Trải qua cú giật hai chiều ngay lúc tin ra. Nhiệm vụ: không đứng trong lệnh lúc tin "
             "công bố, "
            "chỉ cân nhắc nhập lệnh sau khi giá đã chọn hướng rõ ràng."
        ),
        "segments": [
            {"bars": 40, "mean": 0.0002, "noise": 0.0009, "wick": 0.5},
            {"bars": 6, "mean": 0.004, "noise": 0.003, "wick": 2.0, "volume": 2.6},
            {"bars": 8, "mean": -0.006, "noise": 0.0035, "wick": 2.2, "volume": 3.0},
            {"bars": 76, "mean": -0.0012, "noise": 0.0016, "wick": 0.8},
        ],
        "spread": {"base": 0.35, "spikes": [{"from": 40, "to": 47, "value": 4.5}]},
        "slippage": {"base": 0.05, "spikes": [{"from": 40, "to": 47, "value": 1.2}]},
        "events": [
            {"bar": 36, "text": "Còn 15 phút tới NFP: spread sắp giãn mạnh, thanh khoản cạn dần."},
            {"bar": 40, "text": "NFP công bố: phe đọc 'lương tăng chậm' mua vàng ngay — giá bật "
                     "lên trong vài nến."},
            {"bar": 46, "text": "Thị trường đọc lại chi tiết: việc làm vẫn mạnh — phe bán áp đảo, "
                     "giá lật đầu lao xuống."},
            {"bar": 70, "text": "Giá đã ổn định theo hướng giảm sau cú giật: xu hướng mới rõ dần."},
        ],
        "debrief": [
            "Tin NFP thường tạo cú giật giả theo một chiều rồi mới đi theo chiều 'thật': nhập "
             "lệnh trong 5 nến đầu là đánh bạc.",
            "Spread giãn + trượt giá lúc tin ra khiến lệnh thị trường mua đỉnh bán đáy ngay lập "
             "tức.",
            "Kỷ luật tốt nhất: đóng bớt lệnh hoặc đứng ngoài lúc tin ra, quay lại khi nến tin đã "
             "đóng và hướng rõ.",
            "Sau cú giật, mức giá cực trị của tin trở thành hỗ trợ/kháng cự quan trọng cho phần "
             "phiên còn lại.",
        ],
    },
    {
        "id": "pha-vo-gia",
        "title": "Phá vỡ giả",
        "level": "trung_binh",
        "seed": 4302,
        "timeframe": "H1",
        "base": 2510.0,
        "reveal_from": 28,
        "start_balance": 10000.0,
        "summary": "Giá vượt đỉnh cũ khiến phe mua đu theo, rồi lật đầu — bài học về phá vỡ giả.",
        "context": (
            "Vàng đang tích lũy ngay dưới đỉnh cũ 2.545 USD. Giới phân tích chia hai phe: một phe "
             "chờ phá vỡ để mua, "
            "một phe cảnh báo đỉnh cũ là nơi bẫy giá hay xuất hiện. Khối lượng đang khá thấp — "
             "dấu hiệu đáng ngờ "
            "cho một cú phá vỡ thực sự."
        ),
        "objective": (
            "Quan sát cú vượt đỉnh rồi lật đầu. Học cách phân biệt phá vỡ thật và giả: khối "
             "lượng, nến đóng, "
            "và phản ứng ngay sau khi vượt."
        ),
        "segments": [
            {"bars": 30, "mean": 0.0005, "noise": 0.0012, "wick": 0.6},
            {"bars": 12, "mean": -0.0009, "noise": 0.0018, "wick": 0.9},
            {"bars": 6, "mean": 0.006, "noise": 0.002, "wick": 1.2, "volume": 1.4},
            {"bars": 8, "mean": -0.008, "noise": 0.003, "wick": 1.6, "volume": 2.2},
            {"bars": 64, "mean": -0.002, "noise": 0.0016, "wick": 0.7},
        ],
        "spread": {"base": 0.35},
        "slippage": {"base": 0.05, "spikes": [{"from": 46, "to": 50, "value": 0.8}]},
        "events": [
            {"bar": 44, "text": "Giá vượt đỉnh cũ — hàng loạt lệnh mua phá vỡ nhảy vào."},
            {"bar": 50, "text": "Nến đảo chiều khối lượng lớn trên đỉnh: cú phá vỡ đang sụp."},
            {"bar": 60, "text": "Giá rơi sâu dưới vùng tích lũy ban đầu — bẫy phá vỡ đã xác nhận."},
        ],
        "debrief": [
            "Phá vỡ không có khối lượng xác nhận rất dễ thành bẫy: giá nhích qua đỉnh nhưng "
             "không có dòng tiền thật.",
            "Nến có râu trên dài kèm khối lượng lớn tại đỉnh là dấu hiệu phân phối — phe lớn "
             "đang bán cho phe nhỏ.",
            "Quy tắc an toàn: chỉ tin cú phá vỡ khi nến đóng ra ngoài vùng và nến tiếp theo giữ "
             "được vị trí.",
            "Nếu đã mua nhầm phá vỡ giả: cắt lỗ theo kế hoạch, đừng ôm lệnh chờ 'quay lại' — giá "
             "có thể xuống rất sâu.",
        ],
    },
    {
        "id": "fed-tang-lai-suat",
        "title": "Fed tăng lãi suất bất ngờ",
        "level": "trung_binh",
        "seed": 4303,
        "timeframe": "H1",
        "base": 2680.0,
        "reveal_from": 28,
        "start_balance": 10000.0,
        "summary": "Fed họp và tăng lãi suất mạnh hơn dự kiến — vàng mất giá nhanh khi lãi suất "
                    "thực bật lên.",
        "context": (
            "Thị trường đang tin Fed sẽ giữ nguyên lãi suất. Nhưng tại cuộc họp FOMC, chủ tịch "
             "Fed bất ngờ tuyên bố "
            "tăng thêm 50 điểm cơ bản vì lạm phát quay lại. Lãi suất thực bật lên, USD mạnh và "
             "nắm giữ vàng "
            "bỗng trở nên 'đắt' hơn nhiều."
        ),
        "objective": (
            "Quan sát phản ứng của vàng trước cú sốc lãi suất. Học cách không 'bắt đáy' quá sớm "
             "khi yếu tố "
            "vĩ mô vừa đảo chiều chống lại lệnh mình."
        ),
        "segments": [
            {"bars": 30, "mean": 0.0003, "noise": 0.001, "wick": 0.5},
            {"bars": 10, "mean": -0.0045, "noise": 0.003, "wick": 1.6, "volume": 2.4},
            {"bars": 80, "mean": -0.0018, "noise": 0.0018, "wick": 0.8},
        ],
        "spread": {"base": 0.35, "spikes": [{"from": 30, "to": 34, "value": 3.5}]},
        "slippage": {"base": 0.05, "spikes": [{"from": 30, "to": 34, "value": 0.9}]},
        "events": [
            {"bar": 28, "text": "FOMC đang họp — thị trường im ắng bất thường."},
            {"bar": 30, "text": "Fed tăng lãi suất 50 điểm cơ bản, hơn mọi dự báo. USD bật mạnh."},
            {"bar": 40, "text": "Lợi suất trái phiếu và lãi suất thực tăng tiếp — vàng tiếp tục bị "
                     "bán."},
            {"bar": 75, "text": "Nhịp giảm chậm dần quanh vùng 2.450 — xu hướng chính vẫn là "
                     "giảm."},
        ],
        "debrief": [
            "Lãi suất thực tăng là phe đối thủ lớn nhất của vàng: phản ứng giá sẽ theo vĩ mô, "
             "không theo mong muốn.",
            "Sau cú sốc tin, các nhịp hồi kỹ thuật thường là cơ hội tham gia theo xu hướng giảm, "
             "không phải tín hiệu đảo chiều.",
            "Đừng 'mua vì đã giảm nhiều' ngay sau tin xấu: thị trường có thể tiếp tục đi xa hơn "
             "logic của bạn.",
            "Đợt bật đầu tiên sau tin thường chỉ là phe bán đóng lại lệnh (short covering) — chờ "
             "cấu trúc giá xác nhận.",
        ],
    },
    # ---------------- Khó ----------------
    {
        "id": "di-ngang-noise-can-sl",
        "title": "Đi ngang nhiễu cắn SL",
        "level": "kho",
        "seed": 4401,
        "timeframe": "M15",
        "base": 2550.0,
        "reveal_from": 30,
        "start_balance": 10000.0,
        "summary": "Giá qua lại trong vùng nhiễu, râu nến hai đầu dài — SL đặt sát liên tục bị "
                    "quét trước khi giá "
                    "đi đúng hướng.",
        "context": (
            "Thị trường chờ kết quả phiên họp ngân hàng trung ương sau hai ngày nữa. Thanh khoản "
             "mỏng, "
            "robot quét giá qua lại: mỗi nhịp râu dài hàng chục USD đủ cắn những lệnh SL đặt "
             "sát. Biên độ "
            "tổng khoảng 100 USD nhưng bên trong là mê cung râu nến."
        ),
        "objective": (
            "Sống sót qua vùng nhiễu: tính kích thước lệnh theo ATR, đặt SL ngoài vùng râu, "
            "hoặc chủ động đứng ngoài chờ phá vỡ thật. Học nhận ra khi nào 'không giao dịch' là "
             "quyết định đúng."
        ),
        "segments": [
            {"bars": 140, "mean": 0.0, "noise": 0.0028, "wick": 1.5, "revert": 0.12},
        ],
        "spread": {"base": 0.45},
        "slippage": {"base": 0.08},
        "events": [
            {
                "bar": 50,
                "text": "Râu nến hai đầu dài: vùng nhiễu quét SL cả phe mua lẫn phe bán — chờ "
                 "tin mới có hướng.",
            },
            {"bar": 92, "text": "Vẫn đi ngang: đã nhiều nến râu dài quét cả hai phía."},
            {"bar": 125, "text": "Họp ngân hàng trung ương còn ít giờ nữa — nhiễu còn kéo dài."},
        ],
        "debrief": [
            "SL đặt sát hơn ATR trong vùng nhiễu gần như chắc chắn bị quét dù hướng nhìn đúng.",
            "Mỗi lệnh đều trả spread: trong đi ngang, giao dịch dày = tự chảy máu chi phí.",
            "Giải pháp: thu hẹp tần suất, rộng SL, nhỏ lot — hoặc đứng ngoài và chờ nén ép bật ra.",
            "Kỷ niệm xấu nhất của nhiều người: đúng hướng, đúng vùng, vẫn mất tiền vì kích thước "
             "lệnh quá to.",
        ],
    },
    {
        "id": "dao-chieu-v",
        "title": "Đảo chiều V",
        "level": "kho",
        "seed": 4402,
        "timeframe": "H4",
        "base": 2760.0,
        "reveal_from": 22,
        "start_balance": 10000.0,
        "summary": "Bán tháo dữ dội rồi bật ngược chữ V không đệm — bắt đáy sai là thua lớn, bắt "
                    "đúng là lời đậm.",
        "context": (
            "Một quỹ lớn rút vốn hàng loạt khiến vàng rơi tự do ba phiên. Đến đáy, loạt lệnh "
             "margin bị bung "
            "(margin cascade) đẩy giá xuống cực thấp rồi lập tức nguội. Dòng tiền mua sâu xuất "
             "hiện: thị trường "
            "đảo chiều chữ V, không có vùng tích lũy đệm."
        ),
        "objective": (
            "Quan sát đáy chữ V hình thành. Học cách nhận tín hiệu cạn cung (râu dưới dài, khối "
             "lượng cực đại) "
            "và cách vào lệnh sau đảo chiều bằng việc vào từng phần, không all-in."
        ),
        "segments": [
            {"bars": 34, "mean": -0.004, "noise": 0.002, "wick": 0.9},
            {"bars": 7, "mean": -0.008, "noise": 0.004, "wick": 1.8, "volume": 2.6},
            {"bars": 59, "mean": 0.005, "noise": 0.0025, "wick": 0.8, "volume": 1.4},
        ],
        "spread": {"base": 0.45, "spikes": [{"from": 34, "to": 44, "value": 2.8}]},
        "slippage": {"base": 0.08, "spikes": [{"from": 34, "to": 44, "value": 1.0}]},
        "events": [
            {"bar": 34, "text": "Cú bán tháo tăng tốc: cầu không còn, chỉ có cung."},
            {"bar": 40, "text": "Loạt lệnh margin bị bung — đáy thấp nhất của đợt rơi."},
            {"bar": 45, "text": "Dòng tiền mua sâu bật lên: đảo chiều chữ V đang hình thành."},
            {"bar": 70, "text": "Giá đã lấy lại gần hết vùng giá trước khi rơi — V hoàn chỉnh."},
        ],
        "debrief": [
            "Bắt dao rơi là thua lỗ đắt nhất của người mới: giá giảm nhanh không có nghĩa là giá "
             "rẻ.",
            "Tín hiệu đáy đáng tin: khối lượng cực đại + râu dưới dài + nến sau đó giữ trên vùng "
             "đáy.",
            "Sau đảo chiều V không có đệm để mua rẻ: phải chấp nhận nhập lệnh ở giá kém hơn mong "
             "muốn, vào từng phần.",
            "Những ai phòng hộ (hedging) bằng cách bán thêm khi đang lỗ thường nhân đôi tổn thất "
             "trong chữ V.",
        ],
    },
    {
        "id": "khung-hoang-dia-chinh-tri",
        "title": "Khủng hoảng địa chính trị",
        "level": "kho",
        "seed": 4403,
        "timeframe": "H4",
        "base": 2450.0,
        "reveal_from": 20,
        "start_balance": 10000.0,
        "summary": "Xung đột vũ trang bùng phát: vàng bật vọt theo chiều dọc, spread và trượt giá "
                    "biến động thất thường.",
        "context": (
            "Đêm khuya, tin khẩn: xung đột vũ trang bùng phát tại Trung Đông, các nước lớn có "
             "nguy cơ bị cuốn vào. "
            "Nhà đầu tư đổ xô mua vàng trú ẩn. Giá bật vọt theo chiều dọc, spread giãn mạnh và "
             "trượt giá lớn "
            "vì mọi người "
            "đều mua, không ai bán."
        ),
        "objective": (
            "Giao dịch trong môi trường khủng hoảng: quản lý lệnh khi spread/trượt giá xấu, chốt "
             "lời từng phần, "
            "và không đuổi giá khi nến đã dựng đứng."
        ),
        "segments": [
            {"bars": 20, "mean": 0.0005, "noise": 0.0015, "wick": 0.6},
            {"bars": 4, "mean": 0.016, "noise": 0.005, "wick": 2.0, "volume": 3.5},
            {"bars": 16, "mean": 0.006, "noise": 0.004, "wick": 1.6, "volume": 2.0},
            {"bars": 20, "mean": -0.002, "noise": 0.0035, "wick": 1.4},
            {"bars": 50, "mean": 0.0015, "noise": 0.003, "wick": 1.0, "volume": 1.3},
        ],
        "spread": {
            "base": 0.45,
            "spikes": [{"from": 20, "to": 30, "value": 6.0}, {"from": 56, "to": 60, "value": 2.0}],
        },
        "slippage": {
            "base": 0.08,
            "spikes": [{"from": 20, "to": 30, "value": 2.5}, {"from": 56, "to": 60, "value": 0.8}],
        },
        "events": [
            {"bar": 20, "text": "Tin khẩn: xung đột bùng phát. Giá vàng bật vọt, spread giãn hơn "
                     "gấp 10 lần."},
            {"bar": 28, "text": "Chênh lệch giá giữa các sàn giãn rộng — thanh khoản phân mảnh."},
            {"bar": 56, "text": "Tin đàm phán: rủi ro giảm dần, vàng nhường lại một phần đà tăng."},
        ],
        "debrief": [
            "Vàng là tài sản trú ẩn khi địa chính trị căng: phản ứng đầu tiên luôn mạnh và nhanh "
             "hơn dự đoán.",
            "Trong khủng hoảng, chi phí thực của lệnh (spread + trượt) có thể gấp nhiều lần ngày "
             "thường — tính vào trước khi đặt lệnh.",
            "Chốt lời từng phần ngay khi nến dựng đứng: đà trú ẩn có thể hủy nhanh khi tin đàm "
             "phán xuất hiện.",
            "Đuổi giá sau 3–4 nến tăng vọt thường là mua đu đỉnh đợt trú ẩn, chờ nhịp lùi mới an "
             "toàn.",
        ],
    },
    # ---------------- Siêu kỳ lạ ----------------
    {
        "id": "flash-crash",
        "title": "Flash crash 5% rồi hồi",
        "level": "sieu_ky_la",
        "seed": 4501,
        "timeframe": "M15",
        "base": 2620.0,
        "reveal_from": 36,
        "start_balance": 10000.0,
        "summary": "Chỉ trong 3 nến giá tuột 5% rồi hồi phục gần như toàn bộ — hiện tượng flash "
                    "crash thật sự.",
        "context": (
            "Một lỗi thuật toán tại sàn phái sinh gây hiệu ứng dây chuyền: lệnh bán bị khớp nối "
             "tiếp nhau, "
            "thanh khoản bên mua biến mất tạm thời. Giá tuột hơn 5% chỉ trong 3 nến M15 rồi hồi "
             "phục khi "
            "nhà tạo lập quay lại. Đây là hiện tượng hiếm nhưng có thật trên thị trường."
        ),
        "objective": (
            "Trải qua flash crash từ trong lệnh hoặc ngoài lệnh. Học vì sao SL không bảo vệ bạn "
             "tuyệt đối "
            "trong flash crash và vì sao không nên dùng đòn bẩy tối đa."
        ),
        "segments": [
            {"bars": 36, "mean": 0.0002, "noise": 0.0009, "wick": 0.5},
            {"bars": 3, "mean": -0.018, "noise": 0.004, "wick": 1.5, "volume": 4.0},
            {"bars": 6, "mean": -0.002, "noise": 0.003, "wick": 1.5, "volume": 2.5},
            {"bars": 75, "mean": 0.006, "noise": 0.003, "wick": 0.9, "volume": 1.6},
        ],
        "spread": {"base": 0.35, "spikes": [{"from": 36, "to": 42, "value": 7.0}]},
        "slippage": {"base": 0.05, "spikes": [{"from": 36, "to": 42, "value": 3.0}]},
        "events": [
            {"bar": 36, "text": "Báo giá chớp nhoáng: giá tuột hơn 5% chỉ trong 3 nến, không có "
                     "tin."},
            {
                "bar": 45,
                "text": "Thanh khoản trở lại, nhà tạo lập quay vào — giá bắt đầu hồi phục.",
            },
            {"bar": 60, "text": "Giá đã hồi gần hết vùng flash crash — thị trường như chưa từng có "
                     "chuyện gì."},
        ],
        "debrief": [
            "Trong flash crash, SL khớp xa hơn rất nhiều so với giá đặt vì bên mua/bán biến mất "
             "tạm thời.",
            "Đòn bẩy cao + flash crash = cháy tài khoản trong vài phút dù chỉ nắm lệnh 'an toàn'.",
            "Không có tin thì nghi ngờ đà rơi cực nhanh: flash crash thường hồi phục, nhưng bạn "
             "phải sống sót để hưởng.",
            "Bài học số 1 của quản trị rủi ro: luôn giả định thị trường có thể biến động gấp 5 "
             "lần bình thường bất cứ lúc nào.",
        ],
    },
    {
        "id": "gap-cuoi-tuan",
        "title": "Gap cuối tuần nhảy qua SL",
        "level": "sieu_ky_la",
        "seed": 4502,
        "timeframe": "H1",
        "base": 2700.0,
        "reveal_from": 28,
        "start_balance": 10000.0,
        "summary": "Cuối tuần có tin lớn, thứ Hai mở cửa giá gap +2.2% — lệnh giữ qua cuối tuần "
                    "nhận đủ hậu quả.",
        "context": (
            "Thứ Sáu chiều, thị trường đóng cửa trong im ắng. Đêm Chủ Nhật, tin bất ngờ từ ngân "
             "hàng trung ương "
            "làm thị trường định giá lại hoàn toàn. Thứ Hai sáng mở cửa, giá bật lên gap hơn 2% — "
             "mọi lệnh SL của phe bán "
            "đều bị 'nhảy qua': khớp ở giá mở cửa chứ không phải giá SL."
        ),
        "objective": (
            "Trải qua rủi ro gap: quyết định giữ hay đóng lệnh trước cuối tuần khi có rủi ro tin "
             "lớn. "
            "Quan sát khoảng trống giá trên biểu đồ và hậu quả với những ai giữ lệnh."
        ),
        "segments": [
            {"bars": 28, "mean": 0.0004, "noise": 0.0012, "wick": 0.6},
            {
                "bars": 50,
                "gap": 0.022,
                "mean": 0.0006,
                "noise": 0.0016,
                "wick": 0.7,
                "volume": 1.3,
                "t_jump": 172800,
            },
        ],
        "spread": {"base": 0.35, "spikes": [{"from": 28, "to": 32, "value": 3.0}]},
        "slippage": {"base": 0.05, "spikes": [{"from": 28, "to": 32, "value": 1.0}]},
        "events": [
            {"bar": 27, "text": "Thứ Sáu khép phiên: thị trường đóng cửa cuối tuần — lệnh của bạn "
                     "giữ lại hay đóng?"},
            {"bar": 28, "text": "Thứ Hai mở cửa: gap +2.2% sau tin ngân hàng trung ương. SL của "
                     "lệnh bán bị nhảy qua — khớp ở giá mở cửa 2.764,91 USD chứ không phải "
                     "giá SL."},
            {"bar": 50, "text": "Giá đi tiếp theo hướng gap — người giữ lệnh nghịch chiều chịu "
                     "lỗ vượt xa mức SL đã đặt."},
        ],
        "debrief": [
            "Gap không cho bạn cơ hội cắt lỗ: lệnh bị khớp ở giá đầu tiên có thanh khoản, thường "
             "xa hơn SL rất nhiều.",
            "Trước cuối tuần có sự kiện lớn (bầu cử, FOMC, địa chính trị): giảm size hoặc đóng "
             "hết là lựa chọn kỷ luật.",
            "Lệnh mua trước gap lãi to, nhưng đừng quên: cơ chế gap hai chiều — ngày khác có thể "
             "gap ngược lại bạn.",
            "Trong mô phỏng này, SL của lệnh bán bị gap nhảy qua và khớp ở giá mở cửa — lỗ vượt "
             "xa mức SL đã đặt; thực tế cũng đúng như vậy.",
        ],
    },
    {
        "id": "spread-gian-x20",
        "title": "Spread giãn x20 lúc tin",
        "level": "sieu_ky_la",
        "seed": 4503,
        "timeframe": "M15",
        "base": 2590.0,
        "reveal_from": 36,
        "start_balance": 10000.0,
        "summary": "Bản tin CPI ra, nhà tạo lập rút báo giá: spread từ 0.3 USD nhảy lên 6 USD — "
                    "gấp 20 lần.",
        "context": (
            "Chỉ số CPI Mỹ sắp công bố — bản tin quan trọng nhất tháng. Trước đó vài phút, các "
             "nhà tạo lập "
            "rút dần báo giá để tự bảo vệ. Spread tăng từ 0.3 USD lên 6 USD. Một lệnh mua thông "
             "thường lúc này "
            "phải trả ngay 6 USD/oz chi phí spread chưa kể trượt giá."
        ),
        "objective": (
            "Cảm nhận trực tiếp chi phí spread lúc tin: thử đặt lệnh trong lúc spread giãn và so "
             "với lúc thường. "
            "Học cách lên lịch giao dịch tránh khung tin."
        ),
        "segments": [
            {"bars": 36, "mean": 0.0002, "noise": 0.0008, "wick": 0.5},
            {"bars": 8, "mean": 0.001, "noise": 0.0035, "wick": 2.0, "volume": 2.8},
            {"bars": 76, "mean": 0.0008, "noise": 0.0016, "wick": 0.7},
        ],
        "spread": {"base": 0.3, "spikes": [{"from": 36, "to": 44, "value": 6.0}]},
        "slippage": {"base": 0.05, "spikes": [{"from": 36, "to": 44, "value": 0.8}]},
        "events": [
            {
                "bar": 34,
                "text": "2 phút tới CPI: nhà tạo lập bắt đầu rút báo giá, spread sắp giãn mạnh.",
            },
            {"bar": 36, "text": "CPI công bố: spread nhảy lên 6 USD/oz — gấp 20 lần bình thường."},
            {"bar": 45, "text": "Nến tin đóng, spread co về gần mức thường — thị trường bình ổn "
                     "lại."},
        ],
        "debrief": [
            "Spread không cố định: nó là phần giá bạn trả ngay khi vào lệnh, và lúc tin nó có "
             "thể gấp 20 lần.",
            "Lệnh mua lúc spread 6 USD bắt đầu lỗ 6 USD/oz ngay khi khớp — cần giá đi được 6 USD "
             "mới hòa vốn.",
            "Lịch kinh tế là công cụ miễn phí: biết trước khung tin để né hoặc chủ động giảm size.",
            "Với người giao dịch nhỏ, spread lúc tin là 'thuế' vô hình ăn mòn tài khoản chỉ sau "
             "vài lệnh.",
        ],
    },
    {
        "id": "truot-gia-cuc-lon",
        "title": "Trượt giá cực lớn",
        "level": "sieu_ky_la",
        "seed": 4504,
        "timeframe": "M15",
        "base": 2610.0,
        "reveal_from": 36,
        "start_balance": 10000.0,
        "summary": "Thanh khoản cạn đột ngột: lệnh thị trường bị trượt tới 4 USD so với giá bạn "
                    "thấy trên màn hình.",
        "context": (
            "Giữa phiên Á, thanh khoản bỗng cạn hẳn — các ngân hàng lớn đang tái cân bằng danh "
             "mục, sàn chỉ còn "
            "vài lệnh rời rạc. Giá trên biểu đồ vẫn nhấp nhô nhưng mỗi lệnh thị trường thực hiện "
             "bị trượt tới 4 USD "
            "so với giá hiển thị. Ai bấm lệnh theo giá màn hình đều nhận giá tệ hơn."
        ),
        "objective": (
            "Giao dịch trong môi trường trượt giá lớn: so sánh giá mong muốn và giá khớp thực tế "
             "trên từng lệnh, "
            "rút ra cách hạn chế (limit order, giảm size, chọn giờ thanh khoản)."
        ),
        "segments": [
            {"bars": 36, "mean": 0.0, "noise": 0.001, "wick": 0.6},
            {"bars": 12, "mean": 0.002, "noise": 0.0028, "wick": 1.6, "volume": 1.8},
            {"bars": 72, "mean": 0.0006, "noise": 0.0015, "wick": 0.7},
        ],
        "spread": {"base": 0.35, "spikes": [{"from": 36, "to": 48, "value": 1.8}]},
        "slippage": {"base": 0.1, "spikes": [{"from": 36, "to": 48, "value": 4.0}]},
        "events": [
            {"bar": 36, "text": "Thanh khoản cạn bất thường: sàn cảnh báo lệnh thị trường có thể "
                     "trượt lớn."},
            {"bar": 40, "text": "Các lệnh thị trường đang bị trượt tới 4 USD so với giá hiển thị."},
            {"bar": 49, "text": "Thanh khoản phục hồi, trượt giá co về mức bình thường."},
        ],
        "debrief": [
            "Trượt giá xảy ra cả khi MỞ lệnh lẫn khi ĐÓNG lệnh — thiệt hại cộng dồn hai đầu.",
            "Lệnh thị trường (market) khớp ở giá 'còn lại trên sổ lệnh'; lệnh giới hạn (limit) "
             "giữ giá nhưng có thể không khớp.",
            "Giờ thanh khoản mỏng (cuối phiên Á, ngày lễ): giảm size hoặc tránh hoàn toàn.",
            "Tổng chi phí ẩn của giao dịch = spread + hoa hồng + trượt giá. Với người mới, nó "
             "thường quan trọng không kém tỷ lệ thắng.",
        ],
    },
    {
        "id": "gia-dung-im-bung-no",
        "title": "Giá đứng im rồi bùng nổ",
        "level": "sieu_ky_la",
        "seed": 4505,
        "timeframe": "H1",
        "base": 2640.0,
        "reveal_from": 30,
        "start_balance": 10000.0,
        "summary": "Hàng chục nến gần như đứng im, biên độ vài cent — rồi một cú bùng nổ dọc dữ "
                    "dội.",
        "context": (
            "Một vùng giá siêu chật hẹp kéo dài suốt hai ngày: ATR lao xuống đáy nhiều năm, dân "
             "giao dịch gọi đây là "
            "'khoảng lặng trước cơn bão' (calm before the storm). Rồi từ vùng nén ép đó, giá bùng "
             "nổ dọc với "
            "biên độ nến "
            "gấp chục lần nến trước đó."
        ),
        "objective": (
            "Trải qua cảm giác 'chết chìm' trong vùng giá đứng im rồi chứng kiến cú bùng nổ. Học "
             "cách đợi nén ép, "
            "đặt lệnh phá vỡ với SL hợp lý và không giao dịch bên trong vùng chết."
        ),
        "segments": [
            {"bars": 30, "mean": 0.0, "noise": 0.00015, "wick": 0.3},
            {"bars": 44, "mean": 0.0, "noise": 0.00012, "wick": 0.3, "volume": 0.6},
            {"bars": 5, "mean": 0.012, "noise": 0.003, "wick": 1.5, "volume": 4.0},
            {"bars": 41, "mean": 0.0035, "noise": 0.002, "wick": 0.9, "volume": 1.6},
        ],
        "spread": {"base": 0.4, "spikes": [{"from": 74, "to": 78, "value": 3.0}]},
        "slippage": {"base": 0.05, "spikes": [{"from": 74, "to": 78, "value": 1.0}]},
        "events": [
            {"bar": 50, "text": "Biên độ co siết cực chặt: ATR ở đáy nhiều năm, thị trường đang "
                     "nén."},
            {"bar": 72, "text": "Nến xanh nhỏ nhích lên sát mép trên vùng nén — nỗ lực phá vỡ "
                     "đầu tiên chưa thành."},
            {"bar": 74, "text": "Bùng nổ: nến dọc gấp chục lần bình thường phá khỏi vùng nén ép."},
        ],
        "debrief": [
            "Nén ép kéo dài thường đi trước bùng nổ: mức độ nén càng sâu, cú bật càng mạnh.",
            "Bên trong vùng đứng im, spread ăn gần hết mọi lãi nhỏ — giao dịch ở đó là lãng phí, "
             "đứng ngoài mới đúng.",
            "Lệnh phá vỡ cần SL dưới đáy vùng nén, không phải sát mép: một râu quay đầu cũng đủ "
             "quét SL sát.",
            "Cú bùng nổ đầu tiên thường có trượt giá: lệnh chờ (stop order) khớp tốt hơn là bấm "
             "tay lúc nến đang chạy.",
        ],
    },
    {
        "id": "bien-dong-hai-chieu-dien-loan",
        "title": "Biến động hai chiều điên loạn",
        "level": "sieu_ky_la",
        "seed": 4506,
        "timeframe": "M15",
        "base": 2600.0,
        "reveal_from": 30,
        "start_balance": 10000.0,
        "summary": "ATR gấp 5 lần bình thường, giá nhảy hai chiều liên tục — cả phe mua lẫn phe "
                    "bán đều bị xử.",
        "context": (
            "Mất niềm tin vào mọi số liệu: tin tốt bật lên rồi đổ, tin xấu lao xuống rồi bật "
             "ngược — không chiều nào giữ được quá vài nến. Thị trường "
            "chìm vào trạng thái hỗn loạn hiếm gặp: mỗi nến M15 dao động hàng chục USD, có nến "
             "rộng hơn 150 USD, chiều đi liên tục lật. "
            "Margin call xuất hiện dày đặc ở các tài khoản dùng đòn bẩy."
        ),
        "objective": (
            "Tồn tại trong môi trường biến động điên loạn: học giảm size theo ATR, nới SL, hạ tần "
             "suất, "
            "và nhận ra khi nào tài khoản của bạn đang chịu rủi ro quá mức chỉ vì biến động, "
             "không phải vì lệnh sai hướng."
        ),
        "segments": [
            {"bars": 130, "mean": 0.0, "noise": 0.006, "wick": 2.2, "volume": 1.8, "revert": 0.06},
        ],
        "spread": {"base": 0.6, "spikes": [{"from": 80, "to": 84, "value": 3.0}]},
        "slippage": {"base": 0.1, "spikes": [{"from": 80, "to": 84, "value": 1.2}]},
        "events": [
            {"bar": 35, "text": "Kỷ nguyên hỗn loạn: giá nhảy hai chiều liên tục, ATR gấp 5 lần "
                     "bình thường."},
            {"bar": 80, "text": "Biến động còn tăng thêm — các sàn bắt đầu siết đòn bẩy khẩn cấp."},
            {"bar": 110, "text": "Sau cơn hỗn loạn: ai sống sót đều là người giữ size nhỏ."},
        ],
        "debrief": [
            "Trong biến động hai chiều, cả phe mua lẫn phe bán đều bị xử: hướng đúng không cứu "
             "được size sai.",
            "Công thức sống sót: size nhỏ hơn bình thường nhiều lần, SL rộng hơn ATR, kỳ vọng "
             "lời thu hẹp lại.",
            "Đòn bẩy trong hỗn loạn là máy gặt tài khoản: margin level sụt theo biến động, không "
             "theo hướng lệnh.",
            "Không giao dịch cũng là một vị thế: khi thị trường ngoài khả năng đọc hiểu, tiền "
             "mặt là lệnh tốt nhất.",
        ],
    },
]


def _round2(value: float) -> float:
    return round(value, 2)


def _build_bars(spec: dict) -> list[dict]:
    rng = random.Random(spec["seed"])
    tf_seconds = TIMEFRAME_SECONDS[spec["timeframe"]]
    base_volume = BASE_VOLUME[spec["timeframe"]]
    price = float(spec.get("base", 2650.0))
    timestamp = ANCHOR_TS
    bars: list[dict] = []
    for segment in spec["segments"]:
        timestamp += int(segment.get("t_jump", 0))
        n = int(segment["bars"])
        mean = float(segment.get("mean", 0.0))
        noise = float(segment.get("noise", 0.001))
        wick = float(segment.get("wick", 0.6))
        volume_mult = float(segment.get("volume", 1.0))
        revert = float(segment.get("revert", 0.0))
        gap = float(segment.get("gap", 0.0))
        anchor = price
        for i in range(n):
            timestamp += tf_seconds
            open_price = price * (1.0 + gap) if i == 0 and gap else price
            ret = mean + rng.gauss(0.0, noise)
            if revert > 0.0 and anchor > 0.0:
                ret += (anchor / price - 1.0) * revert
            close_price = open_price * (1.0 + ret)
            wick_frac = rng.uniform(0.15, 0.85) * wick * max(noise, abs(ret))
            high = max(open_price, close_price) * (1.0 + wick_frac)
            low = min(open_price, close_price) * (1.0 - wick_frac)
            volume = int(
                round(base_volume * rng.uniform(0.6, 1.4) * volume_mult * (1.0 + 8.0 * abs(ret)))
            )
            o = _round2(open_price)
            c = _round2(close_price)
            h = min(_round2(high), MAX_PRICE)
            low_v = max(_round2(low), MIN_PRICE)
            h = max(h, o, c, low_v)
            low_v = min(low_v, o, c, h)
            bars.append(
                {
                    "t": timestamp,
                    "o": o,
                    "h": h,
                    "l": low_v,
                    "c": c,
                    "v": max(volume, 1),
                }
            )
            price = close_price
    return bars


def _build_profile(n: int, spec: dict) -> list[float]:
    base = float(spec.get("base", 0.3))
    values = [base] * n
    for spike in spec.get("spikes", []):
        start = max(0, int(spike["from"]))
        end = min(n - 1, int(spike["to"]))
        for i in range(start, end + 1):
            values[i] = float(spike["value"])
    return [_round2(v) for v in values]


def _total_bars(spec: dict) -> int:
    return sum(int(segment["bars"]) for segment in spec["segments"])


_INDEX: dict[str, dict] = {}


def _validate_catalog() -> None:
    ids = [spec["id"] for spec in SCENARIOS]
    if len(ids) != len(set(ids)):
        raise ValueError("Có tình huống bị trùng id.")
    for spec in SCENARIOS:
        if spec["level"] not in LEVELS:
            raise ValueError(f"Tình huống {spec['id']} có mức không hợp lệ: {spec['level']}")
        if spec["timeframe"] not in TIMEFRAME_SECONDS:
            raise ValueError(f"Tình huống {spec['id']} có khung không hợp lệ: {spec['timeframe']}")
        n = _total_bars(spec)
        reveal_from = int(spec["reveal_from"])
        if not 1 <= reveal_from < n:
            raise ValueError(f"Tình huống {spec['id']} có reveal_from không hợp lệ.")
        for event in spec["events"]:
            if not 0 <= int(event["bar"]) < n:
                raise ValueError(f"Tình huống {spec['id']} có sự kiện ngoài phạm vi nến.")
        if not spec["debrief"] or not spec["context"] or not spec["objective"]:
            raise ValueError(f"Tình huống {spec['id']} thiếu bối cảnh/mục tiêu/rút kinh nghiệm.")
        if float(spec["start_balance"]) <= 0:
            raise ValueError(f"Tình huống {spec['id']} có số dư ban đầu không hợp lệ.")
        bars = _build_bars(spec)
        spread_len = len(_build_profile(n, spec["spread"]))
        slippage_len = len(_build_profile(n, spec["slippage"]))
        if spread_len != n or slippage_len != n:
            raise ValueError(f"Tình huống {spec['id']} sai độ dài hồ sơ spread/slippage.")
        if len(bars) != n:
            raise ValueError(f"Tình huống {spec['id']} sinh sai số nến.")
    _INDEX.update({spec["id"]: spec for spec in SCENARIOS})


_validate_catalog()


def list_scenarios() -> list[dict]:
    """Danh sách tóm tắt cho GET /api/scenarios."""
    return [
        {
            "id": spec["id"],
            "title": spec["title"],
            "level": spec["level"],
            "summary": spec["summary"],
        }
        for spec in SCENARIOS
    ]


def get_scenario(scenario_id: str) -> dict | None:
    """Chi tiết đầy đủ cho GET /api/scenarios/{id}; trả None nếu không tồn tại."""
    spec = _INDEX.get(scenario_id)
    if spec is None:
        return None
    bars = _build_bars(spec)
    n = len(bars)
    return {
        "id": spec["id"],
        "title": spec["title"],
        "level": spec["level"],
        "context": spec["context"],
        "objective": spec["objective"],
        "timeframe": spec["timeframe"],
        "reveal_from": int(spec["reveal_from"]),
        "bars": bars,
        "spread": _build_profile(n, spec["spread"]),
        "slippage": _build_profile(n, spec["slippage"]),
        "events": [{"bar": int(event["bar"]), "text": event["text"]} for event in spec["events"]],
        "debrief": list(spec["debrief"]),
        "start_balance": float(spec["start_balance"]),
    }
