// Chương 5 — Quản lý rủi ro và tâm lý
// Nội dung mang tính giáo dục, không phải khuyến nghị đầu tư.

export default {
  id: 'ch5',
  title: 'Quản lý rủi ro và tâm lý',
  summary: 'Ba trụ cột giữ tài khoản sống sót: quy tắc rủi ro 1–2% mỗi lệnh, cách tính khối lượng lệnh theo khoảng cách cắt lỗ trên XAU/USD, tỷ lệ R:R, kỳ vọng toán học (expectancy), toán học drawdown và hồi phục, nhận diện FOMO – trả thù thị trường – gồng lỗ, và thói quen viết nhật ký giao dịch.',
  lessons: [
    {
      id: 'ch5-l1',
      title: 'Quy tắc rủi ro 1–2% mỗi lệnh: bản đồ sinh tồn',
      minutes: 8,
      body: `
<p>Trước khi nói tới lợi nhuận, phải nói tới <strong>sự sống còn</strong>. Trong giao dịch, bạn thua ngay khi tài khoản về 0 — không còn lượt chơi nào nữa. Vì thế quản lý rủi ro không phải kỹ năng "nâng cao", mà là điều kiện để mọi kỹ năng khác có ý nghĩa.</p>

<h3>Quy tắc 1–2%</h3>
<p><strong>Một lệnh thua tối đa chỉ được mất 1–2% tổng số dư tài khoản</strong>. Đây là mức <em>thiệt hại</em> bạn chấp nhận khi SL bị chạm, tính cả spread và trượt giá. Ví dụ: tài khoản 10.000 USD, rủi ro 1% tức là tối đa mất <strong>100 USD</strong> mỗi lần cắt lỗ.</p>

<h3>Vì sao con số này đặc biệt?</h3>
<p>Vì nó cho phép bạn <em>thua nhiều lần liên tiếp mà vẫn sống</em>:</p>
<ul>
  <li>Rủi ro 1%/lệnh: thua 10 lệnh liên tiếp chỉ mất khoảng <strong>9,6%</strong> tài khoản.</li>
  <li>Rủi ro 5%/lệnh: thua 10 lệnh liên tiếp mất khoảng <strong>40%</strong> — phải lãi 67% mới hòa vốn.</li>
  <li>Rủi ro 20%/lệnh: thua 5 lệnh liên tiếp, tài khoản còn khoảng <strong>33%</strong>.</li>
</ul>
<p>Kể cả hệ thống tốt, chuỗi 5–10 lệnh thua liên tiếp là chuyện <em>bình thường</em>, không phải chuyện "bị nguyền". Quy tắc 1–2% chính là thiết kế cho chuyện đó: chuỗi thua xấu nhất chỉ làm bạn "mất tương đương vài bữa ăn", không quỵ tài khoản.</p>

<h3>Sai lầm phổ biến: "thua thì thôi, đừng đặt SL"</h3>
<p>Nghĩ rằng "tôi thua 100 USD thì thôi, giá sẽ quay lại" là cách biến rủi ro 1% thành rủi ro 20–50% mà không hay biết. Quy tắc chỉ có nghĩa khi <strong>kèm SL chắc chắn trước khi vào lệnh</strong>. Nếu một lệnh có thể mất hơn 2% số dư vì bất kỳ lý do nào (không SL, SL quá xa nhưng lot quá lớn, gồng lỗ), bạn đã phá quy tắc — kể cả lệnh đó cuối cùng "đỡ lỗ".</p>

<h3>Chọn 1% hay 2%?</h3>
<p>Người mới (chưa có dữ liệu 30+ lệnh): dùng <strong>1%</strong>, thậm chí 0,5% vài tháng đầu. Người có hồ sơ ổn định: nâng dần về 2%. Rủi ro cao hơn 2% không tăng kỹ năng — chỉ tăng tốc độ phá tài khoản khi hệ thống gặp giai đoạn xấu.</p>

<p><em>Cảnh báo:</em> đòn bẩy lớn không tự làm bạn mất tiền — <em>khối lượng lệnh sai so với khoảng cách SL</em> mới là thủ phạm. Đòn bẩy quyết định margin thế chấp; rủi ro quyết định bằng khoảng cách SL nhân khối lượng. Bài kế tiếp dạy cách tính khối lượng chính xác trên XAU/USD.</p>
      `,
      keyPoints: [
        'Quy tắc nền tảng: tối đa rủi ro 1–2% số dư cho mỗi lệnh, tính cả spread và trượt giá.',
        'Rủi ro 1%/lệnh cho phép thua 10 lệnh liên tiếp chỉ mất ~9,6% tài khoản — còn sống để học và sửa.',
        'Chuỗi thua 5–10 lệnh liên tiếp là bình thường với mọi hệ thống; quản lý rủi ro là thiết kế cho điều đó.',
        'Quy tắc chỉ có nghĩa khi đặt SL trước khi vào lệnh; gồng lỗ hoặc bỏ SL là phá quy tắc dù lệnh cuối cùng có "đỡ".',
        'Đòn bẩy không phải thủ phạm phá tài khoản; khối lượng lệnh sai so với khoảng cách SL mới là.',
      ],
    },
    {
      id: 'ch5-l2',
      title: 'Tính khối lượng lệnh trên XAU/USD: công thức và ví dụ số',
      minutes: 10,
      body: `
<p>Quy tắc 1–2% cho biết <strong>bạn được mất bao nhiêu</strong>; khối lượng (lot) quyết định <strong>bạn thực sự mất bao nhiêu khi SL chạm</strong>. Gộp hai điều này là kỹ năng <em>tính khối lượng theo rủi ro</em> — thứ phân biệt người giao dịch với người đánh cược.</p>

<h3>Nhắc lại quy ước XAU/USD</h3>
<p><strong>1 lot = 100 ounce vàng</strong>; giá niêm yết là USD/oz, nên giá đi 1 USD/oz thì lệnh 1 lot lãi/lỗ <strong>100 USD</strong>. Ví dụ: Buy 1 lot tại 2.650, chốt 2.655 → lãi (2.655 − 2.650) × 100 = <strong>500 USD</strong>. Lệnh 0,1 lot: mỗi 1 USD/oz tương ứng 10 USD.</p>

<h3>Công thức</h3>
<p><code>Lot = (Số dư × % rủi ro) ÷ (Khoảng cách SL theo USD/oz × 100)</code></p>
<p>Thứ tự đúng: <strong>(1)</strong> xác định điểm vào theo phân tích, <strong>(2)</strong> đặt SL theo cấu trúc giá (dưới hỗ trợ, trên kháng cự — chương 3), <strong>(3)</strong> đo khoảng cách, <strong>(4)</strong> mới tính lot. <em>Không bao giờ</em> chọn lot theo cảm giác rồi để SL "ôm theo lot".</p>

<h3>Ví dụ 1: SL hẹp 5 USD/oz</h3>
<p>Tài khoản 5.000 USD, rủi ro 1% = <strong>50 USD</strong>. Mua tại hỗ trợ 2.650, SL dưới hỗ trợ tại 2.645 → khoảng cách <strong>5 USD/oz</strong>: <code>Lot = 50 ÷ (5 × 100) = 0,10 lot</code>. Kiểm tra: 0,1 lot = 10 oz; 5 USD/oz × 10 oz = đúng 50 USD.</p>

<h3>Ví dụ 2: SL rộng 8 USD/oz</h3>
<p>Cùng tài khoản, cấu trúc giá đòi SL tại 2.642 (cách 8 USD/oz): <code>Lot = 50 ÷ (8 × 100) = 0,0625 → làm tròn xuống 0,06 lot</code>. Điểm mấu chốt: <strong>làm tròn xuống</strong> (sàn chỉ nhận bội 0,01). Chọn 0,06 lot: rủi ro 48 USD (0,96%) — an toàn. Chọn 0,07: rủi ro 56 USD (1,12%) — đã vượt ngưỡng tự đặt.</p>

<h3>Hai chi tiết thực tế</h3>
<ul>
  <li><strong>Margin:</strong> đòn bẩy 1:100 thì margin = giá × 100 × lot ÷ 100. Lot 0,10 tại 2.650 cần 265 USD (5,3% tài khoản) — dư dả. Rủi ro thật vẫn do SL quyết định, nhưng không gian đỡ đòn phụ thuộc margin đang dùng.</li>
  <li><strong>Spread và trượt giá:</strong> spread vàng thường 0,3–0,5 USD/oz giờ London/New York nhưng có thể giãn 1–3 USD/oz lúc tin mạnh; lệnh Buy khớp ở ask cao hơn bid một spread. Cách an toàn: cộng thêm ~1 USD/oz đệm trước khi chia: <code>50 ÷ (6 × 100) ≈ 0,08 lot</code>.</li>
</ul>

<p><em>Cảnh báo:</em> nếu 0,01 lot (lot tối thiểu) đã vượt 1–2% số dư (tài khoản dưới ~250–500 USD tùy mức rủi ro), tài khoản chưa đủ lớn — tín hiệu nên chờ tích lũy thêm vốn, không phải tín hiệu nên "liều".</p>
      `,
      keyPoints: [
        '1 lot XAU/USD = 100 oz; mỗi 1 USD/oz di chuyển tương ứng 100 USD cho 1 lot.',
        'Công thức: Lot = (số dư × % rủi ro) ÷ (khoảng cách SL × 100); tính lot sau cùng, sau khi đã có điểm vào và SL.',
        'Luôn làm tròn khối lượng XUỐNG bội 0,01 lot; rủi ro thực tế phải nhỏ hơn hoặc bằng ngưỡng tự đặt.',
        'Cộng thêm đệm cho spread và trượt giá (~1 USD/oz) trước khi chia để rủi ro không bị đội lên lúc khớp lệnh.',
        'Nếu 0,01 lot tối thiểu đã vượt 1–2% số dư, tài khoản chưa đủ lớn để giao dịch khối lượng đó — đó là tín hiệu chờ, không phải liều.',
      ],
    },
    {
      id: 'ch5-l3',
      title: 'Tỷ lệ R:R: lợi nhuận đến từ cấu trúc, không từ phép màu',
      minutes: 9,
      body: `
<p><strong>R là đơn vị đo rủi ro</strong>: 1R bằng đúng số tiền mất khi SL chạm. Rủi ro 50 USD mỗi lệnh thì thắng 150 USD là +3R, thua là −1R. Tỷ lệ <strong>R:R</strong> so sánh khoảng cách tới TP với khoảng cách tới SL: rủi ro 5 USD/oz, mục tiêu 15 USD/oz là R:R 1:3.</p>

<h3>Vì sao R:R quan trọng?</h3>
<p>Nó cho phép <em>thua nhiều hơn thắng mà vẫn lãi</em>. Ngưỡng hòa vốn theo tỷ lệ thắng:</p>
<ul>
  <li>R:R 1:1 → cần thắng ≥ <strong>50%</strong>.</li>
  <li>R:R 1:2 → cần thắng ≥ <strong>33,3%</strong>.</li>
  <li>R:R 1:3 → cần thắng ≥ <strong>25%</strong>.</li>
</ul>
<p>Nhưng đừng hiểu ngược: "cứ đặt TP xa 3 lần SL là tốt" là sai. Lệnh R:R 1:3 đòi giá đi đúng hướng gấp 3 lần rủi ro — xác suất tự nhiên thấp hơn. R:R tốt <strong>phải đến từ cấu trúc</strong>: TP tại kháng cự/khu vực cung–cầu thật (chương 3), SL sau hỗ trợ thật. Con số 1:2 hay 1:3 là <em>kết quả</em> của hai điểm đó, không phải thứ để "gán" vào lệnh.</p>

<h3>Bẫy ngược lại: R:R 1:3 nhưng SL quá sát</h3>
<p>Vàng biến động mạnh: hãy đọc ATR hiện tại (bài 3.8) thay vì nhớ con số cũ — cuối 2026, ATR(14) khoảng 19 USD/oz trên H1 và khoảng 40 USD/oz trên H4. SL chỉ 2–3 USD/oz nằm trong <em>tiếng ồn</em> — giá quét SL trước rồi mới đi đúng hướng, tỷ lệ thắng sụp đổ dù R:R trên giấy đẹp. Nguyên tắc: SL đặt ở nơi <em>ý tưởng bị bác bỏ</em> (hỗ trợ thủng), không phải nơi "chỉ hơi ngược tay".</p>

<h3>Giữa lệnh: không phá R:R</h3>
<p>Hai hành vi phá mọi phép tính: <strong>kéo SL xa hơn</strong> khi giá ngược (biến −1R thành −2R, −3R không có cấu trúc chống lưng), và <strong>chốt lời sớm vì sợ</strong> (biến +3R thành +0,5R). Nếu luôn không tin TP của mình, vấn đề nằm ở <em>điểm đặt TP</em> — sửa trong kế hoạch, không sửa tùy hứng giữa lệnh. Với XAU/USD, cách có cơ sở: chốt một phần tại kháng cự gần (1–2R), phần còn lại đặt tại cấu trúc xa (3R+), dịch SL về hòa vốn sau khi giá vượt 1R.</p>

<p><em>Cảnh báo:</em> R:R cao không bảo đảm lãi — hệ R:R 1:3 với tỷ lệ thắng 20% vẫn âm (ngưỡng hòa vốn 25%). R:R chỉ là một nửa cặp số; nửa còn lại là tỷ lệ thắng thực tế của bạn, thứ chỉ nhật ký (bài cuối) trả lời được.</p>
      `,
      keyPoints: [
        '1R = số tiền mất khi SL chạm; R:R = khoảng cách TP so với khoảng cách SL.',
        'Ngưỡng hòa vốn: R:R 1:1 cần thắng 50%; 1:2 cần 33,3%; 1:3 cần 25%.',
        'R:R tốt đến từ cấu trúc giá thật (TP tại kháng cự, SL sau hỗ trợ), không phải từ việc "gán" con số đẹp.',
        'SL sát hơn tiếng ồn tự nhiên của XAU/USD (đọc ATR hiện tại — bài 3.8) khiến lệnh bị quét nhiễu dù hướng đúng.',
        'Không kéo SL xa hơn và không chốt sớm thành thói quen — cả hai đều phá bài toán R:R đã tính.',
      ],
      sources: [
        { title: 'Tính từ giá XAU/USD thật của trang, từ 2013', url: '#/phan-tich' },
      ],
    },
    {
      id: 'ch5-l4',
      title: 'Kỳ vọng toán học (expectancy): con số duy nhất gói gọn hệ thống',
      minutes: 10,
      body: `
<p>Sau vài chục lệnh, bạn có hai con số: <strong>tỷ lệ thắng</strong> và <strong>kích thước trung bình thắng/thua</strong> (đo bằng R). Ghép lại là <strong>kỳ vọng (expectancy)</strong> — lợi nhuận trung bình mỗi lệnh về dài hạn:</p>

<p><code>Expectancy = (% thắng × R thắng TB) − (% thua × R thua TB)</code></p>

<h3>Ví dụ: thắng thấp nhưng R:R cao</h3>
<p>Qua 50 lệnh XAU/USD bạn thắng 40%, thắng TB +2R, thua TB −1R:</p>
<p><code>Expectancy = 0,40 × 2 − 0,60 × 1 = +0,2R mỗi lệnh</code></p>
<p>Với rủi ro 1%/lệnh, đó là trung bình +0,2% số dư mỗi lệnh <em>trước chi phí</em>. Hình dung: 100 lệnh × 0,2R ≈ +20% số dư — nhưng thực tế <strong>không đều như thế</strong>: chuỗi thua 5–7 lệnh có thể kéo tài khoản lùi sâu trước khi hệ thống gỡ lại. Con số đó là xu hướng của cả mẫu, không phải cam kết từng chặng.</p>

<h3>Bẫy "tỷ lệ thắng cao"</h3>
<p>Chiến lược kiểu "nhồi ngược tay, chốt nhỏ, không SL" thắng rất cao — và tài khoản vẫn nổ. Ví dụ: thắng 80%, mỗi lần +0,5R, nhưng thua TB −4R (một lần gồng dài nuốt sạch mười lần chốt nhỏ): <code>0,80 × 0,5 − 0,20 × 4 = −0,4R mỗi lệnh</code> — càng giao dịch càng mất, dù 8/10 lệnh "ăn được". Vàng nguy hiểm đặc biệt với kiểu này: khi tin mạnh (Fed, CPI, địa chính trị), giá có thể chạy hàng chục tới hơn 100 USD/oz không quay đầu — ngày 10/12/2026, giá giảm khoảng 150 USD ngay sau quyết định của Fed. Một lệnh gồng không SL 0,5 lot (50 oz) mất 1.500 USD chỉ với nhịp 30 USD, và tới khoảng 7.500 USD trong phiên 150 USD đó — gấp nhiều lần các khoản +25 USD đã chốt.</p>

<h3>Chi phí bào mòn kỳ vọng</h3>
<ul>
  <li><strong>Spread:</strong> thường 0,3–0,5 USD/oz; với 0,1 lot (10 oz) là 3–5 USD mỗi vòng vào–ra.</li>
  <li><strong>Swap:</strong> nắm vàng qua đêm thường trả swap âm; giữ nhiều phiên mất thêm không nhỏ.</li>
  <li><strong>Trượt giá:</strong> lúc tin mạnh, khớp lệch 0,5–2 USD/oz là bình thường.</li>
</ul>
<p>Với lệnh SL 5 USD/oz, spread 0,4 USD/oz cho trọn vòng vào–ra đã lấy đi 0,4 ÷ 5 = 8% của 1R (nếu cộng thêm hoa hồng hoặc trượt giá, chi phí thực tế còn cao hơn). Hệ biên mỏng (+0,05R) có thể thành âm hoàn toàn sau chi phí — lý do thực tế các hệ tốt nhắm expectancy ≥ +0,2R.</p>

<h3>Dùng đúng expectancy</h3>
<p>Đánh giá trên <strong>mẫu ≥ 30–50 lệnh</strong>, không phán sau 5 lệnh. Dương và ổn định: tăng khối lượng chậm rãi trong khuôn khổ 1–2%. Âm: tăng lot chỉ là tăng tốc mất tiền — sửa hệ trước. Expectancy là la bàn: nó không nói lệnh kế tiếp thắng hay thua (không ai biết), nhưng nói hệ thống của bạn có "đáng chạy" hay không.</p>

<p><em>Cảnh báo:</em> kỳ vọng tính từ quá khứ không bảo đảm tương lai; thị trường thay đổi, hệ tốt cũng có quý xấu. Không dùng con số đẹp để dồn tiền vượt mức bạn chấp nhận mất được.</p>
      `,
      keyPoints: [
        'Expectancy = (% thắng × R thắng TB) − (% thua × R thua TB); là lợi nhuận trung bình mỗi lệnh, đo bằng R.',
        'Ví dụ: thắng 40%, +2R/−1R → +0,2R mỗi lệnh — hệ thắng ít vẫn lãi nếu R:R tốt.',
        'Tỷ lệ thắng 80% vẫn có thể âm expectancy (0,8×0,5 − 0,2×4 = −0,4R): kiểu chốt nhỏ + gồng lỗ dài là bẫy kinh điển.',
        'Spread, swap, trượt giá bào mòn trực tiếp vào expectancy; hệ biên mỏng (+0,05R) thường thành âm sau chi phí.',
        'Chỉ đánh giá expectancy trên mẫu ≥ 30–50 lệnh; dương thì mới tăng khối lượng chậm rãi, âm thì sửa hệ, không tăng lot.',
      ],
    },
    {
      id: 'ch5-l5',
      title: 'Drawdown và toán học hồi phục: lỗ không đối xứng với lãi',
      minutes: 9,
      body: `
<p><strong>Drawdown</strong> là mức giảm từ đỉnh cao nhất tới đáy sau đó của tài khoản, tính bằng %: từ 10.000 USD xuống 8.500 USD là drawdown 15%. Có một sự thật toán học người mới hay bỏ qua: <strong>lỗ và lãi không đối xứng</strong>.</p>

<h3>Toán học hồi phục</h3>
<p>Số % lãi cần để hòa vốn tăng <em>nhanh hơn tuyến tính</em>:</p>
<ul>
  <li>Lỗ 10% → cần lãi <strong>11,1%</strong>.</li>
  <li>Lỗ 20% → cần lãi <strong>25%</strong>.</li>
  <li>Lỗ 30% → cần lãi <strong>42,9%</strong>.</li>
  <li>Lỗ 50% → cần lãi <strong>100%</strong>.</li>
  <li>Lỗ 70% → cần lãi <strong>233%</strong>.</li>
</ul>
<p>Ví dụ XAU/USD: tài khoản 10.000 USD lỗ 30% còn 7.000 USD — cần thêm 3.000 USD, tức <strong>42,9%</strong> của số dư hiện tại, không phải 30%. Với hệ +0,2R/lệnh: nếu rủi ro 1% tính trên số dư hiện tại (trung bình +0,2%/lệnh theo lãi kép), cần khoảng 180–190 lệnh để hồi vốn; nếu giữ R cố định 100 USD (+20 USD mỗi lệnh), cần 150 lệnh — gần nửa năm chỉ để <em>gỡ</em>, đúng lúc tinh thần tồi tệ nhất.</p>

<h3>Chuỗi thua là đầu vào</h3>
<p>Với rủi ro p% mỗi lệnh, sau n lệnh thua liên tiếp tài khoản còn <code>(1 − p)<sup>n</sup></code>:</p>
<ul>
  <li>1%/lệnh, thua 10 liên tiếp: còn ~<strong>90,4%</strong> (drawdown 9,6%).</li>
  <li>2%/lệnh, thua 10 liên tiếp: còn ~<strong>81,7%</strong> (drawdown 18,3%).</li>
  <li>5%/lệnh, thua 10 liên tiếp: còn ~<strong>59,9%</strong> (drawdown 40,1%) — cần lãi 67% để gỡ.</li>
</ul>
<p>Với hệ thắng 40%, gặp chuỗi 10 thua nào đó trong 500 lệnh là <em>hoàn toàn thực tế</em>. Người chuyên nghiệp thiết kế ngược: <strong>chọn rủi ro/lệnh sao cho chuỗi thua xấu nhất chỉ gây drawdown chấp nhận được</strong> (≤ 15–20%) — gốc rễ của quy tắc 1–2% ở bài đầu.</p>

<h3>Nghiêm cấm: "giao dịch gỡ lỗ"</h3>
<p>Phản ứng tự nhiên với drawdown là giao dịch <em>nhiều hơn, to hơn, nhanh hơn</em> — và đây là cách biến drawdown 15% thành 40%: lúc đó bạn vừa <em>mất vốn</em> (cần lãi % cao hơn để gỡ) vừa <em>mất tỉnh táo</em>. Quy tắc thiết thực:</p>
<ul>
  <li>Giới hạn drawdown trong ngày (ví dụ 3%) và trong tuần (ví dụ 6%): chạm là dừng hẳn, chỉ xem lại nhật ký.</li>
  <li>Khi trong drawdown: <strong>giảm rủi ro còn nửa</strong> (1% → 0,5%) cho tới khi tài khoản tạo đỉnh mới.</li>
  <li>Sau mỗi lệnh thua: bắt buộc nghỉ 15–30 phút trước khi xét lệnh mới.</li>
</ul>

<p><em>Cảnh báo:</em> mục tiêu giai đoạn drawdown là <em>không cho hố đào sâu thêm</em>, không phải "gỡ bằng hết trong tuần". Mọi cú nổ lớn đều đi qua một drawdown nhỏ mà chủ tài khoản cố gỡ bằng lệnh to hơn. Dừng sớm luôn rẻ hơn.</p>
      `,
      keyPoints: [
        'Drawdown = mức giảm từ đỉnh tới đáy tài khoản; lỗ và lãi không đối xứng — lỗ 50% cần lãi 100% mới gỡ.',
        'Lỗ 30% cần lãi 42,9%; với hệ +0,2R/lệnh và rủi ro 1% trên số dư hiện tại, hồi vốn cần ~180–190 lệnh (150 nếu giữ R cố định) — giá của drawdown là thời gian.',
        'Rủi ro 5%/lệnh thua 10 liên tiếp → drawdown 40%; chọn rủi ro/lệnh sao cho chuỗi thua xấu nhất chỉ gây drawdown ≤ 15–20%.',
        'Trong drawdown: hạ rủi ro còn nửa, đặt giới hạn lỗ ngày/tuần và dừng khi chạm; tuyệt đối không tăng lot để gỡ.',
        'Giao dịch gỡ lỗ là con đường chuẩn tới nổ tài khoản: vốn đang ít, tâm lý đang xấu, bài toán hồi phục đang bất lợi nhất.',
      ],
    },
    {
      id: 'ch5-l6',
      title: 'Tâm lý giao dịch: FOMO, trả thù thị trường, gồng lỗ',
      minutes: 10,
      body: `
<p>Quy tắc chỉ có hiệu lực khi bạn <em>tuân theo chúng lúc cảm xúc dâng cao</em>. Ba "kẻ giết tài khoản" sau gây phần lớn thiệt hại thực tế — thường không vì hệ thống kém, mà vì hành vi lệch khỏi hệ thống.</p>

<h3>FOMO: đuổi giá vì sợ bỏ lỡ</h3>
<p>Vàng chạy +40 USD/oz trong một phiên do tin Fed, ngân hàng trung ương mua mạnh hay địa chính trị nóng lên. Biểu đồ leo dốc, bạn bấm Buy <em>ở đỉnh nến</em> — không kế hoạch, SL đặt đại theo lot. Kết quả kinh điển: giá điều chỉnh 10–15 USD, bạn SL ở đỉnh, rồi giá mới đi tiếp — đúng hướng <em>từ đầu</em> nhưng sai điểm vào. Ba cách chống:</p>
<ul>
  <li><strong>Chỉ vào lệnh theo kế hoạch viết trước</strong> (vùng giá, điều kiện, SL, TP). Không kế hoạch = không lệnh.</li>
  <li><strong>Thị trường mở mỗi ngày.</strong> Bỏ lỡ một cú chạy không làm bạn nghèo; đuổi đỉnh làm.</li>
  <li>Với tin mạnh: chờ sau cú giãn spread, vào theo cấu trúc hình thành sau đó — hoặc không vào.</li>
</ul>

<h3>Trả thù thị trường (revenge trading)</h3>
<p>Vừa thua, bạn "bức xúc", vào ngay lệnh kế tiếp <em>to hơn</em> để "lấy lại" — ngược hệ thống, không qua checklist. Chuỗi điển hình: thua −1R → đánh đôi −2R → đánh gấp bốn −4R, trong khi hệ thống chỉ có expectancy +0,2R. Sau khi thua, <strong>não ở trạng thái đòi nợ, không ở trạng thái phân tích</strong> — bạn đang đánh cược để trị cảm xúc, không còn thực thi hệ thống. Biện pháp cứng hóa:</p>
<ul>
  <li>Sau 2 lệnh thua liên tiếp trong ngày → <strong>ngừng tới phiên sau</strong> (quy tắc "2 thua = tắt máy").</li>
  <li>Sau mỗi thua: nghỉ, ghi nhật ký <em>trước khi</em> được xét lệnh mới.</li>
  <li>Lot kế tiếp luôn tính bằng công thức bài 2 — không bao giờ tăng vì lý do "gỡ".</li>
</ul>

<h3>Gồng lỗ: từ chối thừa nhận sai</h3>
<p>Kẻ nguy hiểm nhất vì <em>nghe có vẻ hợp lý</em>: "chỉ cần đỡ tay là về hòa vốn". Cơ chế: giá ngược → kéo SL xa hơn hoặc xóa hẳn → giá đi xa hơn → nhồi thêm lệnh cùng hướng "cho đỡ giá vốn" → thành lệnh khổng lồ không SL. Với XAU/USD, kết thúc bằng gap phiên mở chạy qua điểm SL cũ, hoặc tin mạnh đẩy giá hàng chục tới hơn 100 USD/oz (như phiên sau quyết định của Fed ngày 10/12/2026, giá giảm khoảng 150 USD) — margin call nuốt tài khoản trong một nến. Sự thật khó nghe: <strong>SL bị chạm là chi phí kinh doanh, không phải thất bại</strong>; gồng lỗ là rủi ro không giới hạn ngụy trang thành "kiên nhẫn".</p>

<h3>Cái gốc</h3>
<p>Nghiên cứu hành vi cho thấy <em>đau của mất mát mạnh gấp khoảng hai lần niềm vui của cùng mức được</em>. Vì thế con người tự động chốt sớm và gồng lỗ — <em>bản năng ngược với nguyên tắc tốt</em>: cắt lỗ sớm, để lãi chạy. Không xóa được bản năng; chỉ có thể <strong>thiết kế cho nó không có chỗ hành động</strong>: SL gắn trên hệ thống, khối lượng nhỏ đủ để tâm trí tỉnh, nhật ký bắt buộc để mọi cảm xúc để lại dấu vết.</p>

<p><em>Cảnh báo:</em> mệt, vừa cãi nhau, hoặc căng thẳng tiền bạc khiến cả ba lỗi trên dễ xuất hiện hơn nhiều. Nếu đời tư đang rối, lệnh tốt nhất là <em>không có lệnh</em>.</p>
      `,
      keyPoints: [
        'FOMO: chỉ vào lệnh theo kế hoạch viết trước; thị trường mở mỗi ngày — bỏ lỡ không làm nghèo, đuổi đỉnh mới làm.',
        'Trả thù thị trường: sau 2 lệnh thua liên tiếp thì ngừng tới phiên sau; lot kế tiếp luôn tính bằng công thức, không bao giờ tăng để gỡ.',
        'Gồng lỗ là rủi ro không giới hạn ngụy trang thành kiên nhẫn; SL bị chạm là chi phí kinh doanh, không phải thất bại.',
        'Não người ghét mất gấp ~2 lần thích được — bản năng sinh ra chốt sớm + gồng lỗ; đối phó bằng thiết kế (SL tự động, lot nhỏ), không bằng ý chí.',
        'Trạng thái cá nhân (mệt, giận, căng thẳng tiền bạc) là điều kiện rủi ro; lúc đó quyết định an toàn nhất là không giao dịch.',
      ],
    },
    {
      id: 'ch5-l7',
      title: 'Nhật ký giao dịch: vòng lặp cải tiến của người chuyên nghiệp',
      minutes: 9,
      body: `
<p>Không có dữ liệu thì không có cải tiến. <strong>Nhật ký giao dịch</strong> biến hàng chục lệnh rời rạc thành hiểu biết về chính bạn: làm tốt gì, lỗi nào lặp lại, cảm xúc xuất hiện ở đâu. Người giao dịch 3 năm không nhật ký thường ít tiến bộ hơn người 1 năm có nhật ký kỹ.</p>

<h3>Ghi gì mỗi lệnh?</h3>
<ul>
  <li><strong>Số liệu:</strong> ngày/giờ, hướng, khung thời gian, giá vào, SL, TP, lot, giá đóng, kết quả bằng USD và bằng <strong>R</strong> (−1R, +2,4R...).</li>
  <li><strong>Lý do vào lệnh:</strong> một hai câu theo quy tắc: "Vì giá test lại kháng cự H4 2.672 và RSI H1 quay đầu giảm". Không viết được lý do theo quy tắc nào → ngay lập tức là lệnh cảm xúc.</li>
  <li><strong>Cảm xúc:</strong> trước – trong – sau lệnh, vài từ: "lo, vội", "bình tĩnh", "hụt hơi vì chốt sớm".</li>
  <li><strong>Ảnh chụp biểu đồ</strong> tại thời điểm vào (và nếu được, tại thời điểm đóng).</li>
  <li><strong>Tuân thủ:</strong> lệnh có đúng kế hoạch không (có/không) — cột quan trọng nhất.</li>
</ul>

<h3>Đánh giá theo tuần, không theo từng lệnh</h3>
<p>Cuối tuần cộng dồn và trả lời bốn câu:</p>
<ul>
  <li>Tỷ lệ thắng và R trung bình → tính expectancy (bài 4) trên mẫu.</li>
  <li>Lỗi gì lặp lại? (kéo SL, vào FOMO, chốt sớm, lot sai công thức...)</li>
  <li>Nhóm lệnh <em>đúng kế hoạch</em> cho kết quả thế nào so với nhóm <em>lệch kế hoạch</em>?</li>
  <li>Tuần sau đổi <strong>một</strong> điều gì? (chỉ một — sửa mười thứ cùng lúc là không sửa gì)</li>
</ul>
<p>Ví dụ số liệu thực tế: 20 lệnh đúng kế hoạch cho expectancy +0,3R, còn 12 lệnh lệch kế hoạch cho −0,9R. Nghĩa là hệ thống có thể đang tốt, <em>việc tuân thủ mới là vấn đề</em> — bài toán đổi từ "tìm chiến lược hay hơn" sang "siết kỷ luật", thứ giải được bằng quy tắc 2 thua = nghỉ, checklist vào lệnh, khối lượng nhỏ hơn.</p>

<h3>Cỡ mẫu</h3>
<p>Không kết luận gì từ 5 lệnh: biến thiên ngẫu nhiên quá lớn. Đánh giá trên <strong>mẫu ≥ 30 lệnh</strong>, và chỉ đổi một biến mỗi lần — nếu đổi hệ thống và đổi tâm lý cùng lúc, bạn không biết cái gì tạo ra kết quả mới.</p>

<h3>Nối sang chương 6</h3>
<p>Kế hoạch giao dịch (chương 6) thực chất là <em>bản chuẩn hóa của những lệnh tốt nhất trong nhật ký</em> — cùng vùng vào, cùng kiểu SL/TP, cùng khung giờ. Không nhật ký thì kế hoạch chỉ là lý thuyết. Trang "Theo dõi" của website này có sẵn bảng nhật ký với thống kê tỷ lệ thắng, R trung bình, expectancy và drawdown lớn nhất — hãy dùng nó làm công cụ luyện tập chính thức.</p>

<p><em>Lưu ý:</em> mọi số liệu trong bài là ví dụ minh họa; kết quả quá khứ không bảo đảm tương lai; nội dung mang tính giáo dục, không phải khuyến nghị đầu tư.</p>
      `,
      keyPoints: [
        'Mỗi lệnh ghi đủ để tái lập: số liệu (giá vào/SL/TP/lot/R), lý do theo quy tắc, cảm xúc, ảnh biểu đồ, và cột "có đúng kế hoạch không".',
        'Lệnh không viết được lý do theo quy tắc = lệnh cảm xúc; cột tuân thủ là cột quan trọng nhất trong nhật ký.',
        'Đánh giá theo tuần trên mẫu ≥ 30 lệnh; so sánh kết quả nhóm "đúng kế hoạch" với nhóm "lệch kế hoạch" để biết bài toán nằm ở hệ hay ở kỷ luật.',
        'Mỗi tuần chỉ sửa một lỗi; đổi nhiều biến cùng lúc thì không biết cái gì tạo ra kết quả.',
        'Kế hoạch giao dịch (chương 6) chính là bản chuẩn hóa của các lệnh tốt nhất trong nhật ký; không nhật ký thì kế hoạch chỉ là lý thuyết.',
      ],
    },
  ],
  quiz: [
    {
      q: 'Tài khoản 10.000 USD, bạn tuân theo quy tắc rủi ro 1% mỗi lệnh. Mua XAU/USD tại 2.650 với SL tại 2.645 (cách 5 USD/oz). Khối lượng lệnh tối đa là bao nhiêu?',
      options: [
        '0,20 lot (SL chạm thì mất đúng 100 USD = 1%)',
        '0,50 lot (SL chạm thì mất 250 USD)',
        '1,00 lot vì đòn bẩy 1:100 cho phép',
        '2,00 lot vì giá vàng "đang có xu hướng rõ"',
      ],
      answer: 0,
      explain: 'Lot = (số dư × % rủi ro) ÷ (khoảng cách SL × 100) = (10.000 × 1%) ÷ (5 × 100) = 100 ÷ 500 = 0,20 lot. Kiểm tra: 0,2 lot = 20 oz, SL cách 5 USD/oz → mất 5 × 20 = 100 USD, đúng 1%. Đòn bẩy chỉ quyết định margin, không quyết định rủi ro — khoảng cách SL và khối lượng mới quyết định.',
    },
    {
      q: 'Một hệ thống giao dịch với tỷ lệ R:R cố định 1:3. Tỷ lệ thắng tối thiểu để hệ thống hòa vốn (chưa tính chi phí) là bao nhiêu?',
      options: [
        '33,3%',
        '50%',
        '25%',
        '75%',
      ],
      answer: 2,
      explain: 'Với R:R 1:3, mỗi lệnh thua mất 1R, mỗi lệnh thắng nhận 3R. Gọi p là tỷ lệ thắng: p × 3 − (1 − p) × 1 = 0 → 4p = 1 → p = 25%. R:R 1:2 cần 33,3%, R:R 1:1 cần 50%. Lưu ý đây chỉ là ngưỡng hòa vốn — muốn có kỳ vọng dương sau spread, swap, trượt giá thì tỷ lệ thắng thực tế phải cao hơn ngưỡng này.',
    },
    {
      q: 'Hệ thống có tỷ lệ thắng 40%, thắng trung bình +2R, thua trung bình −1R. Kỳ vọng (expectancy) mỗi lệnh là bao nhiêu?',
      options: [
        '−0,2R mỗi lệnh',
        '+0,2R mỗi lệnh',
        '+0,8R mỗi lệnh',
        '+0,4R mỗi lệnh',
      ],
      answer: 1,
      explain: 'Expectancy = (% thắng × R thắng TB) − (% thua × R thua TB) = 0,40 × 2 − 0,60 × 1 = 0,8 − 0,6 = +0,2R. Ví dụ này cho thấy hệ thắng chỉ 40% vẫn lãi về dài hạn nhờ R:R tốt. Ngược lại, một hệ thắng 80% nhưng thua −4R khi gồng lỗ có expectancy = 0,8 × 0,5 − 0,2 × 4 = −0,4R: càng giao dịch càng mất.',
    },
    {
      q: 'Tài khoản vừa giảm 50% (từ 10.000 USD còn 5.000 USD). Cần lãi bao nhiêu % (tính trên số dư hiện tại 5.000 USD) để về hòa vốn?',
      options: [
        '50%',
        '75%',
        '150%',
        '100%',
      ],
      answer: 3,
      explain: 'Cần tăng từ 5.000 về 10.000, tức thêm 5.000 USD trên gốc 5.000 USD = 100%. Toán học hồi phục bất đối xứng: lỗ 30% cần lãi 42,9%, lỗ 50% cần 100%, lỗ 70% cần 233%. Đây là lý do then chốt của quy tắc rủi ro 1–2%/lệnh: giữ drawdown nông thì đường hồi phục ngắn và khả thi.',
    },
    {
      q: 'Bạn vừa thua 2 lệnh liên tiếp trong phiên và đang thấy "bức xúc muốn gỡ lại". Hành động nào đúng với nguyên tắc quản lý tâm lý?',
      options: [
        'Vào ngay lệnh kế tiếp với khối lượng gấp đôi để gỡ cho bằng',
        'Vào ngay lệnh ngược hướng với lệnh vừa thua vì "giá đã đi xa quá"',
        'Ngừng giao dịch tới phiên sau, ghi nhật ký 2 lệnh thua, rồi mới xét lệnh kế tiếp theo công thức khối lượng như thường lệ',
        'Xóa SL của lệnh đang lỗ và chờ giá quay đầu về hòa vốn',
      ],
      answer: 2,
      explain: 'Sau 2 lệnh thua liên tiếp, não ở trạng thái "đòi nợ" chứ không ở trạng thái phân tích — đây là lúc tỷ lệ lỗi (trả thù thị trường, gồng lỗ) cao nhất. Quy tắc kỷ luật: 2 thua = nghỉ tới phiên sau; lot kế tiếp luôn tính bằng công thức rủi ro, không bao giờ tăng để gỡ; gồng lỗ và xóa SL là biến rủi ro 1% thành rủi ro không giới hạn.',
    },
    {
      q: 'Nhật ký giao dịch của bạn cho thấy: 20 lệnh ĐÚNG kế hoạch có expectancy +0,3R, nhưng 12 lệnh LỆCH kế hoạch có expectancy −0,9R. Kết luận đúng nhất là gì?',
      options: [
        'Hệ thống hoàn toàn vô dụng, phải vứt bỏ và tìm chiến lược mới ngay',
        'Hệ thống có thể đang tốt; vấn đề chính là kỷ luật tuân thủ — cần siết quy tắc (checklist vào lệnh, 2 thua = nghỉ) hơn là đổi chiến lược',
        'Cần tăng khối lượng lên gấp đôi để phần lãi của lệnh đúng kế hoạch bù nhanh hơn',
        'Chỉ cần giao dịch nhiều lệnh lệch kế hoạch hơn để trung bình lại về 0',
      ],
      answer: 1,
      explain: 'Khi nhóm lệnh tuân thủ có kỳ vọng dương và nhóm lệnh cảm xúc có kỳ vọng âm sâu hơn, bài toán nằm ở hành vi, không ở chiến lược. Giải pháp là cứng hóa kỷ luật: checklist vào lệnh, quy tắc 2 thua = nghỉ, khối lượng nhỏ đủ tỉnh táo. Tăng khối lượng khi đang vi phạm kỷ luật chỉ phóng đại cả phần lẫn lỗ — và phần lỗ lệch kế hoạch đang lớn hơn phần lãi tuân thủ.',
    },
  ],
};
