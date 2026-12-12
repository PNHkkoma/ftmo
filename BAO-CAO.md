# Báo cáo bàn giao Gold Academy

Ngày 12/12/2026 · bản đang chạy: commit `b2732b2`, nhánh `feature/gold-academy`

**Địa chỉ:** http://160.250.65.22:8330 (công khai, không cần đăng nhập, HTTP)

## Đã có

| Khu | Nội dung |
|---|---|
| Học | 47 bài, 6 chương, 36 câu kiểm tra |
| Theo dõi | Giá vàng thế giới, danh mục, nhật ký, cảnh báo giá |
| Demo huấn luyện | Giao dịch giấy từng nến, dữ liệu mô phỏng hoặc giá thật MT5 |
| Phân tích | Đa khung, chỉ báo, checklist cơ bản, kịch bản |
| Luyện tín hiệu | 11 loại tín hiệu, luyện từng loại hoặc tự nhận diện |
| Giả lập | 15 tình huống, 4 mức từ Dễ tới Siêu kỳ lạ |

## Kiểm tra

- 225 test Python và 82 test JS qua.
- Bài học: Gemini tìm 19 lỗi, GLM sửa, Gemini xác nhận cả 19 đã sửa.
- Ứng dụng: Gemini kiểm 3 vòng. Vòng cuối kết luận **CHƯA ĐẠT** vì 2 lỗi S2 và 1 lỗi S3.
- Sau vòng cuối, GLM sửa 3 lỗi đó (`5bb7e40`). Claude thử lại trên trình duyệt, **Gemini chưa kiểm lại**.
- Sau khi deploy, Claude phát hiện thêm: chế độ "tự nhận diện" lộ đáp án qua mã đề và loại chỉ báo.
  GLM sửa (`b2732b2`), Claude thử lại trên trang thật. **Gemini cũng chưa kiểm lại lỗi này.**
- Trên trang thật: đủ 7 khu và 53 trang bài học/kiểm tra mở được, không báo lỗi; 7 khu và một tình huống
  giả lập không tràn ngang ở 375px.

## Thay đổi trên server

- Dừng và gỡ container bot cũ: `api`, `auto-trainer`, `postgres`, `redis`. Lúc dừng không có lệnh mở hay chờ.
- Tắt 3 lịch chạy của bot: `ftmo-backup`, `ftmo-health`, `ftmo-host-health`.
- Giữ nguyên: volume dữ liệu `ftmo_postgres_data`, `ftmo_redis_data`, thư mục mã cũ, MT5, VNC.
- 28 container của ứng dụng khác không bị khởi động lại.

## Giới hạn cần biết

- Giá thật dùng để luyện tập dừng ở 11/12/2026, không tự cập nhật. Giá trên thanh đầu trang vẫn là giá trực tiếp.
- Danh mục và nhật ký chỉ nằm trong trình duyệt; xóa dữ liệu trình duyệt là mất.
- Chưa có HTTPS. Cần một tên miền để bật.
- EA cũ vẫn gắn trong MT5 nhưng không vào lệnh, vì nó chỉ giao dịch khi nhận tín hiệu từ API đã tắt.

## Khôi phục bot cũ

Bản sao lưu: `/opt/ftmo/backups/pre-academy-20261212T103038Z/` (`database.sql.gz`, `files.tar.gz` gồm cả `.env` cũ).
Chưa diễn tập khôi phục.

```sh
cd /opt/ftmo
docker compose down
tar -xzf backups/pre-academy-20261212T103038Z/files.tar.gz
docker tag ftmo-api-1:pre-academy ftmo-api:latest
docker tag ftmo-auto-trainer-1:pre-academy ftmo-auto-trainer:latest
docker compose up -d --no-build
systemctl enable --now ftmo-backup.timer ftmo-health.timer ftmo-host-health.timer
```
