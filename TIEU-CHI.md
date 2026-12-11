# Tiêu chí đạt — Gold Academy (đóng băng sau khi duyệt)

Sản phẩm: một website tiếng Việt giúp người mới đi từ con số 0 tới mức thành thạo đầu tư/giao dịch vàng (XAU/USD và vàng vật chất), phát triển từ dự án `ftmo`, đã gỡ bỏ toàn bộ chiến lược giao dịch tự động.

Mỗi dòng dưới đây kiểm được bằng ĐẠT / KHÔNG ĐẠT.

## A. Gỡ bỏ chiến lược cũ
- A1. Ứng dụng chạy không cần MT5, EA, model ML, Postgres, Redis, auto-trainer. Không còn route `/v1/signal`, `/v1/execution`, `/v1/admin`.
- A2. `docker-compose.yml` chỉ còn dịch vụ web (`api`) và Caddy (profile `public`). Không còn import `lightgbm`, `xgboost`, `sklearn`, `redis`, `psycopg` trong mã ứng dụng.

## B. Học (lộ trình từ đầu tới cuối)
- B1. Có ít nhất 6 chương theo thứ tự: Nền tảng về vàng; Cơ chế thị trường (spread, pip, lot, đòn bẩy, margin, swap, phiên); Phân tích kỹ thuật; Phân tích cơ bản & chỉ số vĩ mô; Quản lý rủi ro & tâm lý; Xây kế hoạch giao dịch.
- B2. Tổng cộng ít nhất 30 bài. Phân tích kỹ thuật phủ đủ: nến, xu hướng, hỗ trợ/kháng cự, MA/EMA, RSI, MACD, Bollinger, ATR, Fibonacci, đa khung thời gian, mô hình giá. Phân tích cơ bản phủ đủ: lãi suất thực, Fed/FOMC, DXY, CPI, PCE, NFP, lợi suất TIPS, ngân hàng trung ương mua vàng, dòng tiền ETF, COT, địa chính trị, chênh lệch SJC/thế giới.
- B3. Mỗi chương có bài kiểm tra trắc nghiệm, chấm điểm và giải thích đáp án. Tiến độ học lưu trong trình duyệt và còn sau khi tải lại trang.

## C. Theo dõi
- C1. Hiển thị giá vàng thế giới (USD/oz) lấy từ server, ghi rõ nguồn và thời điểm. Khi nguồn lỗi, hiện thông báo rõ ràng và không làm trang hỏng.
- C2. Danh mục vàng nắm giữ (loại, số lượng, giá mua) tính lãi/lỗ theo giá hiện tại. Có quy đổi oz ↔ lượng ↔ chỉ.
- C3. Nhật ký giao dịch: thêm/sửa/xóa lệnh, thống kê tỷ lệ thắng, R trung bình, kỳ vọng (expectancy), drawdown lớn nhất.
- C4. Cảnh báo giá do người dùng đặt (trên/dưới mức), hiển thị khi giá chạm.

## D. Demo huấn luyện (giao dịch giấy)
- D1. Phát lại biểu đồ nến từng thanh (tới 1 nến, tự chạy, tạm dừng). Người học mua/bán với khối lượng, SL, TP. Tài khoản ảo tính số dư, equity, margin, lãi/lỗ theo đúng quy ước XAU/USD (1 lot = 100 oz).
- D2. Kết thúc phiên có bảng tổng kết: số lệnh, tỷ lệ thắng, lãi/lỗ, drawdown, lỗi kỷ luật (không đặt SL, rủi ro > 2%/lệnh).

## E. Phân tích như chuyên gia
- E1. Biểu đồ nến có thể bật/tắt MA, EMA, Bollinger, RSI, MACD, ATR, Fibonacci, pivot.
- E2. Báo cáo phân tích tự động bằng tiếng Việt gồm: xu hướng theo đa khung, động lượng, biến động, vùng hỗ trợ/kháng cự, kịch bản tăng và giảm có điểm vô hiệu hóa. Có checklist cơ bản (lãi suất thực, DXY, Fed, rủi ro địa chính trị) do người dùng chọn và được tính vào kết luận.
- E3. Mọi kết quả có ghi chú "mang tính giáo dục, không phải khuyến nghị đầu tư".

## F. Giả lập tình huống
- F1. Ít nhất 12 tình huống, chia 4 mức: Dễ, Trung bình, Khó, Siêu kỳ lạ. Mức Siêu kỳ lạ có ít nhất 4 tình huống (ví dụ: flash crash, gap cuối tuần, spread giãn cực lớn, trượt giá khi tin ra, giá đi ngang chết, biến động hai chiều điên loạn).
- F2. Mỗi tình huống có bối cảnh, dữ liệu giá sinh tất định theo seed (chạy lại ra cùng kết quả), cho phép giao dịch như Demo, và có phần rút kinh nghiệm sau khi kết thúc.

## G. Chất lượng chung
- G1. `python -m pytest -q academy/tests` qua; `python -m ruff check academy` sạch; mọi file JS qua `node --check`.
- G2. Hiển thị đúng ở chiều rộng 375px và 1440px: không tràn ngang, chữ đọc được, điều hướng dùng được.
- G3. Console trình duyệt không có lỗi khi đi qua mọi trang.
- G4. Không lộ key/mật khẩu trong mã hay trong phản hồi; đầu vào API được kiểm (tham số ngoài phạm vi trả 422); có giới hạn tốc độ cho API giá.
- G5. Dữ liệu mô phỏng luôn được ghi nhãn là mô phỏng; không có chỗ nào hứa hẹn lợi nhuận.
- G6. Server: trang mở được qua địa chỉ triển khai, `/health` trả `ok`.
