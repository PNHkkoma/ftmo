export default {
  id: 'ch3',
  title: 'Phân tích kỹ thuật',
  summary:
    'Nền tảng đọc biểu đồ vàng: nến, cấu trúc xu hướng, vùng hỗ trợ – kháng cự, các chỉ báo MA/EMA, RSI, MACD, Bollinger, ATR, Fibonacci, phân tích đa khung thời gian và mô hình giá kinh điển, kèm cách đặt dừng lỗ theo biến động.',
  lessons: [
    {
      id: 'ch3-l1',
      title: 'Đọc nến và các mẫu nến chính',
      minutes: 12,
      body: `<h3>Nến nói lên cuộc chiến cung – cầu</h3>
<p>Mỗi nến tóm tắt bốn con số: giá mở, cao nhất, thấp nhất và đóng cửa trong một khoảng thời gian. Thân nến là khoảng giữa giá mở và đóng cửa; bóng trên và bóng dưới cho biết giá từng đi xa hơn nhưng bị đẩy về. Ví dụ trên XAU/USD khung H1 (ký hiệu khung thời gian dùng trong toàn khóa: M15 – nến 15 phút, H1 – nến 1 giờ, H4 – nến 4 giờ, D1 – nến 1 ngày): mở 2.310,00, cao 2.322,00, thấp 2.308,00, đóng 2.320,50. Thân tăng 10,50 USD, bóng trên chỉ 1,50 USD, bóng dưới 2,00 USD: người mua kiểm soát phần lớn phiên và giữ được phần thắng khi đóng cửa.</p>
<h3>Các mẫu một nến cần nhớ</h3>
<ul>
<li><strong>Búa (hammer)</strong>: thân nhỏ nằm phía trên, bóng dưới dài gấp 2–3 lần thân, xuất hiện sau nhịp giảm — dấu hiệu người bán đã bị đẩy lùi.</li>
<li><strong>Sao băng (shooting star)</strong>: đối xứng của búa, bóng trên dài, xuất hiện sau nhịp tăng.</li>
<li><strong>Doji</strong>: giá mở và đóng gần trùng nhau, thị trường cân bằng, thiếu quyết đoán.</li>
<li><strong>Marubozu</strong>: gần như không có bóng, một phe áp đảo hoàn toàn trong suốt phiên.</li>
</ul>
<h3>Mẫu nhiều nến</h3>
<p><strong>Engulfing tăng</strong>: nến xanh bao trọn toàn bộ thân nến đỏ liền trước, ý nghĩa rõ nhất khi xuất hiện ngay tại một vùng hỗ trợ đã biết. <strong>Ngôi sao buổi sáng</strong> gồm ba nến: giảm mạnh, thân nhỏ lấp lửng, rồi nến xanh đóng sâu vào thân nến đầu tiên. Trên XAU/USD, mẫu nến đáng tin nhất là mẫu xuất hiện ở vùng giá quan trọng (2.300, 2.320, đỉnh – đáy cũ của D1) thay vì ở giữa đường giá.</p>
<h3>Cảnh báo quan trọng</h3>
<ul>
<li>Mẫu nến chỉ thể hiện xác suất, không phải lời hứa; luôn phải đặt trong bối cảnh của khung lớn hơn.</li>
<li>Trong phiên công bố tin (CPI, NFP, FOMC), nến bị giãn méo, bóng rất dài không còn mang ý nghĩa mẫu hình thông thường.</li>
<li>Spread XAU/USD thường 0,2–0,5 USD; thân nến nhỏ hơn spread trên khung nhỏ gần như không giao dịch được.</li>
</ul>`,
      keyPoints: [
        'Thân nến cho biết phe thắng, bóng nến cho biết cuộc phản kháng.',
        'Mẫu nến chỉ có ý nghĩa ở vùng giá quan trọng và trong bối cảnh xu hướng.',
        'Không đọc mẫu nến ngay khi tin lớn vừa công bố, độ nhiễu quá cao.',
      ],
    },
    {
      id: 'ch3-l2',
      title: 'Xu hướng và cấu trúc đỉnh – đáy',
      minutes: 10,
      body: `<h3>Định nghĩa xu hướng theo cấu trúc</h3>
<p>Xu hướng tăng là chuỗi <strong>đỉnh và đáy nâng dần</strong>; xu hướng giảm là chuỗi đỉnh và đáy hạ dần; thị trường đi ngang khi đỉnh – đáy nằm gọn trong một dải. Cách nhìn này khách quan hơn cảm giác "giá đang lên". Ví dụ XAU/USD khung D1: đáy lần lượt 2.280 → 2.305 → 2.320 và đỉnh 2.330 → 2.355 → 2.375. Mỗi đáy mới cao hơn đáy cũ, mỗi đỉnh mới cao hơn đỉnh cũ: cấu trúc tăng rõ ràng, ưu tiên của người học là tìm điểm mua, không phải bán theo tin đồn đỉnh.</p>
<h3>Phá vỡ cấu trúc</h3>
<p>Khi giá <em>đóng cửa</em> dưới đáy gần nhất, cấu trúc bắt đầu bị nghi ngờ. Nếu đáy 2.320 bị phá về 2.312 và giá không lấy lại được trong vài nến, đó là dấu hiệu đổi tính (change of character): ngừng tìm điểm mua, chuyển sang chờ bằng chứng mới. Tên gọi BOS (Break of Structure – phá vỡ cấu trúc) hay CHoCH (Change of Character – đổi tính) tùy trường phái, nhưng bản chất chỉ là <em>chuỗi đỉnh – đáy đã ngừng tuân theo quy luật cũ</em>.</p>
<h3>Đường xu hướng</h3>
<p>Nối ít nhất hai đáy nâng dần (xu hướng tăng) hoặc hai đỉnh hạ dần (xu hướng giảm). Đường chỉ thực sự hữu ích khi được chạm lần thứ ba và giá phản ứng tại đó. Phá đường xu hướng kèm nến đóng cửa rõ ràng, sau đó kiểm tra lại (retest) từ phía kia, là tín hiệu đổi hướng sớm hơn so với chờ cấu trúc vỡ hoàn toàn.</p>
<h3>Cảnh báo</h3>
<ul>
<li>Đừng vẽ đường xu hướng "nghiêng cho khớp" giá; một đường đáng tin phải mô tả được nhiều điểm chạm tự nhiên.</li>
<li>Xu hướng của D1 có thể khác hẳn M15; luôn nói rõ mình đang bàn xu hướng của khung nào.</li>
<li>Kết thúc xu hướng không có chuông báo; mọi dấu hiệu chỉ cho thấy xác suất thay đổi, chưa từng có xác suất 100%.</li>
</ul>`,
      keyPoints: [
        'Xu hướng được định nghĩa bằng chuỗi đỉnh – đáy, không phải cảm giác.',
        'Nến đóng cửa phá đáy/đỉnh gần nhất là cảnh báo đầu tiên về thay đổi cấu trúc.',
        'Đường xu hướng cần ít nhất ba điểm chạm phản ứng mới đáng tin.',
      ],
    },
    {
      id: 'ch3-l3',
      title: 'Hỗ trợ, kháng cự và vùng cung – cầu',
      minutes: 12,
      body: `<h3>Vùng, không phải đường</h3>
<p>Hỗ trợ là vùng giá nơi nhu cầu mua đủ mạnh để dừng đà giảm; kháng cự là vùng nguồn cung tràn ra dừng đà tăng. Thị trường vàng có "bộ nhớ" rất tốt: vùng từng tạo phản ứng mạnh sẽ được nhiều người nhớ tới và hành động lại. Vì vậy hãy đánh dấu bằng <strong>hộp (zone)</strong> vài USD, ví dụ 2.300–2.305, thay vì một con số chính xác 2.302.</p>
<h3>Khi nào một vùng đáng tin</h3>
<ul>
<li>Đã tạo phản ứng rõ ít nhất một lần và được thử lại: ví dụ vùng 2.300–2.305 chạm bốn lần trong ba tuần trên H4.</li>
<li>Giá rời vùng nhanh bằng nến dài, ít chồng lấn: cho thấy một phe bị bỏ lại và buộc phải hành động.</li>
<li>Vùng trùng số tròn tâm lý (2.300), mức cao – thấp cũ của D1, hoặc đường EMA50 D1 (EMA – đường trung bình động có trọng số nghiêng về dữ liệu gần; EMA50 là EMA của 50 phiên, sẽ tìm hiểu kỹ ở bài sau).</li>
</ul>
<h3>Đảo vai trò (role reversal)</h3>
<p>Kháng cự bị phá mạnh thường trở thành hỗ trợ, và ngược lại. Ví dụ: sau nhiều lần bị chặn ở 2.320, XAU/USD đóng cửa D1 vượt lên; khi giá quay về, vùng 2.318–2.322 (kháng cự cũ) trở thành vùng theo dõi mua lại. Nếu giá quay về và <em>xuyên thủng</em> vùng đó thay vì đỡ, vai trò mới đã thất bại — dấu hiệu mạnh hơn của sự đảo ngược.</p>
<h3>Vùng cung – cầu</h3>
<p>Khác hỗ trợ – kháng cự truyền thống, vùng cung – cầu tìm điểm gốc của nhịp giá: nơi giá bật lên hoặc rơi xuống rất nhanh sau khi dừng (sự mất cân bằng giữa hai phe). Cách đo thông thường: lấy vùng thân nến cuối cùng trước cú bật, bỏ qua bóng, rồi mở rộng vài USD hai bên.</p>
<h3>Cảnh báo</h3>
<ul>
<li>Vùng càng bị thử nhiều lần, các lệnh dừng càng chất đống sau đó; lần thử thứ năm thường yếu hơn lần đầu.</li>
<li>Đặt lệnh ngay khi giá chạm vùng là bắt dao rơi; hãy chờ nến xác nhận ở khung nhỏ hoặc một cấu trúc quay đầu rõ ràng.</li>
</ul>`,
      keyPoints: [
        'Đánh dấu vùng giá vài USD, không phải một con số chính xác.',
        'Kháng cự bị phá có thể thành hỗ trợ; xác nhận vai trò mới bằng retest.',
        'Vùng càng bị thử nhiều lần càng kém tin cậy.',
      ],
    },
    {
      id: 'ch3-l4',
      title: 'MA, EMA và tín hiệu giao cắt',
      minutes: 12,
      body: `<h3>SMA và EMA khác nhau thế nào</h3>
<p>SMA tính trung bình đều các giá đóng cửa: 5 phiên XAU/USD đóng ở 2.300, 2.305, 2.310, 2.315, 2.320 thì SMA5 = 2.310. EMA gán trọng số lớn hơn cho dữ liệu gần nên quay theo giá nhanh hơn. Quy ước phổ biến: EMA20 cho nhịp ngắn, EMA50 cho xu hướng trung hạn, SMA200 hoặc EMA200 cho xu hướng chính trên D1.</p>
<h3>Ba cách dùng</h3>
<ul>
<li><strong>Bộ lọc hướng</strong>: chỉ xét lệnh mua khi giá đứng trên EMA50 H4 và EMA50 dốc lên; chỉ xét lệnh bán khi ngược lại. Đây là cách dùng ít rủi ro nhất.</li>
<li><strong>Vùng động</strong>: trong trend mạnh, giá thường kéo về quanh EMA20–EMA50 rồi tiếp diễn; đó là chỗ theo dõi tín hiệu khung nhỏ, không phải chỗ đoán đáy ngược trend.</li>
<li><strong>Giao cắt</strong>: EMA20 cắt lên EMA50 là tín hiệu động lượng chuyển sang tăng; trên D1 tín hiệu này chậm nhưng ít nhiễu hơn nhiều so với trên M15.</li>
</ul>
<h3>Ví dụ số</h3>
<p>Giả sử trên H4: EMA20 = 2.326,5, EMA50 = 2.318,0, giá 2.331, EMA50 dốc lên. Bối cảnh nghiêng về mua các nhịp giảm về 2.320–2.326, dừng lỗ dưới cấu trúc gần nhất — không phải dưới con số EMA. Ngược lại, nếu EMA20 vừa cắt xuống EMA50 trong khi giá đứng dưới EMA200 của D1, mọi tín hiệu mua từ khung nhỏ chỉ nên coi là nhịp hồi kỹ thuật trong giảm.</p>
<h3>Cảnh báo</h3>
<ul>
<li>Giao cắt MA là chỉ báo trễ: nó xác nhận điều đã xảy ra, không dự đoán tương lai.</li>
<li>Thị trường đi ngang làm MA cắt qua cắt lại liên tục (whipsaw) — nguồn lỗ kinh điển của người mới.</li>
<li>MA không phải "hỗ trợ có phép"; giá xuyên qua EMA50 bình thường như xuyên qua bất kỳ vùng giá nào.</li>
</ul>`,
      keyPoints: [
        'EMA phản ứng nhanh hơn SMA vì trọng số nghiêng về dữ liệu gần.',
        'Dùng MA làm bộ lọc hướng trước, tín hiệu giao cắt sau.',
        'MA vô dụng, thậm chí gây hại, trong thị trường đi ngang.',
      ],
    },
    {
      id: 'ch3-l5',
      title: 'RSI và phân kỳ',
      minutes: 10,
      body: `<h3>RSI đo tốc độ, không đo hướng</h3>
<p>RSI (Relative Strength Index – chỉ số sức mạnh tương đối) đo tốc độ biến động tăng/giảm của giá, dao động trong 0–100, mặc định tính trên 14 phiên. Quy ước quen thuộc: trên 70 là vùng quá mua, dưới 30 là vùng quá bán. Nhưng trong trend mạnh của vàng, RSI có thể nằm trên 70 nhiều phiên liền trong khi giá vẫn lập đỉnh mới: tháng 9–10/2025, RSI ngày nằm trên 70 suốt 22 phiên liền trong khi vàng vẫn tăng. RSI 78 trên D1 trong một đợt tăng mạnh không phải tín hiệu bán; nó nói động lượng đang rất mạnh và giá có thể còn chạy.</p>
<h3>Phân kỳ</h3>
<p><strong>Phân kỳ âm</strong>: giá lập đỉnh cao hơn nhưng RSI lập đỉnh thấp hơn. Ví dụ XAU/USD H4: đỉnh giá 2.360 với RSI 72, sau đó đỉnh 2.375 với RSI 63 — cú leo mới tốn nhiều sức hơn nhưng sinh ít kết quả hơn. <strong>Phân kỳ dương</strong>: giá lập đáy thấp hơn (2.280 rồi 2.270) nhưng RSI cao hơn (26 rồi 34) — phe bán đang mất đà. Phân kỳ là <em>cảnh báo động lượng</em>, không phải lệnh mua hay bán.</p>
<h3>Cách dùng an toàn</h3>
<ul>
<li>Chờ xác nhận: sau phân kỳ âm, đợi nến đóng cửa phá đáy nhỏ gần nhất rồi mới cân nhắc bán; nếu không, phân kỳ có thể kéo dài thêm một đợt đỉnh nữa rồi giá mới quay đầu.</li>
<li>Nếu xuất hiện phân kỳ âm trên H1 trong khi D1 tăng, chỉ coi đó là cảnh báo nhịp tăng H1 có thể điều chỉnh (để đứng ngoài chờ mua thấp hơn), tuyệt đối không dùng để bán bắt đỉnh D1; muốn vào mua theo trend D1 bằng phân kỳ, hãy chờ H1 chỉnh về hỗ trợ rồi tìm phân kỳ dương trên H1/M15.</li>
<li>Trả lời trước câu hỏi "nếu sai thì thoát ở đâu": RSI không cho điểm dừng lỗ, cấu trúc giá mới cho.</li>
</ul>
<h3>Cảnh báo</h3>
<ul>
<li>Quá mua không có nghĩa là sẽ giảm ngay; đây là lỗi phổ biến nhất khi dùng RSI.</li>
<li>Phân kỳ có thể lặp lại nhiều lần liên tiếp trước khi giá thực sự đổi hướng.</li>
</ul>`,
      keyPoints: [
        'RSI trên 70 hay dưới 30 chỉ là trạng thái, không phải lệnh.',
        'Phân kỳ so sánh hai đỉnh (hoặc hai đáy) liên tiếp của giá với RSI.',
        'Luôn chờ xác nhận của giá sau phân kỳ trước khi hành động.',
      ],
      sources: [
        { title: 'Tính từ giá XAU/USD thật của trang, từ 2013', url: '#/phan-tich' },
      ],
    },
    {
      id: 'ch3-l6',
      title: 'MACD — đo động lượng và đổi chiều',
      minutes: 10,
      body: `<h3>Cấu tạo</h3>
<p>MACD gồm ba bộ phận: đường MACD = EMA12 − EMA26; đường tín hiệu là EMA9 của đường MACD; histogram = MACD − tín hiệu. Ví dụ số trên XAU/USD H4: EMA12 = 2.325,0, EMA26 = 2.318,0, nên MACD = +7,0; nếu signal = +5,6 thì histogram = +1,4 — xu hướng tăng và động lượng đang mở rộng.</p>
<h3>Đọc tín hiệu</h3>
<ul>
<li><strong>Histogram dương và mở rộng</strong>: lực tăng mạnh dần; <strong>âm và mở rộng (lệch sâu hơn)</strong>: lực giảm mạnh dần.</li>
<li><strong>Cắt đường tín hiệu</strong>: MACD cắt lên signal là tín hiệu tăng sớm, cắt xuống là tín hiệu giảm. Độ tin cậy cao hơn khi crossover xảy ra dưới đường 0 (sau nhịp điều chỉnh) thay vì ở vùng giá đã kéo dài rất xa.</li>
<li><strong>Cắt đường 0</strong>: MACD vượt lên trên 0 nghĩa là EMA12 đã vượt EMA26 — tương đương giao cắt MA, dùng để xác nhận hướng chứ không để đoán trước.</li>
</ul>
<h3>Kết hợp như thế nào</h3>
<p>MACD tốt nhất khi đi cùng một bộ lọc hướng. Ví dụ: chỉ nhận tín hiệu MACD cắt lên signal khi giá đứng trên EMA50 H4 và tín hiệu không đối nghịch với D1. Histogram co lại qua nhiều nến liên tiếp là cảnh báo sớm rằng nhịp hiện tại đang mệt — dù giá chưa đảo chiều, tỷ lệ thắng của các lệnh nối đuôi trend đã giảm rõ rệt.</p>
<h3>Cảnh báo</h3>
<ul>
<li>MACD trễ hơn giá: trong cú bật đổ kiểu chữ V, tín hiệu thường đến khi nhịp đã đi được một đoạn dài.</li>
<li>Thị trường đi ngang sinh crossover liên tục, phần lớn là nhiễu.</li>
<li>Không so giá trị MACD tuyệt đối giữa hai giai đoạn có biến động khác nhau; hãy so dấu và hình dạng.</li>
</ul>`,
      keyPoints: [
        'MACD = EMA12 − EMA26; histogram = MACD − đường tín hiệu EMA9.',
        'Crossover gần vùng 0 kèm đồng thuận D1 đáng tin hơn crossover ở vùng cao.',
        'Histogram co lại là động lượng giảm, chưa phải đảo chiều.',
      ],
    },
    {
      id: 'ch3-l7',
      title: 'Bollinger Bands — băng biến động',
      minutes: 10,
      body: `<h3>Cách tạo băng</h3>
<p>Bollinger Bands vẽ SMA20 ở giữa, hai băng trên và dưới cách ±2 độ lệch chuẩn. Cách hiểu phổ biến là gần như mọi giá đều nằm trong băng, nhưng đó là giả định phân phối chuẩn — giá thật không tuân theo. Kiểm trên giá vàng từ 2013 tới nay: chỉ khoảng 87% nến đóng cửa nằm trong băng (M15, H1, H4 đều gần 87%, D1 86%). Nghĩa là cứ khoảng 8 nến lại có 1 nến đóng ngoài băng, nên chạm hay vượt băng không phải tín hiệu đảo chiều. Băng rộng = biến động lớn; băng hẹp = thị trường yên tĩnh. Ví dụ ở vùng giá 2.320 (giai đoạn giá thấp), băng H1 đang yên tĩnh có thể chỉ rộng 6–8 USD; nay vùng giá cao hơn nhiều nên băng rộng hơn nhiều; trong phiên công bố NFP, băng có thể nở ra gấp ba lần chỉ trong vài nến.</p>
<h3>Squeeze và cú bung</h3>
<p>Khi băng hẹp dần về mức hiếm thấy trong vài tuần (squeeze), thị trường đang nén năng lượng. Squeeze <strong>không nói hướng</strong>: giá có thể bung lên hoặc xuống, thường kèm một sự kiện. Cách xử lý an toàn: đánh dấu hai biên, chờ nến đóng cửa ra ngoài băng kèm băng nở nhanh, rồi mới cân nhắc theo hướng đó — không đặt cược trước.</p>
<h3>Đi dọc biên</h3>
<p>Trong trend mạnh, giá có thể "đi bộ" dọc băng trên nhiều phiên (walking the band): chạm biên trên là dấu hiệu tiếp diễn chứ không phải bán. Ngược lại, trong thị trường đi ngang, chạm biên dưới kèm nến đảo chiều là tín hiệu hồi về đường giữa. Cùng một sự kiện, hai bối cảnh, hai kết luận: quyết định nằm ở việc xác định thị trường đang có trend hay đang đi ngang.</p>
<h3>Ví dụ số</h3>
<p>SMA20 = 2.320, độ lệch chuẩn H1 = 4,0 → băng trên ≈ 2.328, băng dưới ≈ 2.312. Giá đóng cửa 2.331, ngoài băng trên: hoặc trend mạnh đang tiếp diễn, hoặc cú bung sau squeeze — nhìn lại 20–30 nến trước để phân loại trước khi hành động.</p>
<h3>Cảnh báo</h3>
<ul>
<li>Bán chỉ vì "chạm biên trên" là cách mất tiền nhanh nhất trong trend tăng mạnh.</li>
<li>Độ lệch chuẩn tính từ quá khứ; tin đột xuất có thể giữ giá ngoài băng lâu hơn bạn tưởng.</li>
</ul>`,
      keyPoints: [
        'Băng rộng hay hẹp phản ánh biến động, không dự đoán hướng.',
        'Squeeze báo hiệu sắp bung nhưng không cho biết chiều bung.',
        'Trong trend, chạm biên là tín hiệu tiếp diễn; trong side mới là tín hiệu hồi.',
      ],
      sources: [
        { title: 'Tính từ giá XAU/USD thật của trang, từ 2013', url: '#/phan-tich' },
      ],
    },
    {
      id: 'ch3-l8',
      title: 'ATR và đặt dừng lỗ theo biến động',
      minutes: 12,
      body: `<h3>ATR là gì</h3>
<p>True range của một nến = max(cao − thấp, |cao − đóng nến trước|, |thấp − đóng nến trước|); ATR là trung bình true range của 14 nến. ATR trả lời câu hỏi: "một nến thường đi được bao nhiêu USD?". Tham khảo trên XAU/USD: tháng 11–12/2026, ATR(14) khoảng 9 USD (M15), 19 USD (H1), 40 USD (H4) và 98 USD (D1); năm 2023 chỉ khoảng 2, 4, 8,5 và 24 USD. Quy ra tỷ lệ giá, mức điển hình từ 2013 là khoảng 0,13% (M15), 0,24% (H1), 0,5% (H4) và 1,35% (D1). Con số thay đổi rất mạnh theo giai đoạn: luôn đọc ATR hiện tại, đừng nhớ con số cũ.</p>
<h3>Đặt SL theo biến động</h3>
<p>SL cố định "cách 3 USD cho chắc" sẽ bị quét rất nhanh khi nhiễu bình thường mỗi nến đã lớn hơn vậy. Quy tắc phổ biến: khoảng cách SL = 1,5–2,0 × ATR từ giá vào, sau đó neo vào cấu trúc (dưới đáy gần nhất) nếu cấu trúc xa hơn. Ví dụ giả định để tập tính toán: mua 2.320, ATR H4 = 8,0, chọn 1,5×ATR → SL = 2.320 − 12 = 2.308; nếu đáy gần nhất là 2.305 (nằm dưới 2.308, tức xa hơn), đẩy SL xuống dưới đáy, khoảng 2.302–2.303, đừng ép gần lại cho "gọn".</p>
<h3>Từ SL đến khối lượng lệnh</h3>
<p>Biết khoảng cách SL mới tính được lot. Ví dụ giả định (giữ nguyên số tròn ở trên, không phải ATR hiện tại): rủi ro cho phép 1% trên tài khoản 10.000 USD là 100 USD. SL cách 12 USD/oz; mỗi lot (100 oz) đi 1 USD = 100 USD, nên 12 USD tương đương 1.200 USD/lot. Khối lượng = 100 ÷ 1.200 ≈ 0,08 lot. ATR lớn → SL xa → lot nhỏ. Đây là lý do vàng không thể giao dịch với khối lượng như cặp ngoại tệ chậm.</p>
<h3>Cảnh báo</h3>
<ul>
<li>ATR giãn vọt quanh tin CPI, NFP, FOMC: cùng công thức, khoảng cách phải nới ra, hoặc tạm đứng ngoài.</li>
<li>ATR là chỉ báo quá khứ; gap mở phiên có thể vượt qua SL mà không khớp tại mức đã đặt.</li>
<li>Đừng thu hẹp SL chỉ để tăng lot; đó là phóng đại rủi ro theo cách ngược đời.</li>
</ul>`,
      keyPoints: [
        'ATR đo biến động trung bình gần nhất, tính bằng USD.',
        'SL theo ATR (1,5–2×) tránh bị nhiễu bình thường quét.',
        'Khối lượng lệnh tính từ khoảng cách SL, không chọn lot trước rồi ép SL.',
      ],
      sources: [
        { title: 'Tính từ giá XAU/USD thật của trang, từ 2013', url: '#/phan-tich' },
      ],
    },
    {
      id: 'ch3-l9',
      title: 'Fibonacci thoái lui và mở rộng',
      minutes: 12,
      body: `<h3>Vẽ đúng sóng</h3>
<p>Fibonacci thoái lui đo một nhịp giá rõ ràng. Trong xu hướng tăng, kéo công cụ từ đáy sóng lên đỉnh sóng; các mức 23,6%, 38,2%, 50%, 61,8% sẽ đánh dấu vùng giá có thể dừng nếu thị trường điều chỉnh. Ví dụ XAU/USD: đáy 2.280, đỉnh 2.360, biên độ 80 USD. Mức thoái lui tương ứng: 38,2% → 2.329,4; 50% → 2.320,0; 61,8% → 2.310,6.</p>
<h3>Vùng hội tụ mới đáng chú ý</h3>
<p>Một mức Fib lẻ loi không đáng tin. Sức mạnh xuất hiện khi nó trùng bằng chứng khác: mức 61,8% của ví dụ (2.310,6) nằm ngay trong vùng hỗ trợ cũ 2.308–2.312 → vùng "Fib + cấu trúc" quan trọng hơn hẳn một đường đơn. Kiểm tra 837 nhịp hồi trên H4 từ 2013 cho thấy độ sâu nhịp hồi rải khá đều từ 30% tới 80% — không mức Fibonacci nào được giá tôn trọng hơn hẳn. Hãy dùng Fibonacci như cách chia vùng để lập kế hoạch, và chỉ tin khi trùng cấu trúc giá. Hồi sâu hơn khoảng 80% nghĩa là phần lớn nhịp tăng đã mất, nên xem lại bối cảnh.</p>
<h3>Mở rộng để tìm mục tiêu</h3>
<p>Sau khi sóng điều chỉnh kết thúc ở 2.320 và giá quay lên, mục tiêu mở rộng thường dùng là 1,618 × biên độ sóng gốc tính từ đáy: 2.280 + 1,618 × 80 ≈ 2.409,4. Người thực hành thận trọng hơn lấy 1,272 (≈ 2.381,8) làm mục tiêu đầu, chốt từng phần khi tới, và chỉ coi 2,618 có ý nghĩa trong cú bung cực mạnh kèm tin lớn.</p>
<h3>Cảnh báo</h3>
<ul>
<li>Vẽ sai hướng (từ đỉnh xuống đáy trong trend tăng) là lỗi số một của người mới; luôn vẽ theo chiều sóng chính.</li>
<li>Giá không "tôn trọng" Fib; nhiều cú quay đầu bỏ qua 61,8% rồi đi thẳng.</li>
<li>Mức Fib tự hoàn thành một phần vì nhiều người cùng nhìn; khi tin lớn thay đổi bối cảnh, mọi mức đều có thể bị xuyên thủng.</li>
</ul>`,
      keyPoints: [
        'Vẽ Fib theo chiều sóng chính: đáy lên đỉnh trong tăng, đỉnh xuống đáy trong giảm.',
        'Dùng Fib để chia vùng lập kế hoạch; chỉ tin mức trùng cấu trúc giá, hồi sâu hơn ~80% là mất phần lớn nhịp gốc.',
        'Mở rộng 1,272–1,618 là mục tiêu ước lượng, không phải cam kết sẽ tới.',
      ],
      sources: [
        { title: 'Tính từ giá XAU/USD thật của trang, từ 2013', url: '#/phan-tich' },
      ],
    },
    {
      id: 'ch3-l10',
      title: 'Phân tích đa khung thời gian',
      minutes: 10,
      body: `<h3>Nguyên tắc trên – dưới</h3>
<p>Phân tích đa khung hoạt động theo một nguyên tắc đơn giản: <strong>khung lớn quyết định hướng, khung giữa tìm vùng, khung nhỏ chọn điểm vào</strong>. Bộ khung hợp lý theo tỷ lệ khoảng 1:4–1:6: D1 → H4 → H1 → M15. Xem quá nhiều khung cùng lúc chỉ tạo nhiễu và làm mất quyết đoán.</p>
<h3>Một kịch bản đầy đủ</h3>
<p>D1: giá trên EMA50, chuỗi đỉnh – đáy nâng dần, ATR D1 = 30 USD → thiên hướng mua. H4: nhịp điều chỉnh về vùng 2.318–2.326, trùng 50% Fibonacci của nhịp tăng gần nhất và EMA20 H4. H1: xuất hiện nến búa, RSI hồi từ 35 lên 45, sau đó nến kế tiếp đóng cửa trên đỉnh nến búa → điều kiện vào mua <em>theo hướng D1</em>, SL dưới đáy H1, mục tiêu gợi ý từ cấu trúc D1 và mở rộng Fibonacci.</p>
<h3>Khi các khung mâu thuẫn</h3>
<p>Nếu D1 giảm nhưng H1 tăng, nhịp tăng của H1 gần như chắc chắn chỉ là hồi phục trong một xu hướng giảm lớn. Người mới hay "thấy xanh ở khung nhỏ rồi mua ngược D1" — thực chất là mua ngược xu hướng chính mà tự tin đang bắt đáy. Quy tắc: khi hai khung mâu thuẫn, hoặc chờ khung nhỏ quay về đồng thuận với khung lớn, hoặc bỏ kịch bản này và chờ cơ hội khác.</p>
<h3>Cảnh báo</h3>
<ul>
<li>Đa khung không biến tín hiệu xấu thành tín hiệu tốt; nó chỉ giúp xếp thứ tự ưu tiên.</li>
<li>Khung nhỏ sinh tín hiệu thường xuyên hơn nhưng chất lượng thấp hơn; đừng để H1 hay M15 dẫn dắt quyết định khi D1 còn mập mờ.</li>
<li>Mỗi lần chuyển khung, vẽ lại vùng hỗ trợ – kháng cự theo đúng khung đó; vùng của H4 hiếm khi chính xác trên M15.</li>
</ul>`,
      keyPoints: [
        'Khung lớn định hướng, khung giữa cho vùng giá, khung nhỏ cho điểm vào.',
        'Bộ khung gọn: D1 – H4 – H1 (– M15), tỷ lệ khoảng 1:4–1:6.',
        'Khung mâu thuẫn thì chờ đồng thuận hoặc đứng ngoài.',
      ],
    },
    {
      id: 'ch3-l11',
      title: 'Mô hình giá kinh điển',
      minutes: 12,
      body: `<h3>Mô hình đảo chiều</h3>
<p><strong>Vai – đầu – vai</strong> gồm ba đỉnh: vai trái, đầu cao hơn, vai phải thấp hoặc bằng vai trái, tất cả quay quanh một đường cổ (neckline). Ví dụ XAU/USD D1: vai 2.360, đầu 2.385, vai 2.358, đường cổ 2.330. Mô hình hoàn tất khi nến <em>đóng cửa</em> dưới cổ; mục tiêu dự kiến = cổ − chiều cao mẫu = 2.330 − (2.385 − 2.330) = 2.275. <strong>Hai đỉnh</strong> (chữ M) và <strong>hai đáy</strong> (chữ W) hoạt động cùng logic, chiều cao đo từ đỉnh/đáy giữa tới đường nối.</p>
<h3>Mô hình tiếp diễn</h3>
<ul>
<li><strong>Tam giác</strong>: đỉnh hạ dần (2.380 → 2.340) và đáy nâng dần (2.280 → 2.305) hội tụ về một điểm. Thường bung theo hướng trend trước đó; mục tiêu ước lượng bằng chiều rộng lớn nhất của mẫu tính từ điểm phá vỡ.</li>
<li><strong>Cờ (flag)</strong>: cột giá dốc đứng rồi đi ngang hẹp, nghiêng ngược chiều trend; phá biên cờ theo hướng cũ, mục tiêu = chiều cao cột giá.</li>
<li><strong>Nêm dốc lên</strong> xuất hiện cuối trend tăng thường là dấu hiệu đảo chiều, khác với cờ nghiêng ngược chiều.</li>
</ul>
<h3>Quy tắc dùng chung</h3>
<ul>
<li>Mô hình chỉ tồn tại sau khi nến đóng cửa phá vỡ biên; trước đó nó chỉ là giả định đẹp.</li>
<li>Breakout giả rất phổ biến: chờ nến đóng cửa ngoài biên trên khung lớn, hoặc đợi giá retest biên từ phía mới rồi mới cân nhắc.</li>
<li>Mục tiêu theo chiều cao mẫu là <em>ước lượng</em>: chốt từng phần khi gần tới, đừng giữ máy móc "cho tới đích".</li>
</ul>
<h3>Cảnh báo</h3>
<ul>
<li>Không mô hình nào có tỷ lệ thắng tuyệt đối; hãy để dừng lỗ quyết định số phận của mỗi lệnh.</li>
<li>Mô hình trên khung nhỏ nhiều nhiễu; vai – đầu – vai trên M15 không so được với cùng mô hình trên D1.</li>
</ul>`,
      keyPoints: [
        'Vai – đầu – vai và hai đỉnh/đáy là mô hình đảo chiều; tam giác và cờ là tiếp diễn.',
        'Mô hình hoàn tất khi nến đóng cửa phá biên; mục tiêu = chiều cao mẫu.',
        'Breakout giả là chuyện thường; đóng cửa khung lớn kèm retest giúp lọc.',
      ],
    },
  ],
  quiz: [
    {
      q: 'Nến có thân nhỏ nằm phía trên, bóng dưới dài gấp khoảng 2–3 lần thân, xuất hiện sau một nhịp giảm rõ ràng được gọi là gì và thường hàm ý gì?',
      options: [
        'Búa (hammer) — phe bán bị đẩy lùi, giá có thể đỡ ở đây',
        'Sao băng (shooting star) — phe mua bị đẩy lùi',
        'Doji — thị trường chắc chắn sẽ đảo chiều ngay lập tức',
        'Marubozu — một phe áp đảo hoàn toàn',
      ],
      answer: 0,
      explain:
        'Thân nhỏ nằm trên cùng bóng dưới dài cho thấy giá từng bị hút xuống nhưng được mua đẩy lại trước khi đóng cửa: đó là búa, ý nghĩa nhất khi xuất hiện tại vùng hỗ trợ. Nó chỉ là gợi ý — cần nến kế tiếp xác nhận.',
    },
    {
      q: 'Trên H4 của XAU/USD, EMA20 cắt lên EMA50, giá đóng cửa trên cả hai đường và EMA50 dốc lên. Cách đọc phù hợp nhất là gì?',
      options: [
        'Chắc chắn sắp đảo chiều giảm, nên bán ngay',
        'MA chỉ để trang trí biểu đồ, không mang ý nghĩa',
        'Phải chờ EMA200 cắt EMA50 rồi mới được quan tâm bất kỳ tín hiệu nào',
        'Bối cảnh nghiêng về tăng; cân nhắc mua nhịp điều chỉnh với SL theo cấu trúc hoặc ATR',
      ],
      answer: 3,
      explain:
        'Giao cắt EMA20 lên EMA50 kèm giá đứng trên cả hai và EMA50 dốc lên là bối cảnh thiên tăng. Không có tín hiệu nào "chắc chắn": luôn cần dừng lỗ và quản lý khối lượng lệnh.',
    },
    {
      q: 'Giá XAU/USD lập đỉnh 2.360 rồi 2.375 trên H4, nhưng RSI tương ứng là 72 rồi 63. Hiện tượng này gọi là gì?',
      options: [
        'Phân kỳ dương — báo hiệu tăng mạnh tiếp',
        'Phân kỳ âm — động lượng tăng đang yếu đi, cần cảnh giác',
        'Quá bán — nên mua ngay',
        'Squeeze của Bollinger Bands',
      ],
      answer: 1,
      explain:
        'Đỉnh giá cao hơn nhưng RSI thấp hơn là phân kỳ âm: cú leo mới tốn sức hơn nhưng sinh ít kết quả hơn. Đây là cảnh báo, chưa phải lệnh bán — chờ xác nhận bằng cấu trúc giá.',
    },
    {
      q: 'Bạn mua XAU/USD tại 2.320. ATR H4 đang là 8 USD và bạn đặt SL theo 1,5×ATR. Mức SL hợp lý nhất là bao nhiêu?',
      options: ['2.316', '2.328', '2.296', '2.308'],
      answer: 3,
      explain:
        '2.320 − 1,5 × 8 = 2.308. Khi biến động bình thường đã 8 USD mỗi nến, SL chỉ cách 4 USD sẽ dễ bị nhiễu quét. Sau đó vẫn kiểm tra cấu trúc: nếu đáy gần nhất thấp hơn 2.308, đặt SL xa hơn một chút xuống dưới đáy đó.',
    },
    {
      q: 'Sóng tăng XAU/USD đi từ 2.280 lên 2.360. Mức thoái lui Fibonacci 61,8% nằm ở đâu?',
      options: ['Khoảng 2.329,4', 'Khoảng 2.310,6', 'Khoảng 2.320,0', 'Khoảng 2.299,4'],
      answer: 1,
      explain:
        'Biên độ sóng 80 USD; 61,8% = 2.360 − 0,618 × 80 ≈ 2.310,6. Mức 2.329,4 là 38,2% và 2.320 là 50%. Mức Fib trùng vùng hỗ trợ cũ đáng chú ý hơn mức đứng một mình.',
    },
    {
      q: 'Nguyên tắc nền tảng của phân tích đa khung thời gian là gì?',
      options: [
        'Khung nhỏ quyết định hướng, khung lớn chỉ để tham khảo',
        'Càng xem nhiều khung càng tốt, nên theo dõi ít nhất 6 khung cùng lúc',
        'Khung lớn định hướng, khung giữa tìm vùng giá, khung nhỏ chọn điểm vào lệnh',
        'Chỉ cần một khung duy nhất, đa khung gây nhiễu và nên bỏ',
      ],
      answer: 2,
      explain:
        'Hướng lấy từ D1/H4, vùng vào từ khung giữa, điểm kích hoạt từ khung nhỏ, với tỷ lệ khung khoảng 1:4–1:6. Khi các khung mâu thuẫn, ưu tiên khung lớn hoặc đứng ngoài.',
    },
  ],
};
