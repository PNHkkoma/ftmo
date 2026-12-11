# Luật làm việc của team

## 1. Vai trò
- **Opus (trưởng nhóm):** giữ thiết kế, giao việc cho GLM, quyết định cuối, bảo vệ dự án.
- **GLM (thợ, gồm cả việc khó):** code, test, sửa lỗi. Không tự đổi thiết kế.
- **Gemini (thanh tra):** kiểm tra và báo lỗi. Không sửa code.
- **Chủ dự án:** xử những việc hai bên không được tự quyết (mục 5).

## 2. Chốt "thế nào là xong" TRƯỚC khi code
Opus viết `TIEU-CHI.md`, Gemini góp ý một lượt, chủ dự án duyệt. Sau đó đóng băng.
Mỗi tiêu chí phải kiểm được bằng đạt / không đạt. Gợi ý cho web (sửa theo dự án):
- Các luồng chính chạy từ đầu đến cuối, có test.
- Hiển thị đúng ở màn hình 375px và 1440px.
- Form báo lỗi rõ khi nhập sai; có trạng thái đang tải và trống.
- Không lộ key hay mật khẩu; đầu vào được kiểm ở phía server; trang riêng tư cần đăng nhập.
- Lighthouse mobile: Performance >= 80, Accessibility >= 90.
- Console không có lỗi.

## 3. Mức độ lỗi
- **S1:** hỏng chức năng chính, lỗ hổng bảo mật, mất dữ liệu. Chặn phát hành.
- **S2:** không đạt một tiêu chí trong `TIEU-CHI.md`. Chặn phát hành.
- **S3:** góp ý, sở thích, "làm thế này đẹp hơn". KHÔNG chặn, ghi vào `DE-SAU.md`.

## 4. Mẫu báo lỗi (trong `REVIEW.md`)
    ID: L01
    Mức: S1 / S2 / S3
    Tiêu chí bị vi phạm:
    Cách tái hiện (từng bước):
    Bằng chứng (log, ảnh, kết quả test):
    Mong đợi / Thực tế:
Thiếu cách tái hiện hoặc bằng chứng thì lỗi không được tính.

Opus trả lời mỗi lỗi bằng đúng một trong ba: **NHẬN** (giao GLM sửa), **BÁC** (kèm bằng chứng), **HOÃN** (chỉ cho S3).

## 5. Khi bất đồng
Mục tiêu là sản phẩm đúng, không phải ai thắng. Không bên nào cần nhận lỗi.
1. Mỗi lỗi tối đa **2 lượt**: Opus bác kèm bằng chứng, Gemini đáp một lần. Mỗi lượt tối đa 150 từ.
2. Chưa thống nhất: **thử nghiệm thay vì cãi.** Hai bên nêu trước "kết quả nào chứng minh tôi sai", rồi GLM viết test hoặc chạy thử.
3. Không thử được:
   - Chuyện sở thích, kiến trúc: **Opus quyết**.
   - Liên quan bảo mật, dữ liệu, tiền, pháp lý: **hỏi chủ dự án**, Opus không được tự bác.
4. Ghi kết luận vào `QUYET-DINH.md`. Không mở lại nếu không có bằng chứng mới.

## 6. Giới hạn vòng lặp
- Tối đa **3 vòng thanh tra** cho một đợt.
  - Vòng 1: soi toàn bộ, báo hết một lần.
  - Vòng 2 và 3: chỉ kiểm lỗi đã sửa và phần bị ảnh hưởng. Lỗi mới chỉ được chặn nếu là S1, hoặc S2 do bản sửa gây ra.
- Một lỗi sửa hỏng 2 lần: Opus phân tích nguyên nhân và đổi cách làm. Hỏng lần 3: dừng, báo chủ dự án.
- Hết 3 vòng còn S1/S2: dừng, báo chủ dự án kèm: còn lỗi gì, vì sao, các lựa chọn.

## 7. Điều kiện chốt
Đủ cả bốn, không dựa vào cảm giác "ổn rồi":
- Mọi tiêu chí đạt và có bằng chứng.
- Không còn S1, S2 mở.
- Test và build chạy qua.
- Chủ dự án bấm thử và đồng ý.

## 8. Tiết kiệm hạn mức
- Opus chỉ đọc `REVIEW.md`, phần code thay đổi và kết quả test.
- Việc đọc nhiều, chạy test, tóm tắt log: giao GLM.
- Mỗi vòng mở phiên mới, đọc lại từ file thay vì giữ cuộc chat dài.

---

## Prompt dán vào từng bên

### Opus (Claude Code)
> Đọc LUAT-TEAM.md. Bạn là trưởng nhóm. Giao việc cho GLM bằng lệnh `claude --settings glm.json -p "<mô tả việc>" --permission-mode acceptEdits`, mỗi lần một việc nhỏ, nêu rõ file được sửa và tiêu chí xong. Tự kiểm bằng test trước khi nộp thanh tra. Với REVIEW.md, đừng đồng ý chỉ để cho xong, cũng đừng bảo vệ code khi bằng chứng cho thấy nó sai.

### Gemini (Antigravity)
> Đọc LUAT-TEAM.md và TIEU-CHI.md. Bạn là thanh tra, không sửa code. Tự chạy web và bấm thử, đừng tin báo cáo của người làm. Ghi lỗi vào REVIEW.md đúng mẫu. Không bịa lỗi cho đủ số: nếu đạt thì ghi ĐẠT.
