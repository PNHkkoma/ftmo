# Thiết kế V2: 100% dữ liệu thật, giải thích từng lệnh

Nguyên tắc: **không còn giá mô phỏng ở bất kỳ đâu**. Thiếu dữ liệu thì báo lỗi rõ ràng, không sinh số thay thế. Không bịa nguyên nhân: kho tin không có thì nói là không có.

## Dữ liệu (do `app/ingest.py` ghi vào `MARKET_DATA_DIR`)
- `XAUUSD_{M15,H1,H4,D1}.csv`: `time`(epoch UTC, giờ mở nến)`,open,high,low,close,volume,spread`(USD). M15 từ 2022-09, H1 từ 2010, D1 từ 2010.
- `calendar.json`: danh sách tăng dần theo `t`: `{t,country,code,name,impact(2|3),unit,mult,digits,actual,forecast,previous,revised}` (số hoặc null). Có cả sự kiện tương lai (`actual` null). unit: 0 không, 1 %, 2 tiền, 4 việc làm, 6 USD, 7 người, 10 thùng, 12 vị thế. mult: 0 không, 1 nghìn, 2 triệu, 3 tỷ, 4 nghìn tỷ.
- `macro.json`: `{DFII10|DGS10|DTWEXBGS|DFEDTARU|SP500: [["YYYY-MM-DD", số], ...]}`.
- `meta.json`: `price_to, calendar_actual_to, macro_to, updated_at, merged_bars_removed`.
- Trong repo: `app/data/events.json` (sự kiện lớn đã kiểm nguồn), `legends.json`, `scenarios.json`.
- Luyện tập chỉ lấy dữ liệu từ **2013-01-01** (`PRACTICE_START`), vì trước đó giờ nến lệch với lịch kinh tế.

Nến trả ra API luôn có dạng `{t,o,h,l,c,v,s}`; `s` = max(spread ghi nhận, 0.20).

## API
| Đường dẫn | Trả về |
|---|---|
| `GET /api/status` | nội dung meta + `ranges` từng khung |
| `GET /api/history?timeframe&bars&window=latest\|random&seed&year?` | như cũ nhưng chỉ dữ liệu thật; bỏ `source`, `regime`. Thiếu dữ liệu: 503 |
| `GET /api/context?timeframe&from&to` | `{calendar:[...], news:[...], macro:{...}}` |
| `POST /api/explain` | giải thích một lệnh đã đóng |
| `GET /api/signals/types`, `GET /api/signals/drill?type&seed` | đề từ lịch sử thật |
| `GET /api/scenarios`, `/api/scenarios/{id}` | tình huống thật |
| `POST /api/analysis` | `{timeframe, at?, fundamentals?}` |
| `GET /api/events` | toàn bộ `events.json` + biến động giá thật tính từ dữ liệu |
| `GET /api/legends` | `legends.json` + kết quả phép thử |

### Một mục `calendar` trong context
`{t, bar_index?, title(tiếng Việt), country, impact, actual, previous (chuỗi đã định dạng, ví dụ "272 nghìn", "0,5%"; null nếu không có; kỳ trước lấy số đã chỉnh `revised` nếu có, không thì `previous`), gold_move: số USD từ giá mở nến chứa tin tới giá đóng nến đó, null nếu chưa có}`. Không bao giờ trả số `forecast` (ước tính của MetaQuotes, sai rất xa đồng thuận thị trường) hay `surprise`.
Bảng tên tiếng Việt cho ít nhất 45 mã Mỹ phổ biến; mã lạ dùng `name` tiếng Anh. Lọc bỏ khỏi context: đấu giá trái phiếu, dầu tồn kho EIA, vị thế CFTC trừ vàng, giàn khoan.
`news`: các mục events.json giao với [from, to], giữ nguyên trường gốc gồm `reveal` (ISO UTC, lúc tin ra công chúng) và `flash` (một câu trung tính, điều người giao dịch biết ngay lúc đó). `title`/`body` có thể nói cả diễn biến giá về sau nên chỉ dùng ở trang kho sự kiện, không hiện khi phiên phát lại chưa đi qua `to` của sự kiện.
`macro`: giá trị DFII10 và DTWEXBGS tại ngày đó (điểm gần nhất ≤ ngày) và thay đổi so với 5 điểm trước đó, kèm ngày số liệu.

## Giải thích lệnh: `services/explain.py`
Vào: `{timeframe, side:"buy"|"sell", entry_time, exit_time, entry, exit, sl|null, tp|null, reason:"sl"|"tp"|"manual"|"stopout"|"end"}` (time = epoch mở nến). Tự đọc nến thật. Nến vào/ra không có trong dữ liệu: 422.

Ký hiệu: A = ATR14 tại nến vào; risk = |entry−sl|, không có SL thì 2A; dir=±1. **Nến then chốt**: trong (vào, ra], nến có mức đi ngược lớn nhất so với giá đóng nến trước (lệnh lãi: mức đi thuận lớn nhất). shock = biên nến then chốt / trung vị biên 100 nến trước nó.
Tin trùng nến then chốt: sự kiện lịch có `t` trong [mở nến − 900 giây, đóng nến), hoặc mục events.json có [from,to] phủ nến đó. Nhiều tin cùng lúc thì chọn **tin đại diện** theo độ quan trọng: `nonfarm-payrolls, fed-interest-rate-decision, consumer-price-index-yy, consumer-price-index-mm, consumer-price-index-ex-food-energy-mm, core-pce-price-index-mm, fomc-press-conference, producer-price-index-mm, retail-sales-mm, gross-domestic-product-qq, ism-manufacturing-pmi, ism-non-manufacturing-pmi, adp-nonfarm-employment-change`, còn lại theo impact (hàm chung `context.pick_key_event`). Tin lịch có cả số thực tế và kỳ trước thì text kèm "(thực tế …, kỳ trước …)". Mọi câu nhắc sự kiện events.json dùng câu `flash` trong dấu «», không dùng `title`; nếu nến then chốt đóng trước `reveal` của sự kiện thì viết "thị trường bàn tán trước tin «flash»" thay cho "trùng thời điểm sự kiện". Phân biệt **tin có lịch** (calendar.json, chữ "tin", được khuyên xem lịch kinh tế) và **sự kiện bất ngờ** (events.json, chữ "sự kiện"); khi sự kiện bất ngờ là yếu tố quyết định, câu cuối của `verdict.text` là: "Tin như vậy không có trong lịch, thứ bảo vệ bạn là cắt lỗ và khối lượng nhỏ."
Tin lớn "biết trước": impact 3 của Mỹ (bỏ đơn trợ cấp thất nghiệp tuần) nằm trong (vào, ra] và trước hoặc tại nến then chốt.

Yếu tố (mỗi yếu tố `{code,title,text,group}`; group: `market` | `avoidable` | `normal` | `info`), xét theo thứ tự, gom tất cả yếu tố đúng:
1. `weekend_gap` (avoidable): nến ra cách nến trước > 24 giờ và giá mở nến ra đã vượt SL.
2. `gap` (market): giá mở nến ra vượt SL nhưng không qua cuối tuần.
3. `news_shock` (market): shock ≥ 2 và có tin/sự kiện trùng nến then chốt (lịch impact 3, hoặc mục events.json phủ nến đó; shock ≥ 3 thì lịch impact 2 cũng tính).
4. `known_event` (avoidable): shock ≥ 1.5 và có tin lớn biết trước trùng nến then chốt (kể cả khi nến đó là nến ra), tin ra trong 24 giờ sau khi nến vào lệnh đóng. Text nêu tên tin, giờ, số thực tế và kỳ trước nếu có, và câu: tin này có sẵn trong lịch trước khi bạn vào lệnh N giờ.
5. `unexplained_shock` (market): shock ≥ 3 và không có tin nào. Text gọn một câu: kho tin không ghi nhận sự kiện nào trùng lúc đó.
6. `news_drift` (market): lệnh lỗ, chưa có `news_shock`, và có mục events.json phủ nến then chốt. Title "Giá đi ngược khi thị trường phản ứng với tin lớn" (verdict.title trùng ý); text nêu tên sự kiện, nến then chốt đi ngược bao nhiêu USD, và nói rõ giá đi ngược dần, hoặc giá nhảy qua khoảng trống nếu nến mở cách giá đóng trước ≥ nửa mức đi.
7. `no_sl` (avoidable).
8. `counter_trend` (avoidable): lúc nến vào đóng cửa, chỉ dùng nến đã đóng ở mỗi khung, EMA20 so với EMA50 ngược hướng lệnh ở cả khung hiện tại lẫn khung lớn hơn (M15,H1→H4; H4→D1; D1 chỉ xét D1), và |EMA20−EMA50| ≥ 0.3A. Text cho người mới: "Lúc bạn mua, giá đang trong xu hướng giảm ở cả khung … (EMA20 nằm dưới EMA50)" (bán: xu hướng tăng, EMA20 nằm trên EMA50).
9. `tight_sl` (avoidable): có SL và risk < 0.995·A (đặt đúng 1 ATR thì không tính).
10. `chase` (avoidable): dir·(entry−EMA20) ≥ 2.5·A.
11. `poor_rr` (info): có SL, TP và |tp−entry|/risk < 1.
12. `swept_then_right` (info): thua vì SL, và trong 40 nến sau đó giá đạt TP (không có TP: đạt entry + 1·risk theo hướng lệnh).
Với lệnh lỗ không có yếu tố market/avoidable nào: thêm `normal_noise` (normal): nhịp biến động bình thường. Chỉ được nói "không có tin" khi danh sách tin impact 3 trùng nến then chốt và events.json giữ lệnh đều rỗng; nếu có tin impact 3 (hoặc sự kiện events.json) trong lúc giữ lệnh nhưng không trùng nến then chốt thì text phải kể: "có tin … nhưng không trùng lúc giá đi ngược mạnh nhất".

`verdict`: `{code, label, title, text}`; `code` ∈ `avoidable` ("Có thể tránh"), `market` ("Chủ yếu do thị trường"), `normal` ("Thua bình thường"), `good_win` ("Thắng đúng bài"), `lucky_win` ("Thắng nhưng có lỗi"), `flat` ("Hòa vốn").
Lệnh lỗ: có `weekend_gap`/`known_event`/`no_sl` → avoidable; không thì có `news_shock`/`gap`/`unexplained_shock`/`news_drift` → market; không thì có `counter_trend`/`tight_sl`/`chase` → avoidable; còn lại normal. Lệnh lãi: có yếu tố avoidable → lucky_win, không → good_win. |lãi lỗ| < 0.05·risk → flat.
Text viết cho người mới, xưng "bạn", 1–3 câu, có số liệu cụ thể của chính lệnh đó. Quan hệ tin–giá phải dùng "trùng thời điểm", "nhiều khả năng", **không khẳng định nhân quả**.

Trả về: `{verdict, factors, key_bar:{t,range,shock,move}, events:[calendar trong khoảng giữ lệnh, tối đa 12, ưu tiên impact 3 và gần nến then chốt], news:[events.json giao khoảng giữ lệnh], macro, after:{hit_tp, bars_to_tp, best_r, worst_r} (40 nến sau khi ra), base_rate:{n, sl_first_pct, tp_first_pct}, coverage:{calendar_to, has_calendar}, lessons:[id bài học liên quan]}`.
`base_rate` chỉ khi có cả SL và TP: lấy tối đa 400 nến vào cách đều từ PRACTICE_START trong cùng khung, cùng chiều, cùng khoảng cách SL/TP tính theo ATR, tối đa 200 nến mỗi lần; SL và TP cùng nến thì tính SL. Phải chạy < 300 ms (có cache theo khóa làm tròn 0.1 ATR).

## Luyện tín hiệu: `services/drill_pool.py` + `signals.py`
Dò mẫu trên nến thật đã đóng, **không nhìn tương lai**. Chạy `python -m app.build_drills` ghi `drills.json` `{built_at, items:[{type,timeframe,t,dir,level?,detail}], stats:{type:{n,win_pct,avg_r,baseline_win_pct}}}`. Đỉnh/đáy xoay (pivot) dùng k=3 nên chỉ được dùng khi đã có 3 nến sau nó. A = ATR14 nến tín hiệu i.
- `breakout_retest` buy: kháng cự R = pivot đỉnh p ∈ [i−60,i−15], có thêm ≥1 pivot đỉnh trước đó trong 0.3A; nến phá b ∈ [i−12,i−2] đóng > R+0.2A, mọi nến giữa p và b đóng < R+0.1A; sau b không nến nào đóng < R−0.1A; nến i: low ≤ R+0.3A, đóng > R, đóng > mở.
- `pinbar_support` buy: ≥2 pivot đáy trong [i−80,i−8] cách nhau ≤0.4A, S là trung bình; nến i: bóng dưới ≥2×thân và ≥60% biên, bóng trên ≤25% biên, biên ≥0.8A, low ≤ S+0.2A, đóng > S. `pinbar_resistance` sell: đối xứng.
- `rsi_bull_divergence` buy: hai pivot đáy gần nhất p1<p2, p2=i−3, cách 8–50 nến, low2 < low1−0.1A, RSI2 > RSI1+4, RSI1<35, nến i đóng > mở. `rsi_bear_divergence` sell: đối xứng (RSI1>65).
- `ema_pullback_up` buy: EMA20>EMA50 suốt 20 nến, EMA50 tăng >0.5A so với 20 nến trước, trong 5 nến trước có giá đóng ≥ EMA20+0.8A, nến i: low ≤ EMA20+0.1A, low > EMA50−0.2A, đóng > EMA20, đóng > mở. `ema_pullback_down` sell: đối xứng.
- `macd_cross` buy: histogram 8 nến trước < 0, nến i > 0, MACD < 0, đóng > mở.
- `bollinger_squeeze_break` buy: độ rộng dải tại i−1 ≤ phân vị 15 của 120 nến, đóng > dải trên, thân ≥60% biên.
- `false_breakout`: R như breakout_retest; nến j ∈ [i−3,i−1] đóng > R+0.1A, nến i đóng < R−0.1A và đóng < mở → sell. Đối xứng ở hỗ trợ → buy.
- `choppy_no_trade` stand_aside: hệ số hiệu quả Kaufman 40 nến <0.12, |EMA20−EMA50|<0.3A, biên 40 nến <6A, không trùng mẫu khác.
Quét H1, H4 từ 2013 và M15 từ 2022-09; cùng loại cách nhau ≥12 nến; cần 130 nến trước và 60 nến sau. Giữ tối đa 200 mẫu mỗi loại, chọn cách đều theo thời gian; thống kê tính trên **toàn bộ** mẫu tìm được.
Thống kê: vào giá đóng nến i cộng spread phía mua, SL 1.5A, TP 3A, tối đa 60 nến, cùng nến tính SL trước. `baseline_win_pct`: cùng cách tính với nến vào lấy đều, cùng chiều.
Đề trả về: như cũ (`type,name,timeframe,bars(100),future(60),signal_index,atr,correct,zone,explanation,checklist`) cộng `id`(dạng `m-<số>` không lộ loại), `time`, `stats`, `spread`. Nội dung checklist/giải thích cập nhật đúng với định nghĩa ở trên.

## Tình huống: `services/scenarios.py`
Đọc `app/data/scenarios.json`; cắt nến thật [from,to]. Trả: `id,title,level,context,objective,timeframe,reveal_from(=start),bars,spread:[s từng nến],slippage:[0...],events:[{bar,t,text,kind:"calendar"|"news",url?,id?}],debrief,start_balance:10000,period:{from,to}`. `events` sinh từ context: lịch impact 3 (và impact 2 nếu tổng < 12); mục news đặt ở nến đầu tiên có t ≥ `reveal` của sự kiện (không phải `from`), text là câu `flash`, kèm trường `id`; tình huống kết thúc trước `reveal` thì không có mục đó. Không dữ liệu: 503.

## Phân tích
`at` (epoch) bỏ trống = mới nhất. Chỉ dùng nến ĐÃ ĐÓNG tại `at`, ở mọi khung; số vĩ mô chỉ lấy ngày trước đó; `as_of` là lúc nến cuối đóng cửa. Trả thêm: `as_of`; `macro_auto:{real_yield:{dir,value,change,date}, dxy:{...}, fed:{dir,rate,last_change,date}}` (so 20 điểm; ngưỡng phẳng: lợi suất 0.05, USD 0.5%; fed: đổi trong 180 ngày gần nhất, tăng=hawkish, giảm=dovish, không=neutral), dùng làm mặc định khi người dùng không gửi; `recent:[lịch impact 3 + news 7 ngày trước; mục news chỉ lấy khi đã công chúng (reveal ≤ at) và hiện bằng câu flash]`; `upcoming:[lịch impact 3 trong 7 ngày sau, chỉ tên, giờ, kỳ trước — không có dự báo]`; `lookback` khi at cách nến cuối ≥ 24 nến: kịch bản nào kích hoạt trước trong 24 nến sau và giá đi bao xa.

## Phép thử cho kho huyền thoại: `services/experiments.py`
Tính từ D1 thật (và macro), cache theo mtime. Mỗi phép thử trả `{title, rows:[{label,value}], conclusion}`; `conclusion` phải trung thực, kể cả khi dữ liệu **không** ủng hộ bài học.
- `sma200`: từ khi đủ 200 nến: giữ vàng liên tục so với chỉ giữ khi đóng trên SMA200 (quyết định cuối ngày, áp ngày sau): tổng lời %, sụt giảm tối đa, số lần ra vào.
- `dot_pha_20`: mua/bán khi đóng vượt đỉnh/đáy 20 ngày, SL 2N (ATR20), thoát khi thủng đáy/đỉnh 10 ngày, mỗi lần một lệnh: số lệnh, tỷ lệ thắng, R trung bình lệnh thắng/thua, tổng R, chuỗi thua dài nhất.
- `cat_lo`: trên mẫu vào cách đều H1 (cả hai chiều): trong các lệnh đã lỗ 1.5A, % đi tiếp tới lỗ 3A trước khi về hòa vốn.
- `chuoi_thua`: từ các lệnh `dot_pha_20`: chuỗi thua dài nhất và vốn còn lại nếu rủi ro 1%, 5%, 10% mỗi lệnh trong chuỗi đó.
- `ngay_tot_nhat`: tổng lời khi giữ từ 2011 so với khi bỏ lỡ 10 ngày tăng mạnh nhất.
- `sut_giam`: sụt giảm lớn nhất của vàng, từ/đến ngày nào, bao nhiêu ngày mới về đỉnh cũ, % cần để hồi.
- `mua_dinh_2011`: mua giá đóng cao nhất năm 2011: lỗ sâu nhất, số năm chờ hòa vốn, giá nay.
- `bong_bong_2011`: giá đóng cuối 4/2010, đỉnh 2011, và 2 năm sau đỉnh.
- `doi_y_2016`: giá đóng 8/11/2016, đáy trong 60 ngày sau, % giảm.
- `don_bay`: từ 2013, % số ngày mà biên ngày đủ xóa sạch tài khoản full ký quỹ ở đòn bẩy 1:20, 1:50, 1:100.
- `tuong_quan`: tương quan lợi suất tháng vàng – S&P 500 trên phần dữ liệu chung, và lời của vàng trong 5 tháng S&P 500 giảm mạnh nhất.

## Giao diện
- Nhãn "dữ liệu mô phỏng" biến mất khắp nơi. Thay bằng "Giá thật XAU/USD" + khoảng ngày + "cập nhật tới …".
- Demo, Giả lập, Luyện tín hiệu: sau mỗi lệnh đóng hiện **ô giải thích** (component chung `js/explain-panel.js`).
- Khi phát lại: **dòng sự kiện** cạnh biểu đồ. Mục news của events.json chỉ hiện từ nến chứa `reveal` trở đi, với text là câu `flash`; lịch kinh tế chỉ hiện số thực tế (khi nến chứa tin đã đóng) và kỳ trước — không có số dự báo. Tin bất ngờ chỉ hiện khi tới.
- Luyện tín hiệu: giấu ngày tháng tới khi chốt. Sau khi chốt: ngày thật, "đọc đúng theo sách" tách khỏi "kết quả thật", tỷ lệ thắng lịch sử của mẫu so với vào ngẫu nhiên, ô giải thích.
- Hai trang mới: `#/huyen-thoai`, `#/su-kien`.
