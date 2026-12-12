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

## V2 — dữ liệu thật và giải thích lệnh (12/12/2026)
- Bỏ hẳn bộ sinh giá mô phỏng. Chủ dự án yêu cầu 100% dữ liệu thực tế.
- Nến H1/H4 lúc 0h server giai đoạn 7/2012–1/2021 của FTMO là nến gộp cả ngày (2.193 nến H1). `ingest.py` loại bỏ; không vá bằng số tự nghĩ ra.
- Luyện tập lấy dữ liệu từ 2013 vì 2010–2012 giờ nến lệch với lịch kinh tế.
- Nguồn tin: lịch kinh tế MT5 (2010 tới nay), FRED, và kho sự kiện lớn tự biên soạn có liên kết nguồn, kiểm bằng `scripts/verify_sources.py`. GDELT không dùng được vì chặn truy cập.
- Không trích lời chuyên gia nếu trang được dẫn không chứa tên người đó.
- Chấm luyện tín hiệu tách hai phần: đọc đúng mẫu và kết quả thật, vì mẫu đúng vẫn có thể thua.

## Quy tắc thêm cho thợ (12/12/2026)
- Cấm tắt tiến trình theo tên hay theo bộ lọc rộng (`Get-Process python | Stop-Process`, `taskkill /IM`). Chỉ tắt đúng PID do chính mình vừa mở. Lý do: một thợ đã tắt mọi Python chạy ngầm trên máy chủ dự án khi dọn máy chủ thử.
## Trọng tài sau khi Gemini soát nội dung V2 (33 phát hiện)
- Nhận 31: N-01 tới N-14, N-17 tới N-33. Sửa bài học ch1, ch4; nguồn và nội dung events.json, legends.json; đổi tên, tóm tắt, mã của 15 tình huống để không lộ kết quả.
- Bác N-15, N-16: trang tính biến động từ giá đóng cửa TRƯỚC `from`, nên đã gồm gap cuối tuần (+2,25% và −2,78%). Kéo `from` về thứ sáu sẽ làm lộ tin trước khi nó xảy ra.
- Nghi ngờ về con số 837 nhịp hồi: công bố cách tính trong `scripts/lesson_stats.py`, chạy lại ra đúng số.
- Từ phát hiện này thêm hai trường `reveal` và `flash`: phiên phát lại chỉ thấy điều người ta biết lúc đó.
- Bỏ số "dự báo" của lịch MT5: đó là ước tính của MetaQuotes, không phải đồng thuận thị trường, và sai rất xa. Chỉ hiện số thực tế và kỳ trước.

## Tự kiểm độc lập trước khi đưa lên (12/12/2026)
Viết bộ tính riêng, không dùng chung mã với trang, so với API trên các lệnh ngẫu nhiên. Tìm và sửa:
- Phân tích ở quá khứ và yếu tố `counter_trend` dùng cả nến chưa đóng (nhìn trước tương lai). Nay chỉ dùng nến đã đóng ở mọi khung.
- SL đặt đúng 1 ATR bị gọi là quá chặt vì sai số làm tròn. Ngưỡng nay là 0,995 ATR.
- "Vào lệnh sát tin" áp cả cho lệnh giữ nhiều tuần. Nay chỉ khi tin ra trong 24 giờ.
- Bị quét ngay trong nến có tin mà tin ra giữa nến thì tin bị bỏ sót.
- Nến giật từ 3 lần trở lên trùng tin mức vừa (như biên bản họp Fed) bị gọi là nhịp bình thường.
Lượt cuối 700 lệnh: không còn lệch.