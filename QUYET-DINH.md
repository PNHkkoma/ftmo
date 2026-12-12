# QUYẾT ĐỊNH

## 12/12/2026 — Thanh tra nội dung bài học (Gemini, vòng 1)
Opus kiểm từng lỗi ND01–ND19 trong .team/review-noidung.json: cả 19 lỗi có trích dẫn và phép tính kiểm lại được, Opus **NHẬN toàn bộ**, giao GLM sửa.
- ND02 (S1, nhạy cảm pháp lý: thiếu cảnh báo CFD/vàng tài khoản chưa được cấp phép tại Việt Nam): NHẬN, không bác nên không cần chủ dự án phân xử. Bài học sẽ thêm cảnh báo pháp lý rõ ràng.
- ND14 (S1, quy đổi giờ mùa hè Mỹ ngược chiều): NHẬN. Chuẩn chung toàn khóa: mùa hè Mỹ (EDT, UTC−4) 8:30 ET = 19:30 VN; mùa đông (EST, UTC−5) 8:30 ET = 20:30 VN; FOMC 14:00 ET = 01:00 VN (hè) / 02:00 VN (đông).
## 12/12/2026 - Bot cũ trên server
Chủ dự án quyết: DỪNG bot cũ khi deploy Gold Academy. MT5/VNC vẫn mở, volume Postgres/Redis và dữ liệu cũ giữ nguyên.

## 12/12/2026 - Thanh tra ứng dụng vòng 1 (Gemini)
Opus NHẬN toàn bộ 15 lỗi (5 S1, 7 S2, 3 S3). A02: khung nhỏ hơn khung đang chọn phải dùng dữ liệu thật của khung đó hoặc ghi 'không có dữ liệu', không sao chép nến. Bài học: test tự động không thay được việc mở từng trang trong trình duyệt.

## 12/12/2026 - Thanh tra ứng dụng vòng 2 (Gemini, Chrome thật)
Không còn S1. Opus NHẬN toàn bộ 8 S2 và 3 S3.
- Khớp lệnh khi có gap (đổi quy ước trong PLAN): nến mở cửa đã vượt qua SL thì SL khớp ở GIÁ MỞ CỬA (xấu hơn SL), cộng spread/trượt giá như thường. TP vẫn khớp đúng giá TP (thận trọng). Nâng ý này của V2-11 thành S2 vì ảnh hưởng hiểu biết về rủi ro.

## 12/12/2026 - Thanh tra ứng dụng vòng 3 (vòng cuối)
Gemini kết luận CHUA_DAT: 12/12 lỗi vòng trước đã sửa, còn 2 S2 do bản sửa gây ra (V3-01, V3-02) và 1 S3 (V3-03). Opus NHẬN cả 3, giao GLM sửa. Hết 3 vòng nên việc deploy chờ chủ dự án quyết (LUAT-TEAM mục 6).
