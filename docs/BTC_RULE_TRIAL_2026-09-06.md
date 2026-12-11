# BTCUSD demo trial — 6 September 2026

## Cập nhật 02:42 UTC: ĐÃ BẬT LẠI BTCUSD DEMO

Theo yêu cầu trực tiếp của người dùng, đã cho hết hiệu lực hai khóa sự cố (id 1/2) lúc 02:37:49 UTC ngày 06/09/2026, giữ nguyên lịch sử kiểm toán. Kiểm tra sau triển khai lúc 02:42:52 UTC: `DEMO_AUTO`, `auto_entry_ready=true`, không có vị thế mở. Chỉ BTCUSD được giao dịch; ba mã còn lại chỉ nghiên cứu/train. Giữ ngân sách rủi ro dự kiến $10/lệnh gồm phí, một vị thế và cooldown 60 phút; gap/slippage vẫn có thể làm lỗ thực vượt dự kiến.

Đã sửa và kiểm thử việc tái tạo khóa `EXECUTION_RISK_BREACH` khi khóa cũ hết hạn: sự cố mới vẫn khóa lại. Tổng cộng 149 tests đạt. Bộ train định kỳ 6 giờ vẫn chạy, không học từng tick và không tự duyệt model. Kết quả kiểm định BTC vẫn âm; việc bật lại là thử nghiệm demo, không chứng minh chiến thuật có lợi thế.

Review BTC hiện hết hạn 07/09/2026 01:36 UTC (08:36 giờ Việt Nam); phải đánh giá lại thông tin trước khi gia hạn, nếu không bot chặn mở lệnh mới. Các mô tả tạm dừng bên dưới là lịch sử trước lần bật lại này.

## Lịch sử sự cố: TẠM DỪNG MỞ LỆNH trước 02:37 UTC

**Không coi đây là bot đã đủ điều kiện chạy tự do.** Đã chạy một lệnh demo thật qua EA; lệnh đã đóng. Backend giữ `MANUAL_PAUSE` và `EXECUTION_RISK_BREACH`; thu dữ liệu/train/dashboard vẫn hoạt động. Không có vị thế mở ở lần đối chiếu sau lệnh.

| Lệnh demo ngày 06/09/2026 | Kết quả thực từ broker |
| --- | --- |
| Order / position | 535898254 |
| Hướng / volume | BUY BTCUSD / 0.18 lot |
| Mở | 02:00:06 UTC, giá 79,944.58 |
| SL / TP tại broker | 79,895.81 / 80,009.77 |
| Đóng | 02:02:45 UTC, SL, giá 79,893.28 |
| Lỗ do giá | -$9.23 |
| Phí mở + đóng | -$4.68 - $4.67 = -$9.35 |
| Kết quả ròng | **-$18.58** |
| Balance / equity sau đóng | **$49,981.42** |

Lần thử phát hiện hai thiếu sót: broker trả DONE trước khi có deal ID khiến báo cáo cũ ghi FAILED; và dự phòng 10% chưa đủ cho phí crypto. Đã sửa đối soát bất đồng bộ theo order/deal broker, giữ nhật ký bền qua restart, ghi đúng FILLED/CLOSED và tổng phí. Bản ghi FAILED cũ được giữ làm dấu vết kiểm tra, **không phải một lệnh giao dịch thứ hai**.

Đã sửa tính lot: dự phòng commission **0.04% notional mỗi chiều** (4 bps, cao hơn mức xấp xỉ 3.25 bps quan sát được), cộng rủi ro SL trong ngân sách 90% × $10. Kiểm tra bằng chính hàm tính lot của EA sau sửa: stop $50/BTC ở giá khoảng $79,949 cho **0.07 lot**, rủi ro cộng phí dự kiến **$7.98**. Chưa mở lệnh thứ hai để xác nhận khớp sau bản sửa; không tự gỡ khóa rủi ro.

Hành vi trả mã/deal không đồng thời được mô tả trong [MQL5 OrderSend](https://www.mql5.com/en/docs/trading/ordersend). Một lần xác nhận commission không chứng minh mọi điều kiện khớp tương lai; chiến thuật TP ngắn đặc biệt nhạy với phí.

## Phạm vi đang triển khai

- VPS Ubuntu: backend, PostgreSQL, Redis, MT5 qua Wine và bộ train đều trên một server.
- Tài khoản cho phép: `1514532782`, `FTMO-Demo`, Free Trial $50,000 USD / Swing.
- `DEMO_AUTO`, `DEMO_ONLY=true`, `LIVE_TRADING=false`, `AUTO_PROMOTION=false`.
- **Chỉ BTCUSD được đặt lệnh.** XAUUSD, USDJPY, EURUSD tiếp tục thu dữ liệu/train, bị chặn giao dịch trong đợt thử này.
- BTC chạy **rule-only** theo chấp thuận thử nghiệm; không giả lập xác suất ML và không sử dụng model chưa đạt kiểm định.
- MT5 đã báo cả Algo Trading và công tắc execution của EA đều bật lúc 01:59 UTC ngày 06/09/2026.
- Các công tắc bật không đồng nghĩa có quyền vào lệnh: **khóa tạm dừng trong backend hiện vẫn chặn entry**.

## Chiến thuật hiện tại

1. Chỉ dùng nến đã đóng: H4 xác định hướng bằng EMA20/50/200; tránh ATR percentile ngoài 15–90.
2. H1 phải cùng hướng EMA20/50; BUY cần RSI <70, SELL cần RSI >30.
3. M15 đồng thuận EMA9/20, BUY RSI <72 / SELL RSI >28; bỏ nến có range >3 ATR.
4. BTC chỉ vào trong giây 3–60 sau khi nến M15 đóng. Không đặt lại cùng một nến sau khởi động lại.
5. SL = 0.45 ATR M15, TP = 0.60 ATR M15; tối đa 480 phút giữ lệnh. Đây là quy tắc mục tiêu ngắn, không phải khả năng nhận diện chính xác đỉnh/đáy.
6. Vẫn phải qua chốt spread, tin tức, phiên broker, kiểm tra vận hành, rủi ro, xác thực HMAC và khóa tài khoản.

ADX, volume z-score và các chỉ báo trên dashboard không phải tất cả đều trực tiếp quyết định lệnh trong rule-only. Model nghiên cứu sử dụng bộ đặc trưng rộng hơn.

## Giới hạn còn giữ

| Chốt | Giá trị |
| --- | --- |
| BTC rủi ro dự kiến mỗi lệnh | min(0.02%, $10), lấy lot từ OrderCalcProfit của MT5 |
| Dự phòng chi phí sau sửa | tính cả phí mở/đóng 4 bps mỗi chiều trong 90% ngân sách |
| Vị thế/pending trên toàn tài khoản | tối đa 1 vị thế, không vào khi có pending |
| Khoảng cách giữa lần vào lệnh | ít nhất 60 phút |
| Giới hạn 2 lệnh/ngày, 6 lệnh/tuần | chỉ miễn cho BTC trial |
| Dừng nội bộ ngày / tuần / tổng | 0.60% / 1.25% / 3.00% |
| Khóa lời trong ngày | 0.60% |
| Chuỗi thua ngày / toàn cục | 2 / 4; cooldown toàn cục 48 giờ |
| Spread BTC | tối đa $50 và spread/ATR ≤0.12 |
| Gần phiên broker đóng | cấm vào trước 2 giờ; chủ động đóng khi còn ≤10 phút |
| Request EA trong 24 giờ trượt | 100 tổng, ngừng mở mới ở 80 để dành request đóng |

SL nằm ở broker. Lệnh đóng lỗi có backoff lưu bền, không gọi liên tục. Trạng thái đặt lệnh không chắc chắn giữ khóa, không tự gửi lại lệnh để “thử cho được”. Không chạy thêm EA, terminal giao dịch khác hoặc trade tay trên cùng tài khoản.

**$10 là rủi ro dự kiến, không phải bảo đảm mức lỗ tuyệt đối.** Gap, slippage, thanh khoản, mất kết nối và quyết định của FTMO vẫn có thể gây sai lệch. Không thể cam kết “không bao giờ chạm rule”.

Ngưỡng tham chiếu FTMO 2-Step: daily loss 5% ($2,500) tính cả floating/chi phí theo ngày Prague; tổng loss 10%, equity floor $45,000. Dashboard chỉ ước tính; đối chiếu Account MetriX, đặc biệt nếu có điều chỉnh tiền. Không áp dụng cấu hình này cho tài khoản 1-Step/funded khác.

## Phiên, lịch tin và can thiệp thủ công

- MT5 xuất lịch phiên thật của BTC và kiểm tra quote/session mới. Phiên Sydney/Tokyo/London/New York trên dashboard có timezone và DST; đó là nhãn bối cảnh, không thay thế giờ mở cửa broker.
- Lịch kinh tế từ MT5 được xuất định kỳ và nhập vào backend; dữ liệu thiếu/quá hạn sẽ chặn entry theo news guard.
- Chưa có nguồn tự động bao phủ đầy đủ tin crypto đột xuất, bảo trì và ngoại lệ ngày lễ. Cần người kiểm tra và cập nhật dashboard.
- Review BTC đầu tiên hết hạn **07/09/2026 01:36:06 UTC = 08:36:06 giờ Việt Nam**. Hết hạn sẽ dừng lệnh mới; không gỡ SL và không vô hiệu hóa quản lý vị thế đang mở.
- Đã ghi block XAUUSD cho khung bảo thủ quanh Labor Day; BTC không bị gán nhầm lịch bảo trì cTrader sang MT5.

Trong “Phiên thị trường & cảnh báo vận hành” → mở form nhập liệu:

- `NOTE`: ghi chú để theo dõi, **không tự chuyển văn bản thành rule giao dịch**.
- `BLOCK`: chặn lệnh mới cho mã đã chọn hoặc `*`; nhập thời điểm bắt đầu/kết thúc UTC. Block đang hiệu lực luôn thắng REVIEW.
- `REVIEW`: xác nhận bạn đã kiểm tra nguồn tin/bảo trì; tối đa 24 giờ, không xác nhận giả cho những ngày chưa kiểm tra.

Lấy khóa admin riêng trong phiên SSH, không gửi vào chat:

```bash
cat /opt/ftmo/dashboard-admin-key.txt
```

Khóa admin chỉ nhập trong form; không được lưu vào localStorage. Khóa xem không có quyền ghi. Muốn tạm dừng mở lệnh, tạo BLOCK, **không tắt Algo Trading khi vẫn muốn EA quản lý/đóng vị thế**. Không tự xóa khóa Redis nếu chưa đối chiếu broker.

## Mở dashboard từ Windows

Chạy trong PowerShell máy cá nhân và giữ cửa sổ này mở:

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18000:127.0.0.1:8000 -i "$env:USERPROFILE\.ssh\ftmo_vps_ed25519" ftmodeploy@160.250.65.22
```

Mở `http://127.0.0.1:18000/ui/`. Lấy khóa xem trong một cửa sổ SSH khác:

```bash
cat /opt/ftmo/dashboard-view-key.txt
```

API và VNC chỉ bind localhost; không cần mở cổng 8000/5900 ra Internet. Đóng TigerVNC hay SSH tunnel chỉ mất giao diện, không dừng các dịch vụ bot trên VPS.

## Train và ý nghĩa kết quả

Kết quả BTC sau khi tính phí hai chiều, model `20260906T021355Z-f6358ba3320c`:

- 8,999 mẫu ứng viên; train 5,391 / calibration 1,796 / holdout 1,800; purge 12 mẫu.
- Holdout từ 16/03 đến 05/09/2026. AUC LightGBM 0.5794, XGBoost 0.5870 — **không phải tỷ lệ thắng**.
- Lọc ML ngưỡng 0.62 chọn **0 lệnh**.
- Rule-only tham chiếu: **537 lệnh không chồng lấn**, net win rate **36.31%**, kỳ vọng **−0.8709R/lệnh**. Stress chi phí ×1.5: −1.2800R, ×2: −1.6891R.
- Không có cơ sở để bật lại chiến thuật BTC này. Giữ khóa giao dịch; cần thiết kế/kiểm định lại chiến thuật sau chi phí, không nới ngưỡng ML hoặc tăng lot để ép bot giao dịch.
- R trong báo cáo là khoảng SL theo giá, chưa cộng phí; không quy trực tiếp mỗi R thành $10 sau khi thay đổi cách tính lot.

- Thu nến thật M15/H1/H4 từ terminal FTMO; train LightGBM + XGBoost tuần tự mỗi 6 giờ khi dữ liệu/pipeline thay đổi, 8 luồng CPU, container giới hạn 24 GiB RAM.
- BTC nghiên cứu có cả cuối tuần, không áp cửa sổ forex 06–17 UTC. Lịch bảo trì lịch sử và khớp lệnh bid/ask vẫn chưa được kiểm chứng đầy đủ.
- Sau lệnh thử, pipeline đã bổ sung commission theo notional ở **cả giá vào và giá ra**, không còn giả định phí BTC bằng 0. Mức nghiên cứu 4 bps mỗi chiều + spread lịch sử + $5/BTC slippage giả định; `cost_model_confirmed=false` vẫn giữ ở bằng chứng model vì chưa có xác nhận tick/maintenance đầy đủ.
- Giờ lịch sử mơ hồ do DST được cách ly rõ trong quality report; CSV gốc không sửa. M15 bỏ 2 dòng, H1 bỏ 6, H4 bỏ 5 trong export đã kiểm tra đầu tiên. Không nội suy thời gian để làm đẹp dữ liệu.
- Chia train/calibration/holdout theo thời gian và purge nhãn chồng lấn; không trộn ngẫu nhiên tương lai vào train.
- `selected_strategy` là kết quả **có lọc ML**; `rule_only_ohlc_reference` là tham chiếu rule-only trên holdout, không lọc ML, tránh lệnh chồng lấn và giữ cooldown 1 giờ.
- Cả hai vẫn là OHLC research: chưa replay đầy đủ account-wide floating drawdown, chuỗi thua, tin tức, chi phí tick và maintenance. Không coi win rate này là xác suất thắng của lệnh kế tiếp.
- AUC không phải win rate. Train thành công không chứng minh lợi nhuận. Không tự promote model, không tự sửa rule theo từng tick, không tự tăng rủi ro.

## Kiểm tra / khôi phục

```bash
cd /opt/ftmo
docker compose ps
curl -fsS http://127.0.0.1:8000/health
systemctl is-active ftmo-mt5 ftmo-health.timer ftmo-backup.timer
docker compose logs --tail=30 api auto-trainer
```

Test source local: `python -m pytest -q backend/tests` và `python -m ruff check backend backtest scripts`.

Đã kiểm tra 148 tests, Ruff, biên dịch EA 0 lỗi/0 cảnh báo, dashboard 4 mã × 3 khung thời gian, mobile 390px không overflow/JS error. Tests được cách ly khỏi `.env` deploy và dùng SQLite trong RAM. Các test không thay thế forward test; chính lệnh demo đã phát hiện thiếu sót không xuất hiện trong unit test.

Backup gồm DB, cấu hình riêng, profile MT5, model và các file chống đặt trùng/đếm request. Backup hiện nằm trên cùng VPS: **chưa có bản sao off-host**. Cần đổi các mật khẩu/secret đã từng gửi vào chat; phải cập nhật đồng bộ backend và EA, không đổi một phía rồi để bot mất kết nối.

Backup sau sửa: `/opt/ftmo/backups/20260906T021759Z`, đã kiểm tra gzip/hash. EA triển khai có SHA256 `168e380b9078582a4a3a3d11054ecf51e6bd243c61ede303eead49ed333164b8`.

Trạng thái cuối: `auto_entry_ready=false`, `SYSTEM_PAUSED`, 0 vị thế, một giao dịch broker đã đóng; outbox entry/close đã đối soát hết. Chỉ được gỡ khóa sau khi xem xét sự cố và kế hoạch thử tiếp; **không dùng nút resume/xóa Redis như cách sửa lợi thế âm**.

Nguồn tham chiếu: [FTMO Trading Updates](https://ftmo.com/en/trading-updates/), [Forbidden Trading Practices](https://ftmo.com/en/forbidden-trading-practices/), [MT5 SymbolInfoSessionTrade](https://www.mql5.com/en/docs/marketinformation/symbolinfosessiontrade).
