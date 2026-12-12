# Gold Academy

Website tiếng Việt giúp người mới học đầu tư/giao dịch vàng từ đầu tới mức thành thạo:

- **Học** — 47 bài, 6 chương, có bài kiểm tra; bài nhiều số liệu ghi nguồn.
- **Theo dõi** — giá vàng thế giới, danh mục nắm giữ, nhật ký giao dịch, cảnh báo giá.
- **Demo huấn luyện** — phát lại giá thật từng nến với tài khoản ảo, kèm dòng sự kiện thật.
- **Phân tích** — báo cáo đa khung tại hiện tại hoặc một thời điểm quá khứ, kèm bối cảnh vĩ mô thật.
- **Luyện tín hiệu** — đề cắt từ lịch sử thật; chấm riêng "đọc đúng mẫu" và "kết quả thật".
- **Giả lập** — 18 giai đoạn lịch sử có thật, từ xu hướng êm tới các cú sập.
- **Sự kiện**, **Huyền thoại** — 44 sự kiện lớn và 14 bài học, có nguồn và số đo trên giá thật.

Mỗi lệnh đóng đều có ô giải thích: do tin, do thị trường, do lỗi của mình hay chỉ là nhịp bình thường.
Mọi nội dung mang tính giáo dục, không phải khuyến nghị đầu tư.

Dự án phát triển từ `ftmo`; toàn bộ chiến lược giao dịch tự động, ML, EA MT5 đã được gỡ bỏ
(bản cũ còn trong lịch sử git, commit `0e4e06a`).

## Chạy trên máy

```powershell
python -m pip install -e ".\academy[dev]"
python -m uvicorn app.main:app --app-dir academy --host 127.0.0.1 --port 8000
```

Mở http://127.0.0.1:8000.

## Kiểm tra

```powershell
python -m pytest -q academy/tests
python -m ruff check academy
node --test "academy/tests/js/*.test.mjs"
```

## Triển khai (Docker)

```bash
cp .env.example .env   # chỉnh ACADEMY_BIND / CADDY_DOMAIN nếu cần
sh scripts/deploy.sh
# mở công khai có HTTPS: docker compose --profile public up -d
```

## Dữ liệu

Trang chỉ dùng dữ liệu thật; thiếu file thì báo lỗi, không sinh số thay thế. `data/` không nằm trong git.

| File trong `data/market` | Nguồn |
|---|---|
| `XAUUSD_{M15,H1,H4,D1}.csv` | MT5 tự xuất, đổi sang UTC, đã bỏ nến hỏng 2012–2021 |
| `calendar.json` | Lịch kinh tế MT5 (`scripts/mt5/GaCalendarExport.mq5`) |
| `macro.json` | FRED: lợi suất thực, USD, lãi suất Fed, S&P 500 |
| `drills.json` | `python -m app.build_drills` dò mẫu trên giá thật |

Trên server, `deploy/academy-prices.timer` cập nhật giá mỗi giờ và `deploy/academy-calendar.timer` xuất lại lịch
mỗi chủ nhật (MT5 khởi động lại vài phút). MT5 mất kết nối thì trang giữ dữ liệu cũ và ghi rõ "Giá tới …".

Sự kiện và câu chuyện nằm trong `academy/app/data/`. Sửa xong phải chạy `python scripts/verify_sources.py`.
