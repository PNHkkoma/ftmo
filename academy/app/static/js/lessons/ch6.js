// Chương 6 — Xây kế hoạch giao dịch
// Nội dung mang tính giáo dục, không phải khuyến nghị đầu tư.

export default {
  id: 'ch6',
  title: 'Xây kế hoạch giao dịch',
  summary: 'Chọn phong cách phù hợp (scalping, day trading, swing, đầu tư dài hạn tích sản), viết hệ thống có điều kiện vào/ra rõ ràng, kiểm chứng bằng backtest và forward test chống overfit, checklist trước lệnh, lộ trình từ demo lên tài khoản thật nhỏ, và kế hoạch tích lũy vàng vật chất dài hạn.',
  lessons: [
    {
      id: 'ch6-l1',
      title: 'Chọn phong cách giao dịch: thế mạnh của bạn nằm ở đâu?',
      minutes: 10,
      body: `
<p>Kế hoạch giao dịch bắt đầu từ một lựa chọn mà nhiều người bỏ qua: <strong>bạn thuộc kiểu nào trong bốn phong cách chính?</strong> Chọn sai phong cách là chọn chiến với chính thời gian, tính cách và túi tiền của mình.</p>

<h3>Bốn phong cách phổ biến</h3>
<table>
  <tr><th>Phong cách</th><th>Khung thời gian</th><th>Thời gian giữ lệnh</th><th>Tần suất lệnh</th></tr>
  <tr><td>Scalping</td><td>M1–M5</td><td>Vài phút</td><td>Hàng chục mỗi ngày</td></tr>
  <tr><td>Day trading</td><td>M15–H1</td><td>Vài giờ, đóng hết trong ngày</td><td>1–4 mỗi ngày</td></tr>
  <tr><td>Swing</td><td>H4–D1</td><td>Vài ngày đến vài tuần</td><td>Vài lệnh mỗi tuần</td></tr>
  <tr><td>Đầu tư dài hạn tích sản</td><td>Tuần–tháng</td><td>Nhiều năm</td><td>Mua dần theo kế hoạch</td></tr>
</table>

<h3>Chi phí và áp lực khác nhau ra sao?</h3>
<p>Trên XAU/USD, spread thực tế thường khoảng 0,2–0,5 USD mỗi oz. Một scalper đặt mục tiêu 1 USD mỗi lệnh sẽ bỏ ra 0,3 USD spread — gần một phần ba mục tiêu lợi nhuận — và làm điều đó hàng chục lần mỗi ngày. Cùng mức spread đó, một swing trader giữ lệnh vài ngày để nhắm biên độ 20–40 USD gần như không cảm nhận được. Ngược lại, swing phải trả <em>swap</em> qua đêm (có thể âm ở cả hai chiều) và chịu biến động tin ban đêm khi bạn đang ngủ — đúng những gì chương 2 đã nói về chi phí duy trì vị thế.</p>

<h3>Phong cách nào hợp với bạn?</h3>
<ul>
  <li>Đi làm cả ngày, ít thời gian theo dõi → swing hoặc đầu tư dài hạn.</li>
  <li>Có thể ngồi trước biểu đồ vài giờ cố định mỗi ngày → day trading.</li>
  <li>Phản xạ nhanh, kỷ luật tuyệt đối, chấp nhận "trả học phí" nhiều → scalping (khó nhất với người mới).</li>
  <li>Muốn tích lũy tài sản lâu dài, không soi biểu đồ hàng ngày → đầu tư tích sản (bài cuối chương).</li>
</ul>

<p><em>Cảnh báo:</em> người mới thường bị hút về scalping vì cảm giác "nhanh có kết quả", nhưng đây là phong cách khó thắng nhất: spread và sai lầm nhỏ nhân lên cực nhanh. Nếu mới bắt đầu, hãy nghiêng về swing hoặc day trading trên khung H1 trở lên — nơi mỗi quyết định có đủ thời gian để suy nghĩ, và một lệnh sai không sụp đổ cả ngày.</p>
      `,
      keyPoints: [
        'Bốn phong cách chính — scalping, day trading, swing, đầu tư dài hạn tích sản — khác nhau về khung thời gian, tần suất lệnh và loại áp lực.',
        'Spread XAU/USD (~0,2–0,5 USD) ăn mòn nghiêm trọng lệnh mục tiêu nhỏ: scalper trả spread hàng chục lần mỗi ngày, swing gần như không cảm thấy.',
        'Swing tránh được "cám dỗ nhanh" nhưng đổi lại chịu swap qua đêm và rủi ro tin ban đêm khi đang ngủ.',
        'Người mới nên bắt đầu với swing hoặc day trading trên khung H1 trở lên; scalping khó nhất, đừng chọn vì nó "vui".',
      ],
    },
    {
      id: 'ch6-l2',
      title: 'Viết hệ thống giao dịch: điều kiện vào lệnh và thoát lệnh rõ ràng',
      minutes: 12,
      body: `
<p>Hệ thống giao dịch là <strong>bộ quy tắc viết ra giấy</strong> trả lời bốn câu hỏi: vào lệnh khi nào, dừng lỗ/chốt lời ở đâu, khối lượng bao nhiêu, và khi nào thoát không qua SL/TP. Nếu một điều kiện không viết được thành câu "nếu… thì…", nó chưa phải hệ thống — đó chỉ là cảm tính.</p>

<h3>Cấu trúc một hệ thống mẫu (mua XAU/USD, khung H4)</h3>
<p>Đây là ví dụ minh họa cách viết, không phải khuyến nghị dùng ngay:</p>
<ul>
  <li><strong>Bối cảnh (D1):</strong> giá đóng cửa trên EMA50 ngày; xu hướng khung lớn không giảm.</li>
  <li><strong>Điều kiện vào (H4):</strong> giá điều chỉnh về vùng EMA20 H4, xuất hiện nến tín hiệu tăng (búa hoặc nhấn chìm) đóng cửa trên 2.400 USD, RSI &gt; 40 và đang quay lên.</li>
  <li><strong>Điểm vào:</strong> mua ở giá đóng cửa nến tín hiệu, ví dụ 2.412 USD.</li>
  <li><strong>Stop loss:</strong> dưới đáy nến tín hiệu trừ thêm 1×ATR H4. Nếu bóng đáy thấp hơn giá vào 3 USD và ATR = 8 USD → SL ≈ 2.401 USD, rủi ro 11 USD/oz.</li>
  <li><strong>Take profit:</strong> đỉnh kháng cự gần nhất, tối thiểu R:R 1:2 → TP ≈ 2.434 USD; biến thể: thoát một nửa khi đạt 1R, phần còn lại kéo SL về hòa vốn.</li>
  <li><strong>Khối lượng:</strong> từ rủi ro tối đa 1% tài khoản. Tài khoản 2.000 USD → rủi ro 1% tối đa 20 USD → với 11 USD/oz (20 ÷ 1.100 ≈ 0,018 lot), làm tròn xuống vào tối đa 0,01 lot (rủi ro 11 USD = 0,55%).</li>
  <li><strong>Vô hiệu hóa:</strong> H4 đóng cửa dưới 2.395 → hủy thiết lập dù chưa chạm SL.</li>
</ul>

<h3>Vì sao "viết ra" quan trọng?</h3>
<p>Trong lúc giá chạy, não người tự động "sửa quy tắc": SL rộng thêm chút, vào sớm chút, "lần này đặc biệt". Hệ thống viết ra giấy là hợp đồng với chính mình: sai quy tắc là lỗi, kể cả khi lệnh vẫn thắng; làm đúng quy tắc mà thua là chi phí kinh doanh bình thường.</p>

<h3>Một hệ thống tốt trông như thế nào?</h3>
<ul>
  <li>Chỉ dùng công cụ bạn thực sự hiểu (chương 3), không nhồi 10 chỉ báo chồng chéo.</li>
  <li>Có điều kiện <em>không vào lệnh</em> rõ ràng: có NFP/CPI/FOMC trong vòng 1 giờ, spread giãn bất thường, hoặc đã thua 2–3 lệnh liên tiếp trong ngày → dừng.</li>
  <li>Có thể kiểm chứng bằng dữ liệu quá khứ (bài sau) — nếu không chạy backtest được thì quy tắc quá mơ hồ.</li>
</ul>

<p><em>Cảnh báo:</em> hệ thống hay không bảo đảm lãi. Nó bảo đảm bạn giao dịch <strong>nhất quán</strong> — điều kiện tiên quyết để biết mình đang thua vì hệ thống hay vì kỷ luật, và để cải thiện có căn cứ thay vì đổi chiến lược mỗi tuần.</p>
      `,
      keyPoints: [
        'Hệ thống = quy tắc viết ra giấy: điều kiện vào, SL/TP, khối lượng, điều kiện thoát sớm và vô hiệu hóa.',
        'Điều kiện không viết được dạng "nếu… thì…" là cảm tính, chưa đủ để giao dịch và chưa đủ để kiểm chứng.',
        'Ví dụ khối lượng: Tài khoản 2.000 USD → rủi ro 1% tối đa 20 USD → với 11 USD/oz (20 ÷ 1.100 ≈ 0,018 lot), làm tròn xuống vào tối đa 0,01 lot (rủi ro 11 USD = 0,55%).',
        'Hệ thống tốt luôn có điều kiện "không giao dịch": quanh tin lớn, spread giãn, đang thua chuỗi trong ngày.',
      ],
    },
    {
      id: 'ch6-l3',
      title: 'Backtest, forward test và cách tránh overfit',
      minutes: 12,
      body: `
<p>Trước khi mạo hiểm tiền thật, hệ thống phải được kiểm chứng theo ba bước: <strong>backtest</strong> (chạy lại quá khứ), <strong>forward test trên demo</strong> (giao dịch giấy thời gian thực), rồi mới tài khoản thật nhỏ. Bỏ bước nào là tự đặt mìn dưới tài khoản.</p>

<h3>Backtest: đếm số, không nhớ số</h3>
<p>Backtest là áp quy tắc vào dữ liệu quá khứ và <em>ghi chép</em> kết quả từng tín hiệu. Với XAU/USD khung H4, lấy dữ liệu vài năm và trả lời: ra bao nhiêu tín hiệu? Bao nhiêu thắng? Thua/lãi trung bình bao nhiêu R? Ba con số cần nhất:</p>
<ul>
  <li><strong>Kỳ vọng mỗi lệnh (expectancy):</strong> <code>E = W × R_TB − (1 − W)</code> (đơn vị R). Thắng 40% với R:R trung bình 2:1 → 0,4×2 − 0,6 = <strong>+0,2R mỗi lệnh</strong>. Âm nghĩa là hệ thống thua dài hạn dù cảm giác có thể "vẫn ổn".</li>
  <li><strong>Số mẫu:</strong> tối thiểu 50–100 lệnh. Thắng 6/8 lệnh không nói lên điều gì ngoài may mắn.</li>
  <li><strong>Drawdown lớn nhất:</strong> chuỗi thua dài nhất kéo tài khoản xuống bao nhiêu phần trăm? Với hệ thống thắng 40%, chuỗi 8 lệnh thua liên tiếp là chuyện hoàn toàn bình thường về xác suất — bạn có chịu nổi nó trên quy mô thật không?</li>
</ul>

<h3>Overfit: kẻ thù số một của người backtest</h3>
<p>Overfit là khi bạn "tinh chỉnh" quy tắc đến mức khớp tuyệt đối với quá khứ nhưng vô dụng với tương lai. Dấu hiệu điển hình: hệ thống chỉ chạy tốt khi dùng đúng EMA34 trên H4, đúng 3 nến xác nhận, đúng khung giờ London — đổi lệch một chút là sập. Cách chống:</p>
<ul>
  <li>Ít tham số càng tốt; mỗi tham số thêm vào phải chứng minh được là cần thiết.</li>
  <li>Chia dữ liệu: tinh chỉnh trên nửa đầu, kiểm tra trên nửa sau mà chưa từng nhìn (kiểm tra out-of-sample).</li>
  <li>Nghi ngờ kết quả "đẹp quá": thắng 90%, drawdown 2% — gần như chắc chắn lỗi dữ liệu hoặc overfit, đừng mừng vội.</li>
</ul>

<h3>Forward test trên demo</h3>
<p>Backtest xong chưa xong: chạy demo 1–3 tháng theo đúng quy tắc, không sửa giữa chừng. Demo bắt được những gì quá khứ không có: spread giãn lúc tin ra, trượt giá (như chương 2), và quan trọng nhất — phản ứng của chính bạn khi lệnh đang chìm 1,5R. Lưu ý với website này: dữ liệu mô phỏng chỉ để luyện kỹ năng, không thay thế backtest trên dữ liệu thật.</p>

<p><em>Cảnh báo:</em> backtest tốt không hứa hẹn tương lai. Thị trường đổi chế độ (xu hướng ↔ đi ngang) và hệ thống hợp lệ vẫn có giai đoạn thua kéo dài. Mục tiêu của kiểm chứng là quản trị rủi ro đủ tốt để sống sót qua giai đoạn đó — không phải tìm hệ thống "không bao giờ thua".</p>
      `,
      keyPoints: [
        'Ba bước kiểm chứng: backtest trên dữ liệu quá khứ → forward test demo 1–3 tháng → tài khoản thật nhỏ.',
        'Kỳ vọng mỗi lệnh = W × R:R trung bình − (1 − W); ví dụ thắng 40%, R:R 2:1 → +0,2R; cần tối thiểu 50–100 mẫu.',
        'Tính drawdown lớn nhất và tự hỏi chịu nổi chuỗi 8 thua liên tiếp không — với hệ thống thắng 40%, đó là chuyện bình thường.',
        'Chống overfit: ít tham số, kiểm tra out-of-sample, nghi ngờ kết quả đẹp quá; backtest tốt không bảo đảm tương lai.',
      ],
    },
    {
      id: 'ch6-l4',
      title: 'Checklist trước lệnh: vài giây cứu cả tài khoản',
      minutes: 10,
      body: `
<p>Khi nến tín hiệu xuất hiện, bạn chỉ có vài giây để quyết định, và não sẽ đề nghị "vào nhanh kẻo lỡ". Công cụ chống lại nó không phải ý chí — mà là một <strong>checklist giấy</strong> bắt buộc trả lời hết trước khi bấm nút.</p>

<h3>Checklist mẫu 10 mục</h3>
<ul>
  <li>1. Lệnh này có nằm trong hệ thống đã viết không? (không → dừng)</li>
  <li>2. Xu hướng khung lớn (D1/H4) có hỗ trợ hướng lệnh không?</li>
  <li>3. Có tin lớn sắp ra trong 60 phút (NFP, CPI, FOMC) không?</li>
  <li>4. Spread có bình thường không? (XAU/USD trên ~1 USD là bất thường)</li>
  <li>5. SL dựa trên cấu trúc giá/ATR, không phải con số "cảm thấy an toàn"?</li>
  <li>6. Rủi ro lệnh ≤ 1% tài khoản? Đã tính ra lot chính xác chưa?</li>
  <li>7. R:R tối thiểu 1:2 tính từ điểm vào đến TP?</li>
  <li>8. Hôm nay đã thua mấy lệnh? Đủ 2–3 thua là dừng trong ngày chưa?</li>
  <li>9. Có đang muốn "gỡ gạc" (revenge trading) không?</li>
  <li>10. Nếu lệnh này thua, mình có chấp nhận hoàn toàn, không ném thêm tiền bù?</li>
</ul>
<p>Một mục trả lời "không" là không vào lệnh. Không có ngoại lệ "lần này đặc biệt".</p>

<h3>Áp dụng bằng ví dụ số</h3>
<p>Tài khoản 1.500 USD. Tín hiệu mua XAU/USD tại 2.415, SL 2.403 → rủi ro 12 USD/oz. Rủi ro 1% = 15 USD → khối lượng tối đa: 15 ÷ 12 = 1,25 oz = 0,0125 lot → làm tròn xuống <strong>0,01 lot</strong> (1 lot = 100 oz). Checklist mục 6 ép bạn tính ra con số này thay vì vào 0,05 lot "cho mau hồi vốn" — đúng tình huống mà chương 5 đã cảnh báo về đánh bạc bù lỗ.</p>

<h3>Nhật ký là một nửa của checklist</h3>
<p>Sau mỗi lệnh, ghi lại: ảnh biểu đồ, lý do vào, cảm xúc lúc vào, kết quả. Nhật ký (trang Theo dõi của website này) trả lời câu hỏi quan trọng nhất: bạn thua vì <em>hệ thống</em> hay vì <em>phá hệ thống</em>? Thực tế với đa số người mới, phần lớn mất mát đến từ lỗi kỷ luật — vào lệnh không có trong kế hoạch, không đặt SL, nhồi lệnh — chứ không phải từ hệ thống tệ.</p>

<p><em>Cảnh báo:</em> checklist không làm lệnh thắng nhiều hơn. Nó làm bạn <strong>không vào những lệnh không nên vào</strong> — và về lâu dài, đó mới là thứ giữ tài khoản sống sót để học tiếp.</p>
      `,
      keyPoints: [
        'Checklist 10 mục bắt buộc trả lời hết trước mỗi lệnh; một mục "không" là không vào lệnh, không có ngoại lệ.',
        'Tính khối lượng từ rủi ro: 1.500 USD × 1% = 15 USD; SL cách 12 USD/oz → 1,25 oz → làm tròn xuống 0,01 lot.',
        'Luôn kiểm tra lịch tin và spread trước khi vào; spread XAU/USD trên ~1 USD là dấu hiệu bất thường.',
        'Ghi nhật ký mỗi lệnh để phân biệt thua vì hệ thống và thua vì phá kỷ luật — đa số người mới thua vì kỷ luật.',
      ],
    },
    {
      id: 'ch6-l5',
      title: 'Lộ trình từ demo lên tài khoản thật nhỏ',
      minutes: 10,
      body: `
<p>Đi từ demo lên tiền thật không phải một bước nhảy mà là một <strong>cầu thang có điều kiện thăng cấp</strong>. Nhảy quá sớm — hoặc nhảy quá cao — là cách phổ biến nhất để mất tiền trong vài tuần.</p>

<h3>Bốn nấc thang</h3>
<ul>
  <li><strong>Nấc 1 — Demo (1–3 tháng):</strong> giao dịch đúng hệ thống, tối thiểu 30–50 lệnh. Tiêu chí lên nấc: làm đúng quy trình ở khoảng 90% lệnh, không yêu cầu phải lãi.</li>
  <li><strong>Nấc 2 — Tài khoản thật rất nhỏ (ví dụ 100–300 USD):</strong> mục tiêu không phải kiếm tiền mà là <em>cảm nhận tiền thật</em>: tim đập khi lệnh chìm 1R, bàn tay muốn dời SL, muốn nhồi lệnh. Giữ khối lượng và quy trình y như lúc demo.</li>
  <li><strong>Nấc 3 — Tăng vốn dần:</strong> chỉ thêm khi qua 2 tháng liên tiếp với kỷ luật tốt, drawdown trong giới hạn, kỳ vọng không âm. Thêm theo từng mốc nhỏ, không gấp.</li>
  <li><strong>Nấc 4 — Ổn định:</strong> quy mô đầy đủ, vẫn rủi ro ≤ 1%/lệnh, rút một phần lợi nhuận định kỳ thay vì tái đầu tư vô hạn.</li>
</ul>

<h3>Chuyện gì thay đổi khi tiền là thật?</h3>
<p>Trên demo, thua 20 USD trong 10.000 USD ảo là một con số. Trên tài khoản thật 200 USD, thua 20 USD là 10% — cảm giác hoàn toàn khác, vì não xử lý lỗ thật khác lỗ ảo. Đó là lý do phải <em>luyện trên thật nhỏ</em> trước khi tăng quy mô, chứ không phải nhảy thẳng từ demo 10.000 USD lên thật 2.000 USD. Bạn có thể dùng Demo và Giả lập của website này cho nấc 1, nhưng không có gì thay thế được nấc 2.</p>

<h3>Quy tắc cắt chuyển cấp</h3>
<ul>
  <li>Phá kỷ luật 3 lần trong tuần → quay lại nấc dưới.</li>
  <li>Drawdown vượt 10–15% tài khoản → dừng, xem lại nhật ký, về demo nếu cần.</li>
  <li>Chỉ dùng tiền nhàn rỗi — tiền chấp nhận mất hoàn toàn. Không vay, không dùng tiền sinh hoạt, không "góp vốn" để đánh bốc.</li>
</ul>

<h3>Bẫy đòn bẩy ở nấc 2</h3>
<p>Với XAU/USD và đòn bẩy 1:100, tài khoản 200 USD vẫn có thể mất sạch trong vài lệnh 0,05 lot nếu biến động 15–20 USD/oz. Đòn bẩy cho phép mở lệnh lớn <em>không có nghĩa là nên</em>. Kích thước lệnh — không phải số dư — quyết định bạn sống được bao lâu và học được bao nhiêu.</p>

<p><em>Cảnh báo:</em> đừng biến nấc 2 thành sòng bạc bằng cách nạp thêm mỗi khi cạn. Số dư cạn nhanh là dữ liệu quý: nó nói rằng hệ thống hoặc kỷ luật chưa đạt — quay lại nấc 1, đừng nạp tiền để "chứng minh".</p>
      `,
      keyPoints: [
        'Cầu thang 4 nấc: demo (30–50 lệnh đúng quy trình) → thật rất nhỏ 100–300 USD → tăng vốn theo mốc → quy mô ổn định kèm rút lợi nhuận định kỳ.',
        'Nấc "thật nhỏ" tồn tại để luyện cảm giác tiền thật; tiêu chí là kỷ luật, không phải lãi.',
        'Quy tắc cắt: phá kỷ luật 3 lần/tuần hoặc drawdown vượt 10–15% → quay lại nấc dưới, không nạp thêm để gỡ.',
        'Chỉ dùng tiền nhàn rỗi; đòn bẩy cho phép ≠ nên; kích thước lệnh quyết định sự sống còn.',
      ],
    },
    {
      id: 'ch6-l6',
      title: 'Kế hoạch tích lũy vàng vật chất dài hạn',
      minutes: 12,
      body: `
<p>Khác với giao dịch XAU/USD (đặt cược ngắn hạn vào giá), <strong>tích lũy vàng vật chất</strong> là chiến lược nhiều năm: mua dần đều, giữ, và để vàng làm đúng nhiệm vụ của nó — bảo toàn sức mua và đa dạng hóa tài sản. Đây là phong cách phù hợp với đa số người đi làm, không cần ngồi trước biểu đồ.</p>

<h3>Trung bình hóa giá (DCA): mua đều, đừng đoán đáy</h3>
<p>Thay cố đoán điểm đáy, mua một lượng cố định theo chu kỳ cố định. Ví dụ: mỗi tháng dành 3 triệu đồng mua vàng. Tháng giá cao mua ít gram hơn, tháng giá thấp mua nhiều hơn — trung bình dài hạn, giá vốn của bạn nằm giữa vùng dao động. Nhìn lại gần đây: vàng rớt về vùng 1.615 USD/oz năm 2022, lên gần 5.600 USD/oz tháng 1/2026, rồi mất gần 39% chỉ trong mười tháng. Người mua đều hàng tháng suốt giai đoạn đó đã mua được cả vùng đỉnh lẫn vùng đáy, và giá vốn trung bình thấp hơn rõ rệt so với mua một lần ở đỉnh.</p>

<h3>Phân bổ hợp lý</h3>
<ul>
  <li>Vàng là <strong>phần bảo hiểm</strong> của danh mục, không phải toàn bộ. Thông lệ phổ biến: 5–15% tài sản (mỗi người tự cân theo hoàn cảnh).</li>
  <li>Quỹ dự phòng khẩn cấp (3–6 tháng chi phí sống) để bằng tiền mặt/gửi tiết kiệm, không tính vào khoản vàng này.</li>
  <li>Mua dần đến tỷ lệ mục tiêu, sau đó <strong>tái cân bằng</strong>: vàng tăng mạnh vượt tỷ lệ → bán bớt đưa về mục tiêu; giảm sâu → mua thêm. Tái cân bằng buộc bạn bán lúc giá cao và mua lúc giá thấp — tự động hóa kỷ luật.</li>
</ul>

<h3>Chọn kênh mua tại Việt Nam</h3>
<p>Nhớ bài chênh lệch giá SJC – thế giới ở chương 1: vàng miếng SJC thường đắt hơn giá thế giới quy đổi hàng triệu đồng mỗi lượng, còn <strong>nhẫn trơn 24K</strong> cũng có thể chênh cao tương tự. Vì vậy, trước khi mua, hãy so <strong>giá bán, giá mua lại và mức chênh so với thế giới</strong> của từng nơi — mỗi ngân hàng, doanh nghiệp vàng một mức. Cần cân nhắc: mục đích (tích sản thanh khoản → nhẫn trơn; của để dành truyền thống → SJC nhưng chấp nhận chênh lệch), nơi mua uy tín (ngân hàng, doanh nghiệp vàng lớn), giữ hóa đơn chứng từ, và bảo quản (hộp mật ngân hàng hoặc két riêng — đừng giấu lỏng đến mức quên vị trí).</p>

<p><em>Cảnh báo:</em> vàng vật chất không sinh lãi, có chênh lệch mua–bán, và giá có thể giảm nhiều năm liền. Tích lũy vàng là bảo toàn, không phải làm giàu nhanh. Đừng vay mua vàng, đừng cầm cố vàng để vay nóng mua thêm vàng — đó là đòn bẩy ẩn nguy hiểm nhất với người thường, và đây không phải khuyến nghị mua bán.</p>
      `,
      keyPoints: [
        'Tích lũy vàng = mua đều theo chu kỳ (DCA) và giữ dài hạn; không cố đoán đáy.',
        'Gần đây: vàng rớt về vùng 1.615 năm 2022, lên gần 5.600 tháng 1/2026, rồi mất gần 39% chỉ trong mười tháng; mua đều giúp giá vốn nằm giữa vùng dao động.',
        'Tỷ lệ tham khảo 5–15% tài sản; dự phòng khẩn cấp để riêng bằng tiền mặt; tái cân bằng khi lệch mục tiêu.',
        'Ở Việt Nam: so giá bán, giá mua lại và mức chênh so với thế giới của từng nơi trước khi mua; mua nơi uy tín, giữ hóa đơn, bảo quản an toàn; không vay tiền mua vàng.',
      ],
    },
  ],
  quiz: [
    {
      q: 'Một người mới học xong phân tích cơ bản, đi làm cả ngày, chỉ có buổi tối xem biểu đồ 30 phút. Phong cách nên bắt đầu là gì?',
      options: [
        'Scalping trên M1 để tận dụng mọi tín hiệu',
        'Day trading trên M5 với 20 lệnh mỗi ngày',
        'Swing trên H4/D1 hoặc đầu tư tích sản — hợp thời gian có sẵn, quyết định có thời gian suy nghĩ',
        'Không quan trọng phong cách, cứ theo tín hiệu của ai đó là được',
      ],
      answer: 2,
      explain:
        'Phong cách phải khớp thời gian và tính cách. Người ít thời gian mà scalping trên M1 sẽ bị spread, trượt giá và áp lực nhân lên; swing H4/D1 cho phép phân tích buổi tối và đặt lệnh có suy nghĩ. Theo tín hiệu người khác là giao mù, không phải kế hoạch.',
    },
    {
      q: 'Câu nào mô tả đúng một hệ thống giao dịch hợp lệ?',
      options: [
        'Bộ gồm nhiều chỉ báo chồng lên nhau càng nhiều càng chắc chắn',
        'Quy tắc viết ra giấy theo dạng "nếu… thì…", gồm điều kiện vào, SL/TP, khối lượng và điều kiện vô hiệu hóa',
        'Phương pháp dựa vào cảm nhận giá, linh hoạt đổi theo tâm trạng mỗi phiên',
        'Cách vào lệnh mà theo lời quảng cáo "thắng 95%, không bao giờ thua"',
      ],
      answer: 1,
      explain:
        'Hệ thống hợp lệ là quy tắc viết ra được, kiểm chứng được, trong đó có cả điều kiện KHÔNG vào lệnh. Nhồi chỉ báo không thêm độ chính xác; cảm tính không đo được; quảng cáo hứa hẹn lợi nhuận là dấu hiệu lừa đảo.',
    },
    {
      q: 'Sau backtest 100 lệnh, hệ thống thắng 40% với R:R trung bình 2:1. Kỳ vọng mỗi lệnh (expectancy) là bao nhiêu?',
      options: ['−0,2R — hệ thống thua dài hạn', '0R — hòa', '+0,2R — dương nhưng khiêm tốn', '+0,8R — rất lớn'],
      answer: 2,
      explain:
        'E = W × R_TB − (1 − W) = 0,4×2 − 0,6 = +0,2R mỗi lệnh. Dương là tốt, nhưng đừng quên: với tỷ lệ thắng 40%, chuỗi 8 lệnh thua liên tiếp vẫn hoàn toàn bình thường — phải có kiểm soát rủi ro để sống qua chuỗi đó.',
    },
    {
      q: 'Dấu hiệu nào dưới đây báo hiệu backtest của bạn đã bị overfit?',
      options: [
        'Kết quả tốt cả trên nửa dữ liệu tinh chỉnh lẫn nửa out-of-sample',
        'Hệ thống chỉ có vài tham số và logic rõ ràng',
        'Hệ thống chỉ chạy tốt với đúng EMA34 trên H4, đúng 3 nến xác nhận; đổi lệch chút là kết quả sụp',
        'Drawdown lớn nhất được ghi lại rõ trong nhật ký backtest',
      ],
      answer: 2,
      explain:
        'Nhạy cảm cực độ với từng tham số là dấu hiệu kinh điển của overfit: quy tắc đã "học thuộc" quá khứ thay vì mô tả hành vi thị trường. Ba lựa chọn còn lại đều là dấu hiệu tốt của quy trình kiểm chứng nghiêm túc.',
    },
    {
      q: 'Bạn đang ở nấc "tài khoản thật nhỏ" (300 USD), rủi ro tối đa 1%/lệnh (3 USD). Có tín hiệu mua XAU/USD với SL cách 10 USD/oz. Lot nhỏ nhất 0,01 (1 oz) cho rủi ro 10 USD ≈ 3,3%. Nên làm gì?',
      options: [
        'Vào 0,01 lot vì đó là lot nhỏ nhất có thể',
        'Vào 0,03 lot để chia nhỏ rủi ro',
        'Vào 0,1 lot rồi dời SL sát hơn cho khớp 3 USD',
        'Không vào lệnh này — thiết lập vượt giới hạn rủi ro; tài khoản quá nhỏ so với SL 10 USD/oz, quay lại demo hoặc chờ thiết lập SL sát hơn',
      ],
      answer: 3,
      explain:
        'Khi cả lot nhỏ nhất cũng vượt giới hạn 1%, quy tắc rủi ro thắng và lệnh bị bỏ qua. Dời SL sát hơn chỉ vì lot là phá cấu trúc lệnh; nạp tiền hay "coi như 3,3% một lần" là mở cửa cho thói quen phá kỷ luật.',
    },
    {
      q: 'Kế hoạch tích lũy vàng vật chất dài hạn đúng nguyên tắc là gì?',
      options: [
        'Vay ngân hàng mua vàng hết khả năng khi giá đang tăng mạnh',
        'Cố đoán đáy rồi mua tất tay một lần cho rẻ',
        'Mua đều theo chu kỳ (DCA) với tỷ lệ hợp lý khoảng 5–15% tài sản, tái cân bằng định kỳ, mua kênh uy tín, không dùng tiền vay',
        'Cầm vàng đi vay nóng để mua thêm vàng khi giá giảm sâu',
      ],
      answer: 2,
      explain:
        'DCA loại bỏ áp lực đoán đáy; tỷ lệ 5–15% giữ vai trò bảo hiểm của vàng; tái cân bằng tự động mua thấp bán cao; mua kênh uy tín (ở Việt Nam, hãy so giá bán, giá mua lại và mức chênh so với thế giới của từng nơi trước khi chọn). Ba lựa chọn còn lại đều là đòn bẩy ẩn hoặc đánh bạc tất tay.',
    },
  ],
};
