# Trạng thái triển khai FTMO — 05/09/2026

## Đã chạy trên một VPS

- Ubuntu: backend Python, PostgreSQL, Redis và worker train trong Docker.
- MT5 chạy bằng Wine dưới tài khoản `ftmodeploy`, không chạy MT5 bằng root.
- Đã đăng nhập FTMO-Demo, tài khoản Swing demo 50.000 USD.
- Một EA quản lý XAUUSD, USDJPY và EURUSD; không cần mở ba EA riêng.
- Đã thu đủ dữ liệu M15/H1/H4 của cả ba mã, xác nhận quy đổi giờ broker sang UTC.
- EA gửi heartbeat và nến vào backend qua localhost.
- Lịch tin lấy từ MT5, tự cập nhật; tin quan trọng chưa rõ giờ được chặn cả ngày.
- Worker kiểm tra dữ liệu mỗi 6 giờ, train tuần tự, giới hạn 8 CPU / 24 GiB RAM.
- Tự khởi động dịch vụ, giám sát mỗi phút và backup cục bộ hằng ngày.

Đã thử khởi động lại MT5: tự đăng nhập, tải EA và gửi dữ liệu trở lại. Đã thử
phục hồi database từ backup trong container tạm biệt lập, không thay đổi database
đang chạy. Chưa thử reboot cả VPS vì máy còn có ứng dụng khác.

Bản backend hiện tại: **111 tests passed** trên Windows và image Linux; Ruff
sạch. Linux còn cảnh báo deprecation từ tổ hợp NumPy 2.5/pandas 2.x; chưa phải lỗi
thực thi nhưng cần xử lý trước lần nâng dependency tiếp theo. EA biên dịch không
có lỗi hoặc cảnh báo.

## Chưa được coi là bot giao dịch hoàn tất

Lượt train hoàn tất lúc 09:57 UTC ngày 05/09/2026 trên dữ liệu FTMO thật:

| Mã | Số mẫu ứng viên | AUC model chính trên holdout | Lệnh được chọn trên holdout |
|---|---:|---:|---:|
| XAUUSD | 5.487 | 0,5137 | 0 |
| USDJPY | 6.757 | 0,5152 | 0 |
| EURUSD | 4.888 | 0,4977 | 0 |

AUC **không phải tỷ lệ thắng lệnh**. Các kết quả này chưa chứng minh lợi thế;
không có lệnh vượt bộ lọc hiện tại nên chưa đo được kỳ vọng của các lệnh được
chọn. Đã thử khởi động lại worker sau lượt này: cả ba mã báo
`UNCHANGED_REAL_HISTORY`, không train trùng dữ liệu.

Hiện là **DRY_RUN**, không đặt lệnh. `DEMO_ONLY=true`, `LIVE_TRADING=false`;
cả quyền Algo Trading trong MT5 và quyền đặt lệnh của EA đều tắt.

Train thành công chỉ tạo model ứng viên. Không tự đổi model thành champion hoặc
tự bật giao dịch. EURUSD là mã thứ ba để thử nghiệm, không phải cam kết có xác
suất thắng cao nhất. Chốt lời ngắn vẫn phải vượt qua spread, phí và trượt giá.

Trước khi bật lệnh demo còn phải có bằng chứng thật về:

1. Kiểm định cuốn chiếu theo thời gian và kết quả ngoài mẫu đủ số lệnh.
2. Mô phỏng chung cả ba mã với giới hạn rủi ro toàn tài khoản.
3. Giá bid/ask, commission, swap và stress chi phí đã kiểm chứng.
4. Quan sát shadow/forward khi thị trường mở; không lấy dữ liệu cuối tuần làm
   bằng chứng khớp lệnh hoặc báo giá mới.

Các mã chặn trong báo cáo là điều kiện cần xử lý, không phải cờ để sửa thành
`true`. Không hạ ngưỡng chỉ nhằm tạo lệnh. Chưa có bằng chứng đảm bảo lợi nhuận.

## Kiểm tra nhanh trên Ubuntu

```bash
cd /opt/ftmo
docker compose ps
python3 scripts/host_health.py
python3 scripts/status.py
```

Xem báo cáo model chi tiết:

```bash
less /opt/ftmo/reports/auto_train/status.json
docker compose logs --tail=50 auto-trainer
```

`UNCHANGED_REAL_HISTORY` nghĩa là dữ liệu chưa đổi nên không train lặp lại.
`CANDIDATE_TRAINED_NOT_PROMOTED` nghĩa là đã tạo model nhưng chưa được duyệt đặt
lệnh. `/health` trả `ok` chỉ chứng minh API đang phản hồi.

Bạn có thể đóng TigerVNC và cửa sổ SSH tunnel; dịch vụ trên VPS vẫn chạy. Khi cần
mở lại giao diện, xem [hướng dẫn vận hành](UBUNTU_SINGLE_SERVER.md).

## Bảo mật và giới hạn

API/HMAC/admin secrets trên VPS đã được thay mới. Bạn cần đổi mật khẩu root và
MT5 từng gửi trong chat, rồi cập nhật đăng nhập MT5 qua TigerVNC. Không gửi mật
khẩu mới, `.env`, preset EA hoặc bản backup vào chat hay Git.

Backup hiện nằm trên cùng VPS: không thay thế backup ngoài máy. File backup chứa
cấu hình MT5 và các khóa bí mật, phải được bảo vệ. Chưa có kiểm chứng lợi nhuận,
kiểm chứng lệnh demo end-to-end, hoặc phục hồi MT5 sang máy mới.
Nếu tài khoản Free Trial hết hạn, cần đăng nhập demo mới và cập nhật allowlist;
bot không tự đăng ký hay gia hạn tài khoản FTMO.
