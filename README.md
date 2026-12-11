# Gold Academy

Website tiếng Việt giúp người mới học đầu tư/giao dịch vàng từ đầu tới mức thành thạo:

- **Học** — 6 chương từ nền tảng tới kế hoạch giao dịch, có bài kiểm tra; tiến độ lưu trong trình duyệt.
- **Theo dõi** — giá vàng thế giới, danh mục vàng nắm giữ, nhật ký giao dịch và thống kê, cảnh báo giá.
- **Demo huấn luyện** — phát lại biểu đồ từng nến và giao dịch giấy với tài khoản ảo XAU/USD.
- **Phân tích** — biểu đồ với chỉ báo và báo cáo phân tích tự động theo đa khung + yếu tố cơ bản.
- **Giả lập** — tình huống từ dễ tới siêu kỳ lạ (flash crash, gap, spread giãn, trượt giá…), có rút kinh nghiệm.

Mọi nội dung mang tính giáo dục, không phải khuyến nghị đầu tư. Dữ liệu mô phỏng luôn được ghi nhãn.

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

Dữ liệu giá thật (tùy chọn): đặt `data/market/XAUUSD_M15.csv`, `XAUUSD_H1.csv`, `XAUUSD_H4.csv`, `XAUUSD_D1.csv`
với cột `time,open,high,low,close,volume`. Không có file thì ứng dụng dùng dữ liệu mô phỏng.
