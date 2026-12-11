# FTMO Swing 50k: audit và dashboard — 2026-09-05

## Kết luận

Chưa đủ điều kiện bật đặt lệnh tự động. Server giữ DRY_RUN, DEMO_ONLY=true,
LIVE_TRADING=false, AUTO_PROMOTION=false; quyền giao dịch EA và Algo Trading tắt.
Không có cơ chế kỹ thuật nào bảo đảm tuyệt đối không vượt giới hạn khi giá gap,
trượt giá hoặc mất kết nối. Dashboard chỉ quan sát, không cấp quyền giao dịch.

## Quy định và giới hạn nội bộ

Hồ sơ người dùng xác nhận: FTMO-Demo, Free Trial 50.000 USD, Swing / 2-Step.
Không áp dụng nhầm quy tắc 1-Step vào tài khoản này.

| Điều kiện | FTMO 2-Step 50k | Bot hiện tại |
| --- | --- | --- |
| Lỗ ngày | 5% = 2.500 USD | Dừng mở lệnh ở 0,60% = 300 USD |
| Lỗ tổng | 10% = 5.000 USD; sàn equity 45.000 USD | Drawdown nội bộ 3% = 1.500 USD |
| Lỗ tuần | Không phải giới hạn tương ứng trên trang mục tiêu | 1,25% = 625 USD |
| Rủi ro dự kiến mỗi lệnh | Không phải mức FTMO ấn định ở đây | Tối đa 0,20% = 100 USD trước giảm rủi ro |
| Số lệnh | Không thay cho giới hạn yêu cầu server | 2/ngày, 6/tuần; cách ít nhất 60 phút |
| Vị thế đồng thời | Theo rule tài khoản và rủi ro thực | Một vị thế toàn tài khoản, không phải mỗi mã |

Ngày rủi ro reset theo Europe/Prague (CE(S)T), không phải UTC hay giờ Việt Nam.
Daily equity floor = balance đầu ngày Prague − 2.500 USD; P/L gồm lãi/lỗ đang mở,
commission và swap. Sàn tổng là tĩnh theo vốn ban đầu, không trailing.
Nguồn: [FTMO Trading Objectives](https://ftmo.com/en/trading-objectives/),
[FTMO Academy Maximum Daily Loss](https://academy.ftmo.com/lesson/maximum-daily-loss/).

Swing cho phép giữ qua đêm/cuối tuần và không có hạn chế tin tức chung như Standard.
Các bộ lọc tin ±10 phút, giờ mở 06–17 UTC, cutoff thứ Sáu và giới hạn giữ lệnh
là lựa chọn nội bộ thận trọng, không được trình bày như rule bắt buộc của Swing.
Nguồn: [FTMO FAQ](https://ftmo.com/en/).

### Các khoảng trống phải xử lý trước AUTO

- EA thử đóng lại khi PositionClose thất bại nhưng chưa có bộ đếm cứng toàn ngày
  cho yêu cầu đặt/sửa/đóng. Giới hạn số giao dịch không thay thế giới hạn request.
- Chưa có kiểm tra ngày nghỉ và đóng cửa sớm theo từng instrument, phục vụ tránh
  giao dịch nhắm vào gap trước đợt đóng cửa kéo dài.
- P/L lịch sử hiện tổng hợp deal BUY/SELL; cash adjustment hoặc khoản commission
  ghi riêng cần đối chiếu với FTMO Account MetriX. Daily room trên web là ước tính.
- Chưa forward-test khớp lệnh demo, mất kết nối, khôi phục và lỗi đóng lệnh đủ lâu.
- Chưa có bằng chứng lợi nhuận qua walk-forward, stress chi phí, portfolio replay.

FTMO nêu hệ thống tự động quá 2.000 yêu cầu server/ngày là hành vi bị cấm; quy định
cũng bao gồm gap trading và sử dụng tài khoản cá nhân. Không chia sẻ quyền giao dịch
cho bên thứ ba. Nguồn: [Forbidden Trading Practices](https://ftmo.com/en/forbidden-trading-practices/).

## Chiến thuật thực sự đang có trong mã nguồn

1. H4: EMA20/50/200 định hướng xu hướng; ATR percentile lọc biến động quá thấp/cao.
2. H1: EMA20/50 cùng chiều và RSI14 không quá cực đoan.
3. M15: EMA9/20, RSI và độ rộng nến xác nhận ứng viên vào lệnh.
4. LightGBM primary và XGBoost challenger chấm xác suất trên đặc trưng nến, EMA,
   RSI, ADX, ATR, volume, return, spread và thời gian phiên.
5. Chỉ xét ứng viên khi p_win ≥ 0,62, EV ≥ 0,08R, chênh lệch hai model ≤ 0,12,
   sau đó vẫn phải qua mọi kiểm tra rủi ro, dữ liệu, tin và quyền thực thi.

TP 0,60 ATR; SL 0,45 ATR; giữ tối đa thông thường 480 phút, tuyệt đối 720 phút.
Đây là giao dịch thuận xu hướng có mục tiêu ngắn, không phải đoán đỉnh/đáy.
Chốt lời gần không tự tạo ra lợi thế: phải kiểm chứng cả xác suất thua và chi phí.

### Kết quả dữ liệu MT5 thực đã train

| Mã | Số ứng viên | AUC holdout primary | Lệnh qua bộ lọc holdout |
| --- | ---: | ---: | ---: |
| XAUUSD | 5.487 | 0,513697 | 0 |
| USDJPY | 6.757 | 0,515187 | 0 |
| EURUSD | 4.888 | 0,497659 | 0 |

Nguồn kết quả riêng: reports/auto_train/status.json trên server. AUC không phải
tỷ lệ thắng. Không có lệnh qua bộ lọc thì win rate/EV của chiến thuật được chọn
chưa đo được; không thể khẳng định mã nào có xác suất thắng cao nhất.
EURUSD là mã thứ ba để nghiên cứu, không phải lời hứa lợi nhuận.
Hiện chưa có champion được duyệt.

Thu thập dữ liệu MT5 và xuất lịch sử được tự động hóa; trainer kiểm tra mỗi 6 giờ,
bỏ qua dữ liệu chưa thay đổi. Train theo batch có chia thời gian và purge horizon,
không học online mỗi tick và không tự nâng cấp champion. Drift chưa được đánh giá
đầy đủ. Mô hình phải qua kiểm định độc lập trước khi được phép thực thi.

## Truy cập dashboard

Trên PowerShell Windows, giữ cửa sổ tunnel mở:

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 18000:127.0.0.1:8000 -i "$env:USERPROFILE\.ssh\ftmo_vps_ed25519" ftmodeploy@160.250.65.22
```

Mở http://127.0.0.1:18000/ui/ trong trình duyệt. Lấy khóa chỉ-đọc ở cửa sổ SSH
Ubuntu bằng lệnh dưới; chỉ dán vào ô đăng nhập web, không gửi chat:

```bash
cat /opt/ftmo/dashboard-view-key.txt
```

Khóa riêng không dùng được với API bot/admin. Cookie HttpOnly, SameSite Strict,
thời hạn 8 giờ; session mất hiệu lực khi API restart. Không mở cổng 8000/5900 ra
Internet. Các dịch vụ khác trên cổng 80/443 được giữ nguyên.

Web gồm equity/balance/day room, trạng thái MT5/EA, 3 mã × 3 khung nến,
chỉ báo chiến thuật, kết quả train, giới hạn rủi ro, lịch tin và nhật ký.
UI đọc mỗi 15 giây, snapshot MT5 khoảng 60 giây; quote cũ hiển thị rõ.
Equity chart chỉ bắt đầu từ lúc thu snapshot, không dựng dữ liệu lịch sử giả.
Không có nút gửi lệnh, thay rủi ro hoặc duyệt model.

## Kiểm thử lại

Bản triển khai ngày 05/09 đã kiểm tra: 117 test trên Windows và 117 test trong
container Linux; Ruff đạt. Linux còn 180 cảnh báo deprecation ở phép tính thời gian
của dataset, không phải 180 test lỗi. EA biên dịch 0 errors, 0 warnings.
Trình duyệt Edge headless đã kiểm tra đăng nhập/đăng xuất, ba mã, ba timeframe,
đổi múi giờ và màn hình 390 px không tràn ngang. Snapshot thật: balance/equity
50.000 USD, không vị thế/lệnh chờ, quyền Algo/EA đều tắt; quote cuối tuần được
đánh dấu cũ. Đây không phải kiểm thử khớp lệnh hoặc bằng chứng lợi nhuận.

```powershell
python -m pytest -q backend/tests
python -m ruff check --config backend/pyproject.toml backend backtest scripts
node --check backend/app/static/console/console.js
```

Trên VPS:

```bash
cd /opt/ftmo
docker compose ps
curl -fsS http://127.0.0.1:8000/health
systemctl is-active ftmo-mt5 ftmo-health.timer ftmo-backup.timer
```

Kiểm tra trên web: DRY_RUN, Algo tắt, EA execution tắt; dữ liệu có timestamp;
model không có champion; không có lệnh thực. Khi thị trường mở, kiểm tra quote mới,
nến mới, cập nhật dataset và trainer trước khi thiết kế bài forward-test demo.
Đổi mật khẩu root/MT5 từng gửi trong chat; không đưa secrets vào mã nguồn.
