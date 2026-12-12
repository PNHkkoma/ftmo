// Chương 2 — Cơ chế thị trường (XAU/USD). Nội dung giáo dục, không phải khuyến nghị đầu tư.
export default {
  id: 'ch2',
  title: 'Cơ chế thị trường',
  summary: 'Bid/Ask và spread, point và giá trị theo lot, đòn bẩy - margin - stop out, swap qua đêm, các loại lệnh, phiên giao dịch theo giờ Việt Nam, trượt giá và gap. Hiểu cơ chế để biết mỗi lệnh tốn gì và rủi ro nằm ở đâu.',
  lessons: [
    {
      id: 'ch2-l1',
      title: 'Bid, Ask và Spread — hai giá trong một bảng giá',
      minutes: 5,
      body: `
        <p>Mở bảng giá XAU/USD, bạn không thấy một giá mà thấy hai giá đứng cạnh nhau, ví dụ <code>2.650,10 / 2.650,30</code>. Đó là Bid và Ask — gần như mọi chi phí, lãi và lỗ của bạn đều bắt đầu từ cặp số này.</p>
        <h3>Bid và Ask là gì</h3>
        <ul>
          <li><strong>Bid</strong> là giá sàn sẵn sàng <em>mua lại</em> vàng từ bạn. Lệnh <strong>sell</strong> khớp ở Bid, và lệnh <strong>buy</strong> của bạn sẽ được đóng ở Bid.</li>
          <li><strong>Ask</strong> là giá sàn bán cho bạn. Lệnh <strong>buy</strong> khớp ở Ask, và lệnh <strong>sell</strong> sẽ được đóng ở Ask.</li>
          <li>Ask luôn cao hơn Bid một khoảng nhỏ. Chênh lệch <code>Ask − Bid</code> gọi là <strong>spread</strong>.</li>
        </ul>
        <h3>Spread — chi phí đầu tiên của mỗi lệnh</h3>
        <p>Với bảng giá <code>2.650,10 / 2.650,30</code>, spread là 0,20 USD. Với <code>1 lot = 100 oz</code>, nếu bạn mua rồi đóng ngay lập tức, bạn đi từ Ask (2.650,30) về Bid (2.650,10) và mất <code>0,20 × 100 = 20 USD</code>. Spread giống tiền lên xe: lệnh chưa đi đến đâu, chi phí đã có sẵn.</p>
        <h3>Khi nào spread giãn ra</h3>
        <ul>
          <li><strong>Trước và sau tin mạnh</strong> (NFP, CPI, FOMC — các tin việc làm, lạm phát và lãi suất lớn của Mỹ, học kỹ ở chương 4): spread có thể giãn gấp nhiều lần trong vài phút.</li>
          <li><strong>Giờ vắng khách</strong>: cuối phiên Á hoặc sát giờ nghỉ hằng ngày, thanh khoản mỏng.</li>
          <li><strong>Biến động mạnh</strong>: khi giá chạy nhanh, người tạo giá nới spread để tự bảo vệ.</li>
          <li>Mỗi sàn một mức spread; cùng một sàn, spread cũng không cố định theo thời gian.</li>
        </ul>
        <p><strong>Cảnh báo:</strong> con số trên bảng chỉ là lời mời, không phải cam kết khớp lệnh. Kế hoạch giao dịch cần tính spread vào chi phí, và người mới nên tránh đặt lệnh trong vài phút quanh tin lớn — lúc đó spread giãn và trượt giá là chuyện bình thường, không phải sự cố hiếm gặp.</p>
      `,
      keyPoints: [
        'Lệnh buy khớp ở Ask, lệnh sell khớp ở Bid; Ask luôn cao hơn Bid.',
        'Spread = Ask − Bid là chi phí vào lệnh: spread 0,20 USD tốn 20 USD cho 1 lot XAU/USD.',
        'Spread giãn khi có tin mạnh, vào giờ vắng khách và khi biến động lớn.',
      ],
    },
    {
      id: 'ch2-l2',
      title: 'Point, giá trị theo lot và cỡ lệnh chuẩn / mini / micro',
      minutes: 6,
      body: `
        <p>XAU/USD được báo giá với hai chữ số thập phân. Bước giá nhỏ nhất thường gọi là <strong>1 point = 0,01 USD</strong>. Lưu ý cách gọi tên khác nhau giữa các sàn: có nơi gọi 1 pip = 0,01 USD, có nơi gọi 1 pip = 0,10 USD (= 10 points). Đừng cãi nhau về tên gọi — hãy tự tính giá trị bằng lot, vì số tiền thật phụ thuộc vào cỡ lệnh của bạn.</p>
        <h3>Quy tắc nền tảng: 1 lot = 100 ounce vàng</h3>
        <p>Với XAU/USD, <code>1 lot = 100 oz</code> (khoảng 3,1 kg). Hệ quả rất gọn: <strong>giá đi 1 USD thì lãi/lỗ thay đổi 100 USD cho mỗi lot</strong>. Từ đó suy ra toàn bộ bảng quy đổi:</p>
        <table>
          <tr><td><strong>Cỡ lệnh</strong></td><td><strong>Lot</strong></td><td><strong>Số ounce</strong></td><td><strong>Giá đi 1 USD</strong></td><td><strong>Giá đi 0,01 USD</strong></td></tr>
          <tr><td>Chuẩn</td><td>1,00</td><td>100 oz</td><td>100 USD</td><td>1 USD</td></tr>
          <tr><td>Mini</td><td>0,10</td><td>10 oz</td><td>10 USD</td><td>0,10 USD</td></tr>
          <tr><td>Micro</td><td>0,01</td><td>1 oz</td><td>1 USD</td><td>0,01 USD</td></tr>
        </table>
        <h3>Ví dụ số</h3>
        <p>Bạn mua <strong>1 lot</strong> ở 2.650,00 và đóng ở 2.652,50: lãi thô = <code>(2.652,50 − 2.650,00) × 100 × 1 = 250 USD</code> (chưa trừ spread, hoa hồng, swap). Nếu chỉ vào <strong>0,2 lot</strong>, cùng nhịp giá đó lãi 50 USD. Nếu vào <strong>0,01 lot</strong>, lãi 2,5 USD.</p>
        <p><strong>Hoa hồng (commission)</strong> là phí sàn thu thêm cho mỗi lệnh trên tài khoản spread thấp — thường gọi là tài khoản ECN/Raw: spread rất hẹp nhưng mỗi lệnh bị trừ thêm một khoản cố định theo lot, tính cả lúc vào lệnh và lúc đóng lệnh (thường tổng cộng vài USD mỗi lot). Tài khoản "spread thường" thường không lấy hoa hồng — chi phí đã nằm gọn trong spread. So sánh tài khoản, hãy so tổng chi phí trọn vòng đời lệnh (spread + hoa hồng + swap), đừng chỉ nhìn một mục.</p>
        <h3>Giá trị hợp đồng — con số cần nhìn thấy trước khi bấm lệnh</h3>
        <p>Tại giá 2.650, một lot XAU/USD điều khiển <code>2.650 × 100 = 265.000 USD</code> vàng. Một nhịp 10 USD — rất bình thường trong ngày — tương đương <strong>1.000 USD mỗi lot</strong>. Với tài khoản 2.000 USD, chỉ một nhịp như vậy là 50% tài khoản. Đây là lý do cỡ lệnh phải được tính trước, không phải bấm theo cảm xúc.</p>
        <p><strong>Cảnh báo:</strong> người mới nên bắt đầu bằng micro lot (0,01) để mỗi điểm số trên biểu đồ chỉ tương đương vài nghìn đồng, đủ để học mà không đau. Thị trường không hứa hẹn lợi nhuận; nó chỉ đòi bạn sống sót đủ lâu để học.</p>
      `,
      keyPoints: [
        '1 lot XAU/USD = 100 oz: giá đi 1 USD = 100 USD/lot; đi 0,01 USD = 1 USD/lot.',
        'Mini 0,10 lot = 10 oz, micro 0,01 lot = 1 oz — nên học bằng micro lot.',
        'Giá trị hợp đồng 1 lot ~ 265.000 USD tại giá 2.650; một nhịp 10 USD = 1.000 USD/lot.',
      ],
    },
    {
      id: 'ch2-l3',
      title: 'Đòn bẩy, margin, margin level và stop out',
      minutes: 8,
      body: `
        <p>Đòn bẩy cho phép bạn điều khiển một hợp đồng 265.000 USD mà chỉ ký quỹ một phần nhỏ. Với đòn bẩy <code>1:100</code>, margin yêu cầu = giá trị hợp đồng ÷ 100. Công thức ghi nhớ: <code>margin = giá × 100 × lot ÷ đòn bẩy</code>.</p>
        <h3>Ví dụ mở lệnh</h3>
        <p>Số dư 5.000 USD, đòn bẩy 1:100, mua <strong>1 lot</strong> ở 2.650: margin = <code>2.650 × 100 × 1 ÷ 100 = 2.650 USD</code>, còn <em>free margin</em> 2.350 USD. Nếu chỉ vào <strong>0,5 lot</strong>, margin là 1.325 USD — nhiều không khí hơn cho tài khoản nhỏ.</p>
        <h3>Equity và margin level</h3>
        <ul>
          <li><strong>Equity</strong> = số dư + lãi/lỗ thả nổi của các lệnh đang mở.</li>
          <li><strong>Margin level (ML)</strong> = <code>equity ÷ margin đang dùng × 100%</code>. ML càng cao, tài khoản càng thảnh thơi.</li>
          <li>Khi ML rơi xuống ngưỡng cảnh báo (thường <strong>100%</strong>), sàn báo <em>margin call</em>. Khi xuống ngưỡng <strong>stop out</strong> (thường <strong>50%</strong>), sàn tự đóng lệnh đang lỗ nhất của bạn.</li>
        </ul>
        <h3>Ví dụ số trọn bộ: nhìn stop out từ xa</h3>
        <p>Số dư 3.000 USD, mua <strong>0,5 lot</strong> (50 oz) ở 2.650 → margin 1.325 USD.</p>
        <ul>
          <li>Giá rơi 20 USD (về 2.630): lỗ <code>20 × 50 = 1.000 USD</code>, equity 2.000 → ML ≈ <strong>151%</strong>.</li>
          <li>Giá rơi 32 USD (về 2.618): lỗ 1.600 USD, equity 1.400 → ML ≈ <strong>106%</strong> — đã vào vùng cảnh báo.</li>
          <li>Stop out 50% kích hoạt khi equity = <code>0,5 × 1.325 = 662,5 USD</code>, tức lỗ 2.337,5 USD, tương ứng giá rơi khoảng <strong>46,75 USD</strong> (về ~2.603).</li>
        </ul>
        <h3>Hiểu đúng vai trò của đòn bẩy</h3>
        <p>Đòn bẩy cao không tự động làm bạn chết — <em>cỡ lệnh</em> mới quyết định mỗi nhịp giá lấy bao nhiêu tiền của bạn. Nhưng đòn bẩy cao cho phép bạn mở cỡ lệnh lớn, và đó là cái bẫy. Không dùng hết margin; giữ margin level an toàn (ví dụ luôn trên 300–500%) hoặc giảm lot. Thị trường có thể đi ngược hướng đúng hơn bạn tưởng trước khi đi đúng hướng bạn đoán.</p>
        <p><strong>Cảnh báo:</strong> đòn bẩy phóng đại cả lãi và lỗ. Với người mới, hãy coi đòn bẩy như một giới hạn cần tôn trọng, không phải nguồn lực cần tiêu hết.</p>
      `,
      keyPoints: [
        'margin = giá × 100 × lot ÷ đòn bẩy; 1 lot ở 2.650 với đòn bẩy 1:100 cần 2.650 USD.',
        'Margin level = equity ÷ margin × 100%; ~100% là cảnh báo, ~50% là stop out (sàn đóng lệnh lỗ nhất).',
        'Quyết định sống còn là cỡ lệnh, không phải con số đòn bẩy trên tài khoản.',
      ],
    },
    {
      id: 'ch2-l4',
      title: 'Swap qua đêm — chi phí của việc "để lệnh ngủ"',
      minutes: 5,
      body: `
        <p>Khi bạn giữ một lệnh XAU/USD qua "ngày giao dịch mới" của sàn — thường vào khoảng <strong>05:00–06:00 sáng giờ Việt Nam mùa đông (04:00–05:00 mùa hè)</strong> — tài khoản của bạn bị cộng hoặc trừ một khoản gọi là <strong>swap</strong>. Đó không phải phí tùy tiện: vàng giao ngay thanh toán sau 2 ngày (T+2), và khi cuốn sang ngày định giá kế tiếp, chênh lệch lãi suất giữa đồng USD và chi phí mượn vàng được trừ vào giá trị hợp đồng. Sàn quy khoản đó về tiền trong tài khoản của bạn.</p>
        <h3>Swap dương hay âm?</h3>
        <ul>
          <li>Với vàng, khi lãi suất USD cao, <strong>swap lệnh buy thường âm</strong> (bạn phải trả) vì chi phí giữ vàng qua đêm cộng lãi suất vốn.</li>
          <li><strong>Swap lệnh sell</strong> có thể dương hoặc âm tùy sàn và tùy thời kỳ — nhiều sàn hiện cũng để âm.</li>
          <li>Mỗi sàn công bố bảng swap riêng theo lot. <em>Luôn xem bảng swap trước khi giữ lệnh qua đêm.</em></li>
        </ul>
        <h3>Ví dụ số</h3>
        <p>Giả sử swap buy của XAU/USD là <code>−18 USD/lot/đêm</code>. Bạn giữ 0,5 lot buy trong 12 ngày: swap = <code>−18 × 0,5 × 12 = −108 USD</code>. Nếu lệnh chỉ lãi 80 USD theo giá, bạn vẫn <strong>lỗ ròng 28 USD</strong> sau swap. Swap âm hoạt động như một chiếc taxi chạy bấm đồng hồ — càng để lâu, càng trả nhiều, dù xe đứng yên.</p>
        <h3>Triple swap — thứ Tư nhân ba</h3>
        <p>Vì hợp đồng T+2 không định giá vào cuối tuần, lệnh còn giữ qua điểm chuyển ngày <strong>thứ Tư</strong> theo giờ New York — tức khoảng <strong>05:00–06:00 sáng thứ Năm giờ Việt Nam mùa đông (04:00–05:00 mùa hè)</strong> — bị tính swap <strong>gấp 3</strong> để bù cho thứ Bảy và Chủ nhật. Người mới hay bất ngờ khi thấy sáng thứ Năm tài khoản trừ một khoản lớn bất thường — đó không phải lỗi, đó là triple swap.</p>
        <p><strong>Cảnh báo:</strong> giao dịch trong ngày gần như không đụng tới swap, nhưng chiến lược giữ lệnh nhiều ngày bắt buộc phải cộng swap vào kế hoạch lãi/lỗ. Và đừng giữ lệnh qua đêm chỉ vì "mong nó quay về" — thời gian giữ lâu hơn không cải thiện một lệnh sai, nó chỉ cộng thêm chi phí.</p>
      `,
      keyPoints: [
        'Giữ lệnh qua điểm chuyển ngày (~05:00–06:00 sáng giờ VN mùa đông, 04:00–05:00 mùa hè) là bị tính swap.',
        'Swap buy vàng thường âm khi lãi suất USD cao; sell có thể dương hoặc âm — xem bảng swap của sàn.',
        'Thứ Tư swap tính gấp 3 để bù cuối tuần; swap phải nằm trong kế hoạch của lệnh giữ dài.',
      ],
    },
    {
      id: 'ch2-l5',
      title: 'Các loại lệnh: market, limit, stop, SL, TP và trailing stop',
      minutes: 7,
      body: `
        <p>Bấm "Mua" hay "Bán" chỉ là một nửa câu chuyện. Cách bạn <em>đặt</em> lệnh quyết định giá vào nào, rủi ro bao nhiêu, và thị trường có bắt bạn phải ngồi canh hay không.</p>
        <h3>Lệnh market — vào ngay, giá hiện tại</h3>
        <p>Lệnh market khớp ngay lập tức ở giá đối ứng: buy khớp ở Ask, sell khớp ở Bid. Ưu điểm là chắc chắn vào lệnh; nhược điểm là trong tin mạnh, giá bạn nhận được có thể khác giá bạn thấy (trượt giá — bài 7).</p>
        <h3>Lệnh limit và stop — đặt lệnh chờ</h3>
        <ul>
          <li><strong>Buy limit</strong>: đặt <em>dưới</em> giá hiện tại, chờ giá rẻ xuống vùng hỗ trợ để mua. Ví dụ: giá 2.650, đặt buy limit 2.645.</li>
          <li><strong>Sell limit</strong>: đặt <em>trên</em> giá hiện tại, chờ giá đắt lên vùng kháng cự để bán.</li>
          <li><strong>Buy stop</strong>: đặt <em>trên</em> giá hiện tại, mua ngay khi giá phá lên. Ví dụ: kháng cự 2.660, đặt buy stop 2.662 để chỉ tham gia khi vùng này bị xuyên.</li>
          <li><strong>Sell stop</strong>: đặt <em>dưới</em> giá hiện tại, bán ngay khi giá thủng xuống.</li>
        </ul>
        <p>Limit đòi giá <em>tốt hơn</em> giá hiện tại; stop chấp nhận giá <em>xấu hơn</em> để được đi cùng đà phá vỡ. Hai triết lý vào lệnh khác nhau, không phải lệnh tốt/xấu.</p>
        <h3>SL, TP và trailing stop — mệnh lệnh kết thúc</h3>
        <ul>
          <li><strong>Stop Loss (SL)</strong>: lệnh đóng tự động để giới hạn lỗ. Ví dụ: mua 2.650, SL 2.640 → rủi ro 10 USD/oz = <code>1.000 USD/lot</code>. <strong>Đặt SL cùng lúc với lệnh vào</strong>, không đặt sau.</li>
          <li><strong>Take Profit (TP)</strong>: chốt lãi theo kế hoạch. Mua 2.650, TP 2.670 → mục tiêu 2.000 USD/lot, tỷ lệ rủi ro–lợi nhuận 1:2.</li>
          <li><strong>Trailing stop</strong>: SL tự dời theo giá thuận. Trailing 5 USD: giá đi từ 2.650 lên 2.660, SL tự dời lên 2.655 — lỗ tối đa còn lại giảm, nhưng khoảng cách "thở" của lệnh cũng thay đổi.</li>
        </ul>
        <p><strong>Cảnh báo:</strong> SL khớp theo cơ chế thị trường, nên khi gap hoặc trượt giá, mức đóng có thể xấu hơn mức bạn đặt. SL cắt giảm rủi ro phần lớn thời gian, nhưng không phải bảo hiểm tuyệt đối — vì vậy cỡ lệnh vẫn phải nhỏ đủ để chịu được tình huống xấu nhất.</p>
      `,
      keyPoints: [
        'Market khớp ngay; limit đòi giá tốt hơn; stop chấp nhận giá xấu hơn để bắt đà phá vỡ.',
        'Đặt SL ngay khi vào lệnh: 10 USD/oz với 1 lot là 1.000 USD rủi ro — tính trước, không tính sau.',
        'Trailing stop dời SL theo giá thuận để bảo vệ lãi, nhưng vẫn có thể khớp lệch khi gap/trượt.',
      ],
    },
    {
      id: 'ch2-l6',
      title: 'Phiên Á, Âu, Mỹ và giờ thanh khoản theo giờ Việt Nam',
      minutes: 6,
      body: `
        <p>Thị trường vàng giấy chạy gần như 24 giờ mỗi ngày, 5 ngày mỗi tuần: mở từ sáng thứ Hai giờ VN, nghỉ một khung ngắn hằng ngày — khoảng <strong>05:00–06:00 sáng giờ VN mùa đông</strong> và <strong>04:00–05:00 mùa hè</strong> — và nghỉ cả cuối tuần từ sáng thứ Bảy đến sáng thứ Hai. Nhưng "mở 24 giờ" không có nghĩa "chất lượng như nhau 24 giờ" — thanh khoản dồn về vài khung giờ chính.</p>
        <h3>Bản đồ phiên theo giờ Việt Nam (UTC+7)</h3>
        <table>
          <tr><td><strong>Phiên</strong></td><td><strong>Giờ VN (ước lệ)</strong></td><td><strong>Đặc điểm</strong></td></tr>
          <tr><td>Á (Tokyo, Singapore)</td><td>07:00–15:00</td><td>Thanh khoản mỏng, biên độ nhỏ, giá thường đi ngang.</td></tr>
          <tr><td>Âu (London)</td><td>15:00–23:30</td><td>Thanh khoản tăng vọt; nhiều ngày, phiên London định hình xu hướng của cả ngày.</td></tr>
          <tr><td>Mỹ (New York)</td><td>20:00–05:00</td><td>Dữ liệu Mỹ quan trọng ra lúc 20:30 VN (mùa đông); biến động mạnh nhất.</td></tr>
          <tr><td>Giao nhau Âu–Mỹ</td><td>20:00–23:30</td><td>Thanh khoản cao nhất ngày, spread hẹp nhất — "giờ vàng" của XAU/USD.</td></tr>
        </table>
        <p>Bảng trên ghi theo <strong>giờ đông</strong>. Chỉ phiên Âu và phiên Mỹ dời giờ khi phương Tây chuyển sang giờ hè; phiên Á (Tokyo, Singapore) giữ cố định quanh 07:00–15:00 giờ VN. Mùa hè, London dời thành 14:00–22:30 và New York dời thành 19:00–04:00 giờ VN (ví dụ dữ liệu Mỹ 8:30 giờ New York ra lúc 19:30 VN thay vì 20:30). Lưu ý Âu và Mỹ đổi giờ không cùng ngày (lệch nhau vài tuần vào tháng 3 và tháng 10–11), nên có giai đoạn hơn một tuần hai bên đang lệch múi giờ với nhau.</p>
        <h3>Những mốc cần nhớ</h3>
        <ul>
          <li><strong>20:30 VN</strong> (mùa đông): khung dữ liệu Mỹ (CPI, NFP, PCE...). NFP thường vào thứ Sáu đầu tháng.</li>
          <li><strong>02:00–02:30 VN</strong> hôm sau: công bố và họp báo FOMC — tin nặng nhất với vàng.</li>
          <li><strong>04:00–07:00 sáng VN</strong> (cuối phiên Mỹ, giờ nghỉ rollover và đầu phiên Sydney): thanh khoản mỏng nhất — khung nghỉ hằng ngày nằm ở đây (05:00–06:00 mùa đông, 04:00–05:00 mùa hè); giá dễ di chuyển giật mạnh, bất thường rồi bật ngược.</li>
        </ul>
        <p><strong>Cảnh báo:</strong> người mới nên giao dịch ở khung thanh khoản cao (spread hẹp, khớp lệnh êm) và tuyệt đối tránh đặt lệnh mới trong vài phút quanh tin lớn. Giờ vắng khách không phải cơ hội "được giá tốt" — đó là lúc bạn trả spread đắt và chịu trượt giá nhiều nhất.</p>
      `,
      keyPoints: [
        'Thị trường vàng chạy 24/5, nghỉ hằng ngày ~05:00–06:00 sáng giờ VN mùa đông (04:00–05:00 mùa hè) và cả cuối tuần.',
        'Khung 20:00–23:30 giờ VN (giao London–New York) là lúc thanh khoản cao nhất, spread hẹp nhất.',
        'Dữ liệu Mỹ 20:30 VN, FOMC 02:00 VN hôm sau; mùa hè các mốc dời sớm ~1 tiếng.',
      ],
    },
    {
      id: 'ch2-l7',
      title: 'Trượt giá và gap — khi thị trường không khớp giá bạn thấy',
      minutes: 5,
      body: `
        <p>Trên sơ đồ, lệnh của bạn khớp đúng con số bạn bấm. Trong thực tế, có hai tình huống khiến giá thực tế khác giá mong đợi: <strong>trượt giá</strong> và <strong>gap</strong>. Chúng không xảy ra thường xuyên, nhưng khi xảy ra thì thường đúng lúc bạn yếu nhất.</p>
        <h3>Trượt giá (slippage)</h3>
        <p>Trượt giá là chênh lệch giữa giá bạn yêu cầu và giá thực tế khớp. Nó xuất hiện khi thanh khoản tại mức giá đó đã hết: tin ra trong tích tắc, spread giãn, giá chạy nhanh.</p>
        <ul>
          <li>Ví dụ: trước tin NFP, bạn đặt buy stop 2.660,00. Tin ra, giá nhảy vọt và lệnh khớp ở <strong>2.661,40</strong> — trượt 1,40 USD, tức <code>140 USD/lot</code> chi phí "vào cửa" ngay từ giây đầu tiên.</li>
          <li>Trượt giá cũng có thể có lợi (khớp đẹp hơn), nhưng <em>không được phép dựa vào</em>. Kế hoạch cần tính trượt xấu như một chi phí tiềm ẩn, đặc biệt với lệnh dừng (stop).</li>
        </ul>
        <h3>Gap — giá nhảy cóc</h3>
        <p>Thị trường 24/5 nhưng vẫn có khoảng trống giá: sau nghỉ hằng ngày, sau cuối tuần, sau kỳ lễ, hoặc trong vài tích tắc khi tin cực mạnh. Ví dụ: thứ Sáu giá đóng 2.650, cuối tuần có tin xấu, thứ Hai mở phiên ở <strong>2.628</strong> — gap 22 USD.</p>
        <p>Hệ quả trực tiếp với SL: bạn mua 1 lot ở 2.650, SL 2.640 (kế hoạch lỗ tối đa 1.000 USD). Khi gap mở ở 2.628, SL được gửi ra thị trường như lệnh bán market và khớp ở ~2.628 → lỗ thực tế khoảng <code>(2.650 − 2.628) × 100 = 2.200 USD</code>, gấp đôi kế hoạch. SL bảo đảm <em>lệnh sẽ được đóng</em>, không bảo đảm <em>giá đóng</em>.</p>
        <h3>Cách sống chung</h3>
        <ul>
          <li>Không giữ lệnh qua cuối tuần nếu kế hoạch không bắt buộc — gap cuối tuần là rủi ro kinh điển của vàng.</li>
          <li>Giảm cỡ lệnh trước tin lớn thay vì "căng cảnh giác" với cỡ lệnh cũ.</li>
          <li>Nhớ nghịch lý: cỡ lệnh nhỏ là lớp bảo vệ thật sự; SL chỉ là lớp bảo vệ thường trực.</li>
        </ul>
        <p>Hiểu trượt giá và gap không đảm bảo lãi — không điều gì đảm bảo lãi — nhưng giúp bạn tính trước chi phí và rủi ro thay vì phát hiện bằng tiền thật.</p>
      `,
      keyPoints: [
        'Trượt giá là chênh lệch giá yêu cầu và giá khớp; tệ nhất khi tin mạnh và thanh khoản mỏng.',
        'Gap làm SL khớp ở giá thị trường đầu tiên, lỗ có thể vượt xa kế hoạch (SL 2.640 khớp 2.628 → lỗ 2.200 USD/lot thay vì 1.000).',
        'Cỡ lệnh nhỏ là bảo vệ thật sự; SL là bảo vệ thường trực nhưng không tuyệt đối.',
      ],
    },
  ],
  quiz: [
    {
      q: 'Bảng giá XAU/USD hiển thị 2.650,10 / 2.650,30 (Bid/Ask). Bạn mở lệnh market mua 1 lot rồi đóng ngay ở giá đối ứng. Chi phí spread của lệnh là bao nhiêu?',
      options: [
        '0,20 USD',
        '20 USD',
        '2 USD',
        '200 USD',
      ],
      answer: 1,
      explain: 'Lệnh mua khớp ở Ask 2.650,30 và đóng ở Bid 2.650,10, đi được 0,20 USD hướng xấu. Với 1 lot = 100 oz: 0,20 × 100 = 20 USD. Đây là chi phí có sẵn của mọi lệnh, trước cả lãi hay lỗ.',
    },
    {
      q: 'Giá XAU/USD tăng 0,75 USD kể từ lúc bạn mua 0,5 lot. Lãi thô của lệnh là bao nhiêu?',
      options: [
        '7,5 USD',
        '37,5 USD',
        '75 USD',
        '375 USD',
      ],
      answer: 1,
      explain: '0,75 USD × 100 oz × 0,5 lot = 37,5 USD (chưa trừ spread, hoa hồng, swap). Quy tắc: giá đi 1 USD = 100 USD cho mỗi lot.',
    },
    {
      q: 'Sàn có đòn bẩy 1:100. Bạn mua 1 lot XAU/USD ở 2.650,00. Margin cần đặt cọc là bao nhiêu (gần đúng)?',
      options: [
        '26,5 USD',
        '265 USD',
        '2.650 USD',
        '265.000 USD',
      ],
      answer: 2,
      explain: 'Giá trị hợp đồng = 2.650 × 100 = 265.000 USD; margin = 265.000 ÷ 100 = 2.650 USD. Công thức: margin = giá × 100 × lot ÷ đòn bẩy.',
    },
    {
      q: 'Số dư 3.000 USD, margin đang dùng 1.325 USD, lệnh đang lỗ thả nổi 1.100 USD. Margin level là bao nhiêu (gần đúng) và điều gì cần chú ý?',
      options: [
        'Khoảng 143% — còn xa ngưỡng stop out 50%, nhưng đã nên theo dõi.',
        'Khoảng 57% — sắp bị stop out ngay lập tức.',
        'Khoảng 227% — tài khoản hoàn toàn an toàn, không cần để ý.',
        'Khoảng 50% — đang đúng ngưỡng stop out.',
      ],
      answer: 0,
      explain: 'Equity = 3.000 − 1.100 = 1.900 USD; margin level = 1.900 ÷ 1.325 × 100% ≈ 143%. Còn cách ngưỡng stop out 50% (equity ~662,5 USD) nhưng đà lỗ đang tiến gần — lúc này giảm cỡ lệnh hoặc đóng bớt là hành động hợp lý hơn là chờ.',
    },
    {
      q: 'XAU/USD đang ở 2.650 và có vùng kháng cự 2.660. Bạn chỉ muốn tham gia ngay khi giá phá lên trên vùng này. Loại lệnh phù hợp nhất là gì?',
      options: [
        'Buy limit tại 2.660',
        'Buy stop trên 2.660',
        'Sell limit tại 2.660',
        'Sell stop dưới 2.660',
      ],
      answer: 1,
      explain: 'Buy stop đặt trên giá hiện tại và chỉ kích hoạt khi giá đi lên chạm mức đó — đúng kịch bản "chờ phá kháng cự". Buy limit là chờ giá rẻ xuống dưới giá hiện tại, không dùng cho trường hợp này.',
    },
    {
      q: 'Bạn bán 1 lot ở 2.640 với SL 2.655. Thứ Sáu giá đóng 2.648; cuối tuần có tin mạnh, thứ Hai thị trường mở phiên gap lên 2.672. Điều gì xảy ra với SL?',
      options: [
        'SL khớp đúng 2.655, lỗ đúng 1.500 USD như kế hoạch.',
        'SL khớp ở giá thị trường đầu tiên sau gap (~2.672), lỗ khoảng 3.200 USD — lớn hơn kế hoạch.',
        'Gap lên giúp lệnh sell có lãi.',
        'Sàn tự hủy SL khi phát hiện gap.',
      ],
      answer: 1,
      explain: 'SL của lệnh sell là lệnh mua khớp theo giá thị trường. Khi gap vượt qua mức SL, lệnh được đóng ở giá khả dụng đầu tiên (~2.672): lỗ = (2.672 − 2.640) × 100 ≈ 3.200 USD thay vì 1.500 USD. SL đảm bảo lệnh được đóng, không đảm bảo mức giá — vì vậy cỡ lệnh nhỏ mới là bảo vệ thật sự.',
    },
  ],
};
