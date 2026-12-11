# REVIEW — Vòng 1 (Trọng tâm mục B, I và hiện trạng kiểm thử web)

Người thanh tra: **Gemini**  
Phạm vi kiểm tra: Toàn bộ nội dung học `academy/app/static/js/lessons/ch1.js` … `ch6.js`, `lessons-data.js`, `learn.js`, khung giao diện + biểu đồ (`app.css`, `learn-track.css`, `chart.js`, `home.js`), và chạy thử web + kiểm thử tự động tại thời điểm thanh tra. *(Không sửa code hay nội dung.)*

## Tóm tắt theo tiêu chí trọng tâm

- **B1 (6 chương đúng thứ tự):** **ĐẠT** (`ch1` → `ch6` đủ 6 chủ đề theo đúng thứ tự).
- **B2 (≥ 30 bài, phủ đủ chủ đề kỹ thuật & cơ bản):** **ĐẠT** (47 bài, phủ đủ nến, xu hướng, hỗ trợ/kháng cự, MA/EMA, RSI, MACD, Bollinger, ATR, Fibonacci, đa khung, mô hình giá, lãi suất thực, TIPS, Fed/FOMC, DXY, CPI, PCE, NFP, NHTW mua vàng, ETF, COT, địa chính trị, chênh lệch SJC/thế giới).
- **B3 (Quiz chấm điểm + giải thích, lưu trình duyệt qua tải lại trang):** **ĐẠT** (đã bấm thử trên Chrome: 6 chương × 6 câu, báo lỗi khi nộp thiếu, chấm `6/6`, hiện giải thích, lưu `ga.progress` và `ga.quiz` trong `localStorage`, tải lại trang vẫn giữ trạng thái và điểm).
- **I1 (Độ chính xác kiến thức từng chương):** **KHÔNG ĐẠT** — còn 4 lỗi toán học/kiến thức (`L04`–`L07`). *(Ghi nhận `ch1.js` và `ch4.js` đã sửa đúng các lỗi giờ mùa hè ET→VN, ký quỹ CFD và định nghĩa OTC trong bản cập nhật 02:26–02:27).*
- **I2 (Trải nghiệm người mới: giải thích thuật ngữ & hướng dẫn "bắt đầu thế nào"):** **KHÔNG ĐẠT** — còn thiếu giải thích thuật ngữ lần đầu xuất hiện (`L08`) và thiếu hướng dẫn "bắt đầu thế nào" trên trang thực hành (`L09`).
- **I3 (Trực quan, biểu đồ, mobile 375px, nút ≥ 40px, cỡ chữ ≥ 14px, tiếng Việt):** **KHÔNG ĐẠT** — hỏng vẽ biểu đồ khi bật chỉ báo (`L01`), lỗi nút chạm `< 40px` / cắt chữ topbar / cỡ chữ `< 14px` (`L10`). *(Ghi nhận `app.css` lúc 02:28 đã đổi font tiêu đề khỏi `Georgia`, khắc phục lỗi tách dấu tiếng Việt trên Chrome Windows).*
- **Kiểm thử tự động tại thời điểm kiểm tra:** `python -m pytest -q academy/tests` (`81 passed`), `python -m ruff check academy` (`All checks passed!`), `node --check` mọi file `.js` qua, `node --test academy/tests/js/*.test.mjs` (`29/29 pass`) — **nhưng chạy web thật phát hiện 3 lỗi S1 làm sập trang (`L01`, `L02`, `L03`)**.
- **Lưu ý phạm vi chưa nghiệm thu:** Tại thời điểm kiểm tra, mục H (`drill.js`, `api/signals.py`) vẫn ở trạng thái stub `"Đang xây dựng"`, chưa kiểm tra mục A/G6 (chưa chạy giai đoạn T7 gỡ chiến lược cũ và deploy).

---

## Danh sách lỗi (S1 / S2)

### L01
- **Mức:** S1
- **Tiêu chí bị vi phạm:** I3, E1, D1
- **Cách tái hiện (từng bước):**
  1. Khởi động app và mở `http://127.0.0.1:8021/#/phan-tich` (ở `375x812` hoặc `1440x900`).
  2. Giữ mặc định bật `MA 20/50` và `EMA 20/50/200` (hoặc bất kỳ chỉ báo nào trong `indicators.js` có các phần tử đầu là `null`).
  3. Quan sát biểu đồ nến trên `<canvas id="an-chart">`.
- **Bằng chứng:**
  - Trong `academy/app/static/js/indicators.js`, các hàm `sma`, `ema`, `bollinger`, `rsi`, `macd`, `atr` trả về `null` cho các nến đầu tiên chưa đủ chu kỳ.
  - Trong `academy/app/static/js/chart.js` dòng `185` (`_mainRange`): `const x = Number(v); if (isFinite(x)) { if (x < min) min = x; ... }` và dòng `347` (`_drawOverlays`): `const v = Number(ov.values[i]); if (!isFinite(v)) ...`. Trong JavaScript, `Number(null) === 0` và `isFinite(0) === true`. Lỗi tương tự ở `_paneRange` (dòng `413`) và `_drawPanes` (dòng `479`, `491`).
  - Thực tế chạy Chrome tại `#/phan-tich` cho thấy trục giá bị kéo xuống `0` và xuất hiện các đường thẳng đứng tụt từ ~`2.700` xuống `0`, ép toàn bộ biểu đồ nến thành một vạch mỏng ở mép trên canvas.
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Các giá trị `null`/`undefined` của chỉ báo bị bỏ qua (`v === null || v === undefined`), biểu đồ chỉ lấy dải min/max quanh vùng giá XAU/USD (~2.600–2.800) và nến hiển thị rõ nét.
  - *Thực tế:* `null` bị ép thành `0`, hỏng hoàn toàn hiển thị biểu đồ nến mỗi khi có lớp chỉ báo (ảnh hưởng cả `Phân tích` và `Demo` dùng `sma`).

### L02
- **Mức:** S1
- **Tiêu chí bị vi phạm:** C1, C2, C3, C4, G3
- **Cách tái hiện (từng bước):**
  1. Mở `http://127.0.0.1:8021/#/theo-doi` trên trình duyệt.
  2. Quan sát màn hình và Console.
- **Bằng chứng:**
  - Trong `academy/app/static/js/pages/track.js` dòng `145`: `const fmt2 = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });` (là object, không phải hàm).
  - Các dòng `534–537`, `753`, `781`, `938` gọi `fmt2(...)` như hàm.
  - Console Chrome báo lỗi ngay khi mở trang: `TypeError: fmt2 is not a function at update (.../track.js:534:29) at initConverter (.../track.js:542:3) at Module.render (.../track.js:417:3)`. Trang hiển thị khung đỏ `"Không tải được trang — fmt2 is not a function"`. (Bộ test `track-stats.test.mjs` vẫn qua do chỉ import các hàm tính toán thuần, không gọi `render()`).
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Trang Theo dõi hiển thị bình thường (giá vàng, quy đổi, danh mục, nhật ký, cảnh báo), không lỗi console.
  - *Thực tế:* Trang chết ngay lập tức khi điều hướng tới `#/theo-doi`.

### L03
- **Mức:** S1
- **Tiêu chí bị vi phạm:** D1, D2, F1, F2, G3
- **Cách tái hiện (từng bước):**
  1. Mở `http://127.0.0.1:8021/#/demo` hoặc `http://127.0.0.1:8021/#/gia-lap`.
  2. Quan sát màn hình và Console.
- **Bằng chứng:**
  - Cả `academy/app/static/js/pages/demo.js` (dòng `1`) và `academy/app/static/js/pages/scenarios.js` (dòng `1`) đều viết: `import { api, errorMessage } from './api.js';`. Vì hai file nằm trong `js/pages/`, `./api.js` trỏ tới `/static/js/pages/api.js` (không tồn tại) thay vì `'../api.js'`.
  - Console Chrome báo lỗi 404 `http://127.0.0.1:8021/static/js/pages/api.js` và `TypeError: Failed to fetch dynamically imported module`; cả hai trang đều hiện `"Không tải được trang"`.
- **Mong đợi / Thực tế:**
  - *Mong đợi:* `#/demo` và `#/gia-lap` tải đúng `../api.js` và hoạt động đầy đủ.
  - *Thực tế:* Cả hai trang chết ngay khi mở.

### L04
- **Mức:** S2
- **Tiêu chí bị vi phạm:** I1 (độ chính xác kiến thức chương 2)
- **Cách tái hiện (từng bước):**
  1. Mở `#/hoc/ch2-l4` (hoặc đọc `academy/app/static/js/lessons/ch2.js` dòng `108`).
  2. Đối chiếu thời điểm rollover thứ Tư (dòng `98`) với thời điểm bị trừ triple swap theo giờ Việt Nam.
- **Bằng chứng:**
  - Nguyên văn `ch2.js:108`: `"lệnh còn giữ sau điểm chuyển ngày của thứ Tư bị tính swap gấp 3 để bù cho thứ Bảy và Chủ nhật. Người mới hay bất ngờ khi thấy sáng thứ Tư tài khoản trừ một khoản lớn bất thường — đó không phải lỗi, đó là triple swap."`
  - Phép tính: Điểm chuyển ngày (rollover) kết thúc phiên thứ Tư của sàn là `17:00 giờ New York` thứ Tư = `04:00–05:00 sáng thứ Năm giờ Việt Nam` (UTC+7), tương ứng chính mốc `04:00–05:00 sáng giờ VN` đã nêu ở dòng `98` và trong `keyPoints` dòng `112`. Không thể thấy khoản trừ triple swap của ngày thứ Tư vào *"sáng thứ Tư"* (lúc đó mới kết thúc phiên thứ Ba).
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Nêu đúng là **sáng thứ Năm** giờ Việt Nam (`04:00–05:00 sáng thứ Năm`).
  - *Thực tế:* Viết nhầm thành *"sáng thứ Tư"*, khiến người mới đóng/giữ nhầm ngày tránh triple swap.

### L05
- **Mức:** S2
- **Tiêu chí bị vi phạm:** I1 (độ chính xác phép tính ví dụ chương 3)
- **Cách tái hiện (từng bước):**
  1. Mở `#/hoc/ch3-l1` (hoặc đọc `academy/app/static/js/lessons/ch3.js` dòng `12`).
  2. Tính lại thân nến, bóng trên, bóng dưới từ 4 giá OHLC trong ví dụ.
- **Bằng chứng:**
  - Nguyên văn `ch3.js:12`: `"Ví dụ trên XAU/USD khung H1: mở 2310.00, cao 2322.00, thấp 2308.00, đóng 2320.50. Thân tăng 10.50 USD, bóng trên chỉ 1.50 USD, bóng dưới 2.50 USD"`
  - Phép tính: Thân = `2320.50 − 2310.00 = 10.50 USD`; bóng trên = `2322.00 − 2320.50 = 1.50 USD`; bóng dưới = `mở − thấp = 2310.00 − 2308.00 = 2.00 USD` (không phải `2.50 USD`; tổng `10.50 + 1.50 + 2.50 = 14.50` lớn hơn biên độ `cao − thấp = 14.00 USD`).
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Bóng dưới đúng bằng `2.00 USD` (hoặc sửa giá thấp thành `2307.50`).
  - *Thực tế:* Ghi sai phép tính bóng dưới thành `2.50 USD`.

### L06
- **Mức:** S2
- **Tiêu chí bị vi phạm:** I1 (độ chính xác công thức chi phí giao dịch chương 5)
- **Cách tái hiện (từng bước):**
  1. Mở `#/hoc/ch5-l4` (hoặc đọc `academy/app/static/js/lessons/ch5.js` dòng `135`).
  2. Đối chiếu chi phí spread vòng vào–ra với `ch5-l4` dòng `131` và `ch2-l1` dòng `20`.
- **Bằng chứng:**
  - Nguyên văn `ch5.js:135`: `"Với lệnh R:R 1:2 (SL 5 USD/oz), spread 0,4 USD/oz ăn vào cả hai đầu (~0,8 USD/oz vòng vào–ra) lấy đi gần 8% của 1R."`
  - Phép tính:
    1. Một vòng vào–ra (Mua ở Ask, đóng ở Bid; hoặc Bán ở Bid, đóng ở Ask) chỉ trả **1 lần spread** (`0,40 USD/oz`), KHÔNG trả 2 lần (`0,80 USD/oz`). Chính dòng `131` cùng bài đã tính đúng: *"Spread: thường 0,3–0,5 USD/oz; với 0,1 lot (10 oz) là 3–5 USD mỗi vòng vào–ra."*
    2. Nếu vòng vào–ra thực sự tốn `0,8 USD/oz` trên `1R = 5 USD/oz`, tỷ lệ bị ăn mòn phải là `0,8 ÷ 5 = 16%`, mâu thuẫn với con số `8%` (`0,4 ÷ 5 = 8%`) ngay trong cùng câu.
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Ghi đúng spread vòng vào–ra là `0,4 USD/oz` (mất 1 lần spread giữa Ask và Bid), tương ứng `0,4 ÷ 5 = 8%` của `1R`.
  - *Thực tế:* Tính nhầm spread 2 lần thành `~0,8 USD/oz` nhưng lại kết luận `8%`, tự mâu thuẫn cả về cơ chế lẫn số học.

### L07
- **Mức:** S2
- **Tiêu chí bị vi phạm:** I1 (độ chính xác phép tính khối lượng/rủi ro chương 6)
- **Cách tái hiện (từng bước):**
  1. Mở `#/hoc/ch6-l2` (hoặc đọc `academy/app/static/js/lessons/ch6.js` dòng `60`).
  2. Tính rủi ro thực tế tại mức `0,02 lot` theo công thức ở chương 5.
- **Bằng chứng:**
  - Nguyên văn `ch6.js:60`: `"Khối lượng: từ rủi ro tối đa 1% tài khoản. Tài khoản 2.000 USD → rủi ro 20 USD → với 11 USD/oz, vào tối đa 0,01–0,02 lot."`
  - Phép tính: `20 ÷ (11 × 100) = 0,01818 lot`. Nếu vào `0,02 lot` (2 oz) với SL `11 USD/oz`, khoản lỗ khi chạm SL là `0,02 × 11 × 100 = 22 USD = 1,1%` tài khoản — vượt ngưỡng *"rủi ro tối đa 1%"* (`20 USD`) và trái với quy tắc bắt buộc *"làm tròn khối lượng XUỐNG bội 0,01 lot"* đã dạy ở `ch5-l2` (dòng `62`) và `ch6-l4` (dòng `141`).
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Khối lượng tối đa đúng quy tắc `≤ 1%` là `0,01 lot` (rủi ro 11 USD = 0,55%), hoặc nêu rõ `0,01 lot` (làm tròn xuống từ `0,018`).
  - *Thực tế:* Ghi *"vào tối đa 0,01–0,02 lot"* làm người mới vào `0,02 lot` và vượt trần rủi ro tự đặt.

### L08
- **Mức:** S2
- **Tiêu chí bị vi phạm:** I2 (thuật ngữ lần đầu xuất hiện phải có giải thích ngắn)
- **Cách tái hiện (từng bước):**
  1. Đọc tuần tự từ `ch1-l1` đến `ch3-l11` trên `#/hoc`.
  2. Ghi nhận các thuật ngữ/ký hiệu xuất hiện mà chưa được giải thích trước đó hoặc ngay tại chỗ.
- **Bằng chứng:**
  - **Không định nghĩa ký hiệu khung thời gian (`M15`, `H1`, `H4`, `D1`) ở bất kỳ bài nào trong cả 6 chương:** ký hiệu được dùng trực tiếp từ `ch3-l1` dòng `12, 21` (`"khung H1"`, `"của D1"`), `ch3-l2` dòng `47` (`M15`), `ch3-l3` dòng `64` (`H4`) mà người mới từ con số 0 chưa từng được giải thích `H1 = nến 1 giờ`, `H4 = 4 giờ`, `D1 = 1 ngày`, `M15 = 15 phút`.
  - `ch1.js` (`ch1-l4` dòng `158, 159`) dùng `"đặt SL dễ"`, `"Margin call"`, `"có phí swap qua đêm"` trước khi `Stop Loss (SL)` (`ch2-l5`), `margin call` (`ch2-l3`) và `swap` (`ch2-l4`) được giải thích; `ch1-l3` dòng `117` dùng `(backwardation)` không kèm nghĩa ngắn.
  - `ch2.js` (`ch2-l1` dòng `23`; `ch2-l6` dòng `164–165`) dùng `NFP, CPI, FOMC, PCE` không kèm giải thích ngắn (tới Chương 4 mới học).
  - `ch3.js` (`ch3-l2` dòng `41`) dùng `BOS` không giải thích; (`ch3-l3` dòng `66`) dùng `EMA50` trước khi `ch3-l4` dạy EMA; (`ch3-l7` dòng `180`) dùng tiếng lóng `"trong side"` thay vì `"đi ngang"`.
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Mọi thuật ngữ/ký hiệu (`M15/H1/H4/D1`, `SL`, `swap`, `margin call`, `NFP/CPI/FOMC/PCE`, `BOS`, `backwardation`) lần đầu xuất hiện đều có chú thích ngắn 3–8 chữ dễ hiểu cho người mới.
  - *Thực tế:* Nhiều thuật ngữ xuất hiện sớm hoặc không có giải thích ở lần đầu.

### L09
- **Mức:** S2
- **Tiêu chí bị vi phạm:** I2 (mỗi trang thực hành có hướng dẫn "bắt đầu thế nào" ngắn gọn)
- **Cách tái hiện (từng bước):**
  1. Mở `http://127.0.0.1:8021/#/phan-tich` (và kiểm tra mã nguồn `track.js`).
  2. Tìm khối/đoạn hướng dẫn người mới "bắt đầu thế nào" khi mở trang.
- **Bằng chứng:**
  - `academy/app/static/js/pages/analysis.js` (dòng `143–198`) mở thẳng vào các ô chọn `Khung thời gian`, `Seed`, nút `Chạy phân tích`; không có tiêu đề `<h1>` và không có hộp hướng dẫn ngắn gọn "Bắt đầu thế nào" cho người mới (đã kiểm tra trên Chrome 375px: `hasGuide: false`).
  - `academy/app/static/js/pages/track.js` (dòng `229–408`) cũng không có phần hướng dẫn ngắn "Bắt đầu thế nào" cho 4 khu vực trên trang (giá, danh mục, nhật ký, cảnh báo).
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Mỗi trang thực hành (`Theo dõi`, `Demo`, `Phân tích`, `Luyện tín hiệu`, `Giả lập`) có khối/đoạn hướng dẫn ngắn 2–4 bước "Bắt đầu thế nào" cho người mới.
  - *Thực tế:* `Phân tích` và `Theo dõi` chưa có phần hướng dẫn này (`Demo`, `Giả lập` đang lỗi tải, `Luyện tín hiệu` đang stub).

### L10
- **Mức:** S2
- **Tiêu chí bị vi phạm:** I3 (cỡ chữ ≥ 14px nội dung chính trên mobile; nút thao tác chính chạm được ≥ 40px trên 375px)
- **Cách tái hiện (từng bước):**
  1. Mở web ở kích thước viewport `375x812` trên Chrome.
  2. Đo `getBoundingClientRect()` của các nút thao tác và `getComputedStyle().fontSize` các khối nội dung.
- **Bằng chứng (đo trực tiếp trên Chrome `375x812` và ảnh chụp màn hình):**
  - `#menu-toggle` (`academy/app/static/css/app.css:113–114`): CSS đặt `width: 38px; height: 38px` và thiếu `flex-shrink: 0` nên trên `375px` bị bóp còn `35 × 38 px` (`< 40px`).
  - `.topbar-price` (`app.css:128–137, 459`, có `role="button"`): đo được cao `35,3 px < 40 px`, đồng thời khi có giá (`XAU 3.717,24 USD/oz`) bị cắt cụt chữ `z` ở mép phải (`"USD/o"`).
  - Trên `#/phan-tich` ở `375px`: toàn bộ 8 nút chip bật/tắt chỉ báo (`.an-toggle .chip`, `academy/app/static/css/analysis.css:51–60`) cao `31 px < 40 px`.
  - `.btn.small` (`app.css:266`) có `padding: 5px 10px; font-size: 13px` (~32px chiều cao), không đạt 40px khi dùng cho các nút thao tác (`Thử lại`, `Sửa`, `Xóa`, `Ngẫu nhiên`).
  - `.quiz-explain` (`academy/app/static/css/learn-track.css:215`) đặt `font-size: 13.5px < 14px` cho phần giải thích đáp án quiz.
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Nút thao tác trên mobile 375px đạt kích thước chạm tối thiểu `40 × 40 px`, thanh giá trên topbar không bị cắt chữ, và nội dung chính (gồm giải thích quiz) đạt cỡ chữ `≥ 14px`.
  - *Thực tế:* Nút menu chỉ `35 × 38 px`, chip phân tích `31 px`, `.btn.small` ~`32 px`, chữ `"USD/oz"` bị cắt mất chữ `z`, giải thích quiz `13.5px`.

### L11
- **Mức:** S2
- **Tiêu chí bị vi phạm:** I2 / tính nhất quán điều hướng từ Tổng quan
- **Cách tái hiện (từng bước):**
  1. Mở `http://127.0.0.1:8021/#/tong-quan`.
  2. So sánh các thẻ trong mục "Khu học tập" với thanh điều hướng bên trái (`index.html`).
- **Bằng chứng:**
  - `academy/app/static/index.html` (dòng `30–36`) và `app.js` (dòng `3–11`) có 7 mục điều hướng, gồm `Luyện tín hiệu` (`#/luyen-tin-hieu`).
  - `academy/app/static/js/pages/home.js` (dòng `12–18`, mảng `AREAS`) chỉ có 5 thẻ (`Học`, `Theo dõi`, `Demo huấn luyện`, `Phân tích`, `Giả lập`), thiếu hoàn toàn thẻ `Luyện tín hiệu`.
- **Mong đợi / Thực tế:**
  - *Mong đợi:* Trang Tổng quan giới thiệu và dẫn tới đủ 6 khu vực chức năng của ứng dụng.
  - *Thực tế:* Thiếu khu vực `Luyện tín hiệu`.
