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

## H. Luyện tín hiệu thực chiến (bổ sung theo yêu cầu chủ dự án 12/12)
- H1. Trang "Luyện tín hiệu": mỗi bài là một biểu đồ cắt tại thời điểm có tín hiệu (ví dụ: phá vỡ và test lại, nến pin bar tại hỗ trợ, phân kỳ RSI, kéo về EMA trong xu hướng, giao cắt MACD, bóp Bollinger rồi bung, phá vỡ giả, tín hiệu xấu nên đứng ngoài). Có ít nhất 10 loại tín hiệu, mỗi loại sinh được vô hạn đề theo seed.
- H2. Người học chọn Mua / Bán / Đứng ngoài, đặt SL và TP (có gợi ý theo ATR), có đồng hồ đếm ngược tùy chọn. Sau khi chọn, biểu đồ phát nốt phần tương lai, hiện kết quả theo R, giải thích vì sao tín hiệu đúng/sai, chỉ ra trên biểu đồ vùng tín hiệu.
- H3. Có điểm, chuỗi đúng, độ chính xác theo từng loại tín hiệu (lưu trình duyệt), và chế độ "nhanh 10 đề" để luyện thực chiến trong vài phút.
- H4. Tín hiệu được sinh đúng định nghĩa (test tự động kiểm: phân kỳ RSI thật sự có đỉnh giá cao hơn và đỉnh RSI thấp hơn; phá vỡ thật sự đóng cửa vượt mức…). Kết quả không bị gian lận: tương lai sinh ngẫu nhiên có xác suất hợp lý, không phải tín hiệu nào cũng thắng.

## I. Độ chính xác kiến thức và trải nghiệm người mới
- I1. Mọi con số, công thức, định nghĩa trong bài học và giải thích đúng về mặt chuyên môn (ví dụ: 1 oz troy = 31,1035 g; 1 lượng = 37,5 g; XAU/USD 1 lot = 100 oz; cách tính margin, pip value, RSI 14, MACD 12/26/9, Bollinger 20/2, Fibonacci 38,2/50/61,8). Thanh tra kiểm từng chương; mỗi lỗi kiến thức là S2, lỗi gây hiểu sai nghiêm trọng về rủi ro là S1.
- I2. Người mới không cần biết trước: thuật ngữ lần đầu xuất hiện có giải thích ngắn; mỗi trang thực hành có hướng dẫn "bắt đầu thế nào" ngắn gọn.
- I3. Dễ nhìn, trực quan: biểu đồ rõ ràng, màu tăng/giảm nhất quán, cỡ chữ ≥ 14px nội dung chính trên mobile, các nút thao tác chính chạm được (≥ 40px) trên 375px, chuyển trang không giật, không có chữ tiếng Việt bị lỗi mã hóa.

## G. Chất lượng chung
- G1. `python -m pytest -q academy/tests` qua; `python -m ruff check academy` sạch; mọi file JS qua `node --check`.
- G2. Hiển thị đúng ở chiều rộng 375px và 1440px: không tràn ngang, chữ đọc được, điều hướng dùng được.
- G3. Console trình duyệt không có lỗi khi đi qua mọi trang.
- G4. Không lộ key/mật khẩu trong mã hay trong phản hồi; đầu vào API được kiểm (tham số ngoài phạm vi trả 422); có giới hạn tốc độ cho API giá.
- G5. Không còn giá mô phỏng ở bất kỳ đâu; không có chỗ nào hứa hẹn lợi nhuận. Thiếu dữ liệu thì báo lỗi rõ ràng.
- G6. Server: trang mở được qua địa chỉ triển khai, `/health` trả `ok`.

## J. Dữ liệu thật (V2)
- J1. Nến trong Demo, Luyện tín hiệu, Giả lập, Phân tích khớp từng giá trị với `data/market/*.csv`; mỗi biểu đồ ghi khoảng ngày thật.
- J2. Giờ tin khớp với giá: NFP, CPI của Mỹ nằm ở 8:30 sáng New York trong cả giờ mùa đông lẫn mùa hè.
- J3. Không nhìn trước tương lai: tin bất ngờ và số thực tế chỉ hiện khi nến chứa nó đã tới; đề luyện không lộ loại, ngày tháng hay đáp án trước khi chốt.
- J4. Thống kê của mẫu và phép thử huyền thoại tính lại được từ dữ liệu, kết luận đúng với con số kể cả khi bất lợi.

## K. Giải thích lệnh (V2)
- K1. Mỗi lệnh đóng trong Demo, Giả lập, Luyện tín hiệu có ô giải thích với kết luận, yếu tố, tin trong lúc giữ lệnh, bối cảnh.
- K2. Kết luận đúng theo THIET-KE-V2.md; số trong lời giải thích khớp với lệnh và nến thật.
- K3. Không khẳng định nhân quả. Không có tin thì nói là không có. Ý kiến chuyên gia có tên và liên kết tới trang đúng là có người đó.

## L. Kho kiến thức (V2)
- L1. Sự kiện, câu chuyện huyền thoại đúng sự thật, có nguồn. Không có danh ngôn hay con số không kiểm chứng được.
- L2. Bài học không mâu thuẫn với số liệu thật trên chính trang này.
