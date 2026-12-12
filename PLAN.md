# PLAN — Gold Academy (Opus giữ thiết kế; GLM làm; Gemini thanh tra)

Đọc `LUAT-TEAM.md` và `TIEU-CHI.md` trước. Không đổi thiết kế dưới đây. Không chạy `git commit`, không deploy, không xóa file ngoài phạm vi việc được giao.

## Kiến trúc (đã chốt)

- Ứng dụng mới nằm trong thư mục `academy/`. Python 3.12, FastAPI, Uvicorn, httpx, Pydantic. Frontend: HTML + CSS + JavaScript thuần (ES modules, không bước build, không CDN, không framework). Biểu đồ vẽ bằng `<canvas>` tự viết.
- Giữ ngôn ngữ thiết kế của `backend/app/static/console/console.css` cũ (nền `#f7f6f3`, giấy trắng, chữ `#242624`, xanh `#346538`, tiêu đề Georgia, sidebar trái, badge, panel, bo góc 10px). Thêm điểm nhấn vàng `#b8860b` cho thương hiệu "Gold Academy".
- Dữ liệu người dùng (tiến độ học, danh mục, nhật ký, cảnh báo) lưu `localStorage` với tiền tố `ga.`. Không có đăng nhập, không có database.
- Toàn bộ chữ hiển thị bằng tiếng Việt có dấu, UTF-8.

```
academy/
  pyproject.toml          # deps: fastapi, uvicorn[standard], httpx, pydantic; dev: pytest, ruff
  Dockerfile              # python:3.12-slim, uvicorn app.main:app --host 0.0.0.0 --port 8000
  app/
    __init__.py
    main.py               # tạo app, include routers, mount /static, GET / trả static/index.html
    config.py             # Settings từ env: PRICE_URL, PRICE_CACHE_SECONDS=60, MARKET_DATA_DIR=/srv/data/market
    api/health.py         # GET /health -> {"status":"ok"}
    api/market.py         # /api/price, /api/history
    api/scenarios.py      # /api/scenarios, /api/scenarios/{id}
    api/analysis.py       # POST /api/analysis
    services/market_sim.py   # sinh nến OHLCV tất định theo seed (random.Random(seed)), có chế độ: trend_up, trend_down, range, volatile, shock
    services/market_data.py  # đọc CSV thật nếu có ở MARKET_DATA_DIR/XAUUSD_{TF}.csv (cột time,open,high,low,close,volume; time là unix giây hoặc ISO), nếu không thì dùng market_sim
    services/price_feed.py   # lấy giá vàng sống qua httpx (mặc định https://api.gold-api.com/price/XAU, đọc field "price"), cache, timeout 5s, lỗi thì trả error rõ ràng
    services/rate_limit.py   # giới hạn theo IP trong bộ nhớ (vd 60 req/phút cho /api/price)
    services/indicators.py   # sma, ema, rsi, macd, bollinger, atr, pivots, fibonacci, swing high/low
    services/analysis.py     # sinh báo cáo chuyên gia tiếng Việt
    services/scenarios.py    # danh mục tình huống + sinh dữ liệu
    static/index.html
    static/css/app.css
    static/js/app.js         # router theo hash: #/tong-quan #/hoc #/hoc/<bai> #/theo-doi #/demo #/phan-tich #/gia-lap #/gia-lap/<id>
    static/js/api.js         # fetch wrapper, báo lỗi thân thiện
    static/js/chart.js       # CandleChart(canvas): vẽ nến, overlay đường, vùng phụ (RSI/MACD), đường ngang (SL/TP/entry), resize, devicePixelRatio
    static/js/indicators.js  # bản JS của sma/ema/rsi/macd/bollinger/atr cho overlay
    static/js/sim-engine.js  # PaperAccount: số dư, lệnh, SL/TP, margin, lãi/lỗ, spread, trượt giá; dùng chung cho Demo và Giả lập
    static/js/storage.js     # đọc/ghi localStorage có kiểm lỗi JSON
    static/js/lessons-data.js # gộp chương: export CHAPTERS, ALL_LESSONS, findLesson(id)
    static/js/lessons/ch1.js … ch6.js # mỗi file export default {id,title,summary,lessons[],quiz[]}
    static/js/pages/home.js, learn.js, track.js, demo.js, analysis.js, scenarios.js
  tests/                  # pytest cho mọi service và route
```

### Hợp đồng API (mọi bên phải theo đúng)

- `GET /health` → `{"status":"ok"}`
- `GET /api/price` → `{"price": float|null, "currency":"USD", "unit":"oz", "source": str, "as_of": ISO8601|null, "error": str|null}`. Không bao giờ trả 500 khi nguồn lỗi.
- `GET /api/history?timeframe=M15|H1|H4|D1&bars=50..2000&seed=0..2147483647&regime=auto|trend_up|trend_down|range|volatile` → `{"timeframe","simulated":bool,"source":str,"bars":[{"t":int unix giây,"o","h","l","c","v"}]}`. Tham số sai → 422. Giá mô phỏng quanh vùng 1800–4500 USD, biến động hợp lý theo khung.
- `GET /api/scenarios` → `[{"id","title","level":"de|trung_binh|kho|sieu_ky_la","summary"}]`
- `GET /api/scenarios/{id}` → `{"id","title","level","context","objective","timeframe","reveal_from":int,"bars":[...],"spread":[float USD mỗi nến],"slippage":[float USD mỗi nến],"events":[{"bar":int,"text":str}],"debrief":[str],"start_balance":float}`. Không có → 404.
- `POST /api/analysis` body `{"timeframe":"H1","seed":int,"bars":[...]|null,"fundamentals":{"real_yield":"up|down|flat","dxy":"up|down|flat","fed":"hawkish|dovish|neutral","geopolitics":"high|normal|low","cb_buying":"strong|normal|weak"}}` (fundamentals tùy chọn) → `{"timeframe","trend":{"H4":..,"H1":..,"M15":..} (mỗi cái "tang|giam|di_ngang"), "momentum":{"rsi":float,"macd_hist":float,"text":str},"volatility":{"atr":float,"atr_pct":float,"text":str},"levels":{"support":[float],"resistance":[float]},"fibonacci":{...},"pivots":{...},"fundamental_score":int -10..10,"bias":"tang|giam|trung_lap","scenarios":{"bull":{"trigger","target","invalidation","text"},"bear":{...}},"summary_vi":str,"disclaimer":str}`. Nếu `bars` null thì dùng `/api/history` cùng seed. Đa khung được dựng bằng cách gộp nến.

### Quy ước giao dịch giấy (sim-engine.js)
1 lot XAU/USD = 100 oz; lãi/lỗ = (giá đóng − giá mở) × 100 × lot × hướng. Đòn bẩy mặc định 1:100, margin = giá × 100 × lot / đòn bẩy. Lệnh Buy khớp ở ask = close + spread/2, Sell khớp ở bid = close − spread/2, cộng trượt giá nếu có. SL/TP kiểm bằng high/low của nến kế tiếp (nếu cả hai chạm trong một nến, coi như SL chạm trước); nếu nến mở cửa đã vượt qua SL (gap) thì SL khớp ở giá mở cửa, không phải giá SL. Margin level < 50% → tự đóng lệnh lỗ nhất (stop out). Lỗi kỷ luật: không SL, rủi ro > 2% số dư/lệnh, nhồi lệnh ngược hướng khi đang lỗ.

## Việc (mỗi việc một phiên, chỉ sửa file được giao)

- **T1 — Backend lõi** (GLM-5.3): `academy/pyproject.toml`, `Dockerfile`, `app/__init__.py`, `main.py`, `config.py`, `api/health.py`, `api/market.py`, `services/market_sim.py`, `market_data.py`, `price_feed.py`, `rate_limit.py`, `indicators.py`, `tests/test_market.py`, `tests/test_indicators.py`, `tests/conftest.py`. Router scenarios/analysis chưa có thì main.py vẫn include sẵn (tạo file router rỗng hợp lệ). Xong khi pytest + ruff qua.
- **T2 — Nội dung học** (GLM-5.2): chỉ `academy/app/static/js/lessons-data.js`. Đúng B1–B3: 6 chương, ≥30 bài, mỗi bài có `id`, `title`, `minutes`, `body` (HTML đơn giản: p, h3, ul, li, strong, em, table, code), `keyPoints`; mỗi chương có `quiz` ≥5 câu `{q, options[4], answer, explain}`. Nội dung chính xác, thực tế, có ví dụ số với XAU/USD, có phần chênh lệch giá SJC – thế giới. Xong khi `node --check` qua và import được.
- **T3 — Khung giao diện** (GLM-5.3): `static/index.html`, `css/app.css`, `js/app.js`, `js/api.js`, `js/storage.js`, `js/chart.js`, `js/indicators.js`, `js/sim-engine.js`, `js/pages/home.js`. Các trang khác dùng stub `export function render(root){...}` cho tới khi có việc riêng. Responsive 375/1440, sidebar thành menu trên mobile.
- **T4 — Học + Theo dõi** (GLM-5.2): `js/pages/learn.js`, `js/pages/track.js` (+ CSS nối thêm vào cuối `app.css` trong khối chú thích `/* learn+track */`). Đúng B3, C1–C4.
- **T5 — Demo + Giả lập** (GLM-5.3): `services/scenarios.py`, `api/scenarios.py`, `tests/test_scenarios.py`, `js/pages/demo.js`, `js/pages/scenarios.js` (+ CSS khối `/* demo+scenarios */`). Đúng D1–D2, F1–F2.
- **T6 — Phân tích** (GLM-5.2): `services/analysis.py`, `api/analysis.py`, `tests/test_analysis.py`, `js/pages/analysis.js` (+ CSS khối `/* analysis */`). Đúng E1–E3.
- **T8 — Luyện tín hiệu** (GLM-5.3): `services/signals.py`, `api/signals.py`, `tests/test_signals.py`, `js/pages/drill.js`, `css/drill.css`, `academy/tests/js/drill.test.mjs`. Đúng H1–H4. API: `GET /api/signals/types` → `[{"id","name","description","bias":"long|short|none"}]`; `GET /api/signals/drill?type=<id>|random&seed=int` → `{"id","type","name","timeframe","bars":[... tới nến tín hiệu],"future":[... 30–60 nến tiếp],"signal_index":int,"atr":float,"correct":"buy|sell|stand_aside","zone":{"from_index","to_index","price_low","price_high"},"explanation":str,"checklist":[str]}`. Route `#/luyen-tin-hieu` (Opus gắn sẵn vào menu và router).
- **T9 — Dữ liệu giá thật XAU/USD** (GLM-5.3, sau T6): server có `data/market/XAUUSD_{M15,H1,H4,D1}.csv` xuất từ MT5 (cột `time` unix giây, `open,high,low,close,volume`; M15 từ 2022, H1 từ 2010, H4 từ 2004, D1 từ 2010). Sửa `services/market_data.py`, `api/market.py`, `tests/test_market.py`: `/api/history` thêm `source=sim|real` (mặc định `sim`) và `window=latest|random` (mặc định `latest`). `real`+`latest` → N nến mới nhất; `real`+`random` → một đoạn N nến liên tiếp chọn tất định theo seed trong lịch sử. Phản hồi thêm `"period":{"from":ISO,"to":ISO}`. Đọc CSV một lần rồi cache theo (đường dẫn, mtime). Không có CSV mà xin `real` → trả dữ liệu mô phỏng kèm `simulated:true` và `"notice"` giải thích. Thêm `GET /api/market/sources` → `{"real_available":{"M15":bool,...},"ranges":{...}}`. `POST /api/analysis` nhận thêm `source` như trên. Frontend: `demo.js` và `analysis.js` thêm lựa chọn "Dữ liệu: Mô phỏng / Giá thật XAU/USD (MT5)" (ẩn nếu server không có), hiện khoảng thời gian thật của đoạn đang luyện, giữ nhãn mô phỏng khi là mô phỏng.
- **T7 — Gỡ chiến lược cũ** (Opus làm): xóa `backend/`, `backtest/`, `mt5/`, `models/`, script giao dịch, systemd MT5; viết lại `docker-compose.yml`, `Caddyfile`, `scripts/deploy.sh`, `README.md`, `.env.example`, `Makefile`.

Thứ tự: T1, T2, T3 song song → T4, T5, T6 song song → T7 → thanh tra Gemini → sửa → deploy.

## Lệnh kiểm tra
```
python -m pytest -q academy/tests
python -m ruff check academy
node --check <mọi file .js trong academy/app/static/js>
```
