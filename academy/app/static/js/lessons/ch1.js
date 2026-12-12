// Chương 1 — Nền tảng về vàng
// Nội dung mang tính giáo dục, không phải khuyến nghị đầu tư.

export default {
  id: 'ch1',
  title: 'Nền tảng về vàng',
  summary: 'Vàng là gì, vì sao có giá trị, lịch sử bản vị vàng, cách đọc giá XAU/USD và quy đổi ounce troy – lượng – chỉ – gram, các kênh đầu tư phổ biến tại Việt Nam, chênh lệch giá SJC – thế giới, cùng vai trò trú ẩn và chống lạm phát (kèm giới hạn).',
  lessons: [
    {
      id: 'ch1-l1',
      title: 'Vàng là gì và vì sao có giá trị?',
      minutes: 8,
      body: `
<p>Trước khi học đọc biểu đồ hay đặt lệnh, hãy trả lời câu hỏi gốc: <strong>vàng là gì và vì sao đáng giá?</strong> Hiểu đúng giúp bạn không bị cuốn theo lời đồn.</p>

<h3>Vàng là gì?</h3>
<p>Vàng (Au) là <strong>kim loại quý</strong>: hiếm, không gỉ sét, gần như không phản ứng với hóa chất. Toàn bộ vàng từng khai thác ước tính xếp vừa một khối lập phương khoảng 22–23 mét mỗi cạnh — rất nhỏ so với khối lượng tiền tệ toàn cầu. Độ hiếm không thể "in thêm" như tiền giấy; đó là nền tảng của giá trị.</p>

<h3>Vì sao vàng có giá trị?</h3>
<ul>
  <li><strong>Hiếm thật:</strong> thế giới khai thác thêm khoảng 3.600–3.700 tấn mỗi năm (2025: khoảng 3.672 tấn), tăng rất chậm so với lượng đã có.</li>
  <li><strong>Bền vĩnh cửu:</strong> vàng không hỏng, không hết hạn; trang sức thời Ai Cập cổ đại ngày nay vẫn nguyên là vàng.</li>
  <li><strong>Được chấp nhận toàn cầu:</strong> ngân hàng trung ương, quỹ đầu tư và người dân nhiều nước cùng định giá theo trọng lượng và độ tinh khiết.</li>
  <li><strong>Có nhu cầu thực:</strong> trang sức, công nghệ (điện tử) và dự trữ ngân hàng trung ương.</li>
</ul>

<h3>Vàng từng là tiền</h3>
<p>Tiền giấy phụ thuộc niềm tin vào chính phủ; khi in quá nhiều tiền, mỗi tờ mua được ít hàng hơn (lạm phát), còn vàng vẫn là vàng. Ví dụ: năm 1971, 35 USD đổi được 1 ounce vàng theo giá cố định; nay 1 ounce giao dịch trong vùng hàng nghìn USD, còn 35 USD vẫn chỉ là 35 USD.</p>

<h3>Nhưng vàng không sinh dòng tiền</h3>
<p>Điểm người mới hay bỏ qua: vàng <em>không trả lãi, không cổ tức</em>; có lãi chỉ khi giá bán cao hơn giá mua (trừ phí). So sánh: tiết kiệm có lãi, cổ phiếu có cổ tức. Vì vậy khi <strong>lãi suất thực</strong> (lãi suất trừ lạm phát) cao, chi phí cơ hội của vàng tăng — động lực giá quan trọng.</p>

<h3>Cách giá vàng được báo</h3>
<p>Giá thế giới báo theo <code>USD/oz</code>. Giả sử <code>XAU/USD = 2.650</code>: 1 ounce troy (~31,1 gram) giá 2.650 USD; từ đó quy đổi ra gram, chỉ, lượng (bài 3).</p>

<p><em>Lưu ý:</em> các con số chỉ để minh họa, không phải dự báo; giá vàng lên xuống theo cung cầu, lãi suất, đồng USD và tâm lý thị trường.</p>
      `,
      keyPoints: [
        'Vàng có giá trị vì hiếm thật, bền vĩnh cửu, được chấp nhận toàn cầu và không thể "in thêm".',
        'Vàng không sinh dòng tiền: không lãi, không cổ tức; lãi/lỗ chỉ đến từ chênh lệch giá mua – bán.',
        'Giá vàng thế giới báo theo USD/oz (XAU/USD); từ đó quy đổi ra gram, chỉ, lượng.',
        'Khi lãi suất thực cao, chi phí cơ hội của việc giữ vàng tăng — đây là động lực giá quan trọng.',
      ],
      sources: [
        { title: 'Hội đồng Vàng Thế giới – lượng vàng trên mặt đất', url: 'https://www.gold.org/goldhub/data/how-much-gold' },
      ],
    },
    {
      id: 'ch1-l2',
      title: 'Lịch sử vàng: từ bản vị vàng đến thời giá tự do',
      minutes: 9,
      body: `
<p>Vàng từng <strong>là tiền</strong>, rồi bị tách khỏi tiền, nay lại được ngân hàng trung ương tích trữ — lịch sử này giải thích phản ứng của thị trường với vàng hôm nay.</p>

<h3>Vàng làm tiền (từ thời cổ đại đến thế kỷ 19)</h3>
<p>Từ cổ đại vàng đã làm vật trao đổi. Đến thế kỷ 19, các nước mạnh nhất (Anh dẫn đầu) áp dụng <strong>bản vị vàng</strong>: mỗi đồng tiền cam kết đổi ra lượng vàng cố định (1 bảng Anh ~7,3 gram). Tỷ giá ổn định, thương mại dễ dàng — nhưng <em>lượng tiền phụ thuộc lượng vàng</em>: khủng hoảng thì chính phủ không nới được tiền, và chiến tranh thế giới buộc các nước bỏ neo.</p>

<h3>Bretton Woods 1944 và cú sốc Nixon 1971</h3>
<p>Năm 1944, <strong>Bretton Woods</strong> dựng "bản vị vàng nửa vời": USD neo vàng ở <strong>35 USD/ounce</strong>, các đồng khác neo vào USD, Mỹ hứa đổi USD lấy vàng cho ngân hàng trung ương nước ngoài. Khi Mỹ in quá nhiều USD mà vàng dự trữ không đủ, năm 1971 Nixon <strong>ngừng đổi USD lấy vàng</strong> — giá vàng <em>thả nổi</em>. Thập niên 1970, lạm phát cao khiến vàng tăng từ 35 lên ~850 USD/oz đầu 1980 — hơn 20 lần trong chưa đầy 10 năm.</p>

<h3>Các mốc đáng nhớ thời giá tự do</h3>
<ul>
  <li><strong>1980–2000:</strong> lãi suất thực cao, vàng đi ngang rồi giảm, đáy khoảng 253 USD/oz (1999).</li>
  <li><strong>2001–2011:</strong> USD yếu, khủng hoảng 2008 — vàng lên ~1.900 USD/oz (2011).</li>
  <li><strong>2011–2015:</strong> Fed rút stimulus — vàng về ~1.050 USD/oz.</li>
  <li><strong>2020:</strong> dịch COVID-19, lãi suất về 0 — vàng lần đầu vượt <strong>2.000 USD/oz</strong>.</li>
  <li><strong>2022 đến nay:</strong> ngân hàng trung ương mua trên 1.000 tấn mỗi năm trong giai đoạn 2022–2024. Giá vàng lập đỉnh gần 5.600 USD/oz cuối tháng 1/2026, rồi giảm mạnh, có lúc dưới 3.430 USD (tháng 11/2026), khi lạm phát quay lại và Fed tăng lãi suất trở lại từ tháng 9/2026.</li>
</ul>

<h3>Ngày nay: vàng trong hệ thống không bản vị</h3>
<p>Tiền hiện đại là <strong>tiền pháp định</strong>: giá trị dựa trên niềm tin vào chính phủ, không đổi ra vàng được. Vàng trở thành tài sản <em>dự trữ</em> của ngân hàng trung ương (Mỹ giữ ~8.100 tấn), công cụ <em>phòng thủ</em> của quỹ đầu tư, kênh <em>bảo toàn tài sản</em> của người dân.</p>

<p><em>Cảnh báo:</em> ai mua ở đỉnh 1980 phải chờ ~28 năm mới hồi vốn theo giá danh nghĩa; vàng có chu kỳ tăng dài lẫn giai đoạn đi ngang cả thập kỷ — không phải "luôn thắng".</p>
      `,
      keyPoints: [
        'Bản vị vàng: tiền được cam kết đổi ra vàng theo tỷ lệ cố định; sụp đổ vì cản trở chính sách tiền tệ.',
        'Bretton Woods 1944 neo USD vào vàng ở 35 USD/oz; 1971 Nixon chấm dứt, giá vàng thả nổi.',
        'Các mốc: đỉnh ~850 USD/oz (1980), đáy ~253 (1999), đỉnh ~1.900 (2011), vượt 2.000 lần đầu (2020), đỉnh gần 5.600 (1/2026) rồi giảm mạnh.',
        'Ngày nay vàng là tài sản dự trữ và phòng thủ, không còn là tiền tệ chính thức.',
      ],
      sources: [
        { title: 'Hệ thống Bretton Woods (1944)', url: 'https://www.federalreservehistory.org/essays/bretton-woods-created' },
        { title: 'Chấm dứt đổi USD lấy vàng (1971)', url: 'https://www.federalreservehistory.org/essays/gold-convertibility-ends' },
      ],
    },
    {
      id: 'ch1-l3',
      title: 'Giá spot XAU/USD và các đơn vị: ounce troy, gram, chỉ, lượng',
      minutes: 10,
      body: `
<p>Bài này dạy bạn đọc giá vàng và quy đổi giữa các đơn vị — kỹ năng bắt buộc, vì nhầm một đơn vị là nhầm cả tài khoản.</p>

<h3>Giá spot là gì? XAU/USD nghĩa là gì?</h3>
<p><strong>Giá giao ngay (spot)</strong> là giá mua/bán ngay trên thị trường quốc tế, sinh ra từ giao dịch OTC (giao dịch thỏa thuận trực tiếp ngoài sàn tập trung; London, New York là trung tâm). Vàng có mã <code>XAU</code> theo ISO 4217. Vậy <code>XAU/USD = 2.650</code> đọc là: <em>1 ounce troy vàng giao ngay đổi được 2.650 USD</em>.</p>

<h3>Ounce troy — đơn vị "chuẩn thế giới"</h3>
<ul>
  <li>1 <strong>ounce troy</strong> = <strong>31,1035 gram</strong> (kim loại quý) — đừng nhầm với ounce thường = 28,35 gram.</li>
</ul>
<p>Trong khóa học, "oz" luôn là ounce troy; nhớ gần đúng 31,1 gram.</p>

<h3>Các đơn vị tại Việt Nam</h3>
<p>Việt Nam dùng hệ đơn vị truyền thống phổ biến trong mua bán vàng vật chất (quy đổi theo chuẩn đo lường hệ SI là gram):</p>
<ul>
  <li>1 <strong>lượng</strong> (cây) = 37,5 gram = 10 chỉ</li>
  <li>1 <strong>chỉ</strong> = 1/10 lượng = 3,75 gram</li>
  <li>1 <strong>phân</strong> = 1/10 chỉ = 0,375 gram</li>
</ul>

<h3>Bài tập quy đổi (làm theo từng bước)</h3>
<p>Giả sử <code>XAU/USD = 2.650</code>, <code>tỷ giá USD/VND = 25.400</code>:</p>
<ul>
  <li><strong>Bước 1 — giá mỗi gram USD:</strong> 2.650 ÷ 31,1035 ≈ <strong>85,20 USD/gram</strong>.</li>
  <li><strong>Bước 2 — giá mỗi gram VND:</strong> 85,20 × 25.400 ≈ <strong>2.164.000 đồng/gram</strong>.</li>
  <li><strong>Bước 3 — giá mỗi chỉ:</strong> 2.164.000 × 3,75 ≈ <strong>8,12 triệu đồng/chỉ</strong>.</li>
  <li><strong>Bước 4 — giá mỗi lượng:</strong> 2.164.000 × 37,5 ≈ <strong>81,15 triệu đồng/lượng</strong>.</li>
</ul>
<p>Đây là giá vàng <em>quốc tế quy đổi</em> — chưa gồm thuế, phí nhập khẩu, chênh lệch cung cầu nội địa (xem bài về chênh lệch giá SJC).</p>

<h3>Bid/ask và spread trên sàn quốc tế</h3>
<p>Trên sàn có hai giá: <strong>bid</strong> (hệ thống mua lại của bạn) và <strong>ask</strong> (bạn mua vào); khoảng cách là <strong>spread</strong>. Ví dụ <code>2.649,80 / 2.650,20</code> → spread 0,40 USD. Mua 1 lot (100 oz) rồi đóng ngay mất ~40 USD dù giá không đổi. Spread giãn mạnh khi tin quan trọng công bố hoặc phiên đóng/mở.</p>

<h3>Spot khác gì giá tương lai?</h3>
<p>Giá hợp đồng tương lai COMEX thường cao hơn spot một phần <strong>contango</strong> (chi phí lãi vay, lưu kho): khi lãi suất thấp hoặc hợp đồng sắp đáo hạn, chênh lệch chỉ vài USD/oz; nhưng ở mặt bằng giá và lãi suất 2025–2026, chênh lệch có thể lên tới 20–50 USD/oz. Khan hàng giao ngay thì chênh lệch có thể đảo chiều (backwardation).</p>

<p><em>Lưu ý:</em> các con số chỉ để luyện tính; khi giao dịch thật, hãy lấy giá và tỷ giá cập nhật tại thời điểm đó.</p>
      `,
      keyPoints: [
        'XAU/USD = giá 1 ounce troy vàng giao ngay bằng USD; spot là giá mua/bán ngay.',
        '1 ounce troy = 31,1035 gram (khác ounce thường 28,35 g); 1 lượng = 37,5 g = 10 chỉ; 1 chỉ = 3,75 g.',
        'Công thức: giá/gram = XAU/USD ÷ 31,1035; nhân 3,75 ra giá/chỉ, nhân 37,5 ra giá/lượng (nhân tỷ giá để ra VND).',
        'Bid/ask tạo spread — chi phí mỗi lệnh; hợp đồng tương lai thường cao hơn spot một phần contango.',
      ],
    },
    {
      id: 'ch1-l4',
      title: 'Các kênh đầu tư vàng: vật chất, CFD, tương lai, ETF, cổ phiếu mỏ',
      minutes: 11,
      body: `
<p>Cùng là "đầu tư vàng" nhưng mỗi kênh có bản chất, chi phí, rủi ro khác nhau; chọn sai là lỗi đắt giá của người mới.</p>

<h3>1. Vàng vật chất tại Việt Nam</h3>
<ul>
  <li><strong>Vàng miếng SJC (99,99%):</strong> phổ biến để trữ giá trị, mua bán qua ngân hàng/công ty được cấp phép; giá mua – bán thường chênh khoảng 1,5–4,5 triệu đồng/lượng tùy nơi và giai đoạn.</li>
  <li><strong>Nhẫn trơn 24K:</strong> giá thường bằng hoặc thấp hơn vàng miếng, nhưng chênh mua – bán có nơi lớn hơn cả vàng miếng, nên phải so từng thương hiệu — tiện tích lũy dần.</li>
  <li><strong>Trang sức:</strong> bán bị trừ <strong>thâm hụt</strong> (phí chế tác, thường 5–20%) — không phải kênh đầu tư.</li>
  <li><strong>Cất giữ:</strong> tủ sắt, két ngân hàng; mất trộm là "chi phí ẩn".</li>
</ul>

<h3>2. Phái sinh: CFD và tương lai COMEX</h3>
<ul>
  <li><strong>CFD XAU/USD:</strong> không sở hữu vàng, chỉ đánh chênh lệch giá với sàn môi giới; đòn bẩy cao (thường 1:100+), có phí swap qua đêm. Ví dụ với đòn bẩy 1:100: Buy 0,1 lot (10 oz) ở 2.650 (giá trị hợp đồng 26.500 USD, ký quỹ 265 USD), đóng 2.655 → lãi 50 USD (~18,9% trên ký quỹ) — <em>lỗ cũng nhân đúng vậy</em>. Cơ quan quản lý chứng khoán châu Âu (ESMA) thống kê 74–89% tài khoản CFD bán lẻ bị lỗ.</li>
  <li><strong>Tương lai COMEX (mã GC):</strong> 1 hợp đồng = <strong>100 oz</strong>, thanh khoản cao nhất, giá chuẩn; yêu cầu ký quỹ margin — cho người có kinh nghiệm, không phải "trữ vàng".</li>
</ul>

<h3>3. ETF vàng</h3>
<p>ETF (GLD, IAU) nắm vàng trong kho, mỗi chứng chỉ GLD ứng với gần 1/10 oz và tỉ lệ này giảm dần theo phí quản lý; mua bán như cổ phiếu, phí các quỹ lớn khoảng 0,1–0,4%/năm, không lo cất giữ; cần kênh chứng khoán quốc tế.</p>

<h3>4. Cổ phiếu mỏ</h3>
<p>Cổ phiếu mỏ (Newmont, Barrick…) là <em>đòn bẩy tự nhiên</em>: chi phí khai thác gần cố định nên giá vàng tăng thì lợi nhuận tăng nhanh hơn — biến động mạnh hơn vàng; bù lại chịu rủi ro doanh nghiệp. Đây là <strong>cổ phiếu, không phải vàng</strong>.</p>

<table>
  <tr><th>Kênh</th><th>Sở hữu vàng?</th><th>Ưu điểm</th><th>Rủi ro chính</th></tr>
  <tr><td>Vàng miếng/nhẫn</td><td>Có</td><td>Trữ dài hạn, không phụ thuộc sàn</td><td>Chênh giá, mất trộm, khó bán gấp</td></tr>
  <tr><td>CFD</td><td>Không</td><td>Vốn nhỏ, hai chiều, đặt SL dễ</td><td>Đòn bẩy, swap, rủi ro sàn</td></tr>
  <tr><td>Tương lai COMEX</td><td>Hợp đồng</td><td>Thanh khoản cao, giá chuẩn</td><td>Margin call, biến động lớn</td></tr>
  <tr><td>ETF (GLD, IAU)</td><td>Gián tiếp</td><td>Tiện, phí thấp</td><td>Cần kênh quốc tế, phí quản lý</td></tr>
  <tr><td>Cổ phiếu mỏ</td><td>Không</td><td>Tăng mạnh khi vàng tăng</td><td>Rủi ro doanh nghiệp, biến động gấp 2–3 lần</td></tr>
</table>

<p><em>Cảnh báo:</em> chọn đơn vị có phép, uy tín; tránh "vàng ảo" giá rẻ bất thường — thường là lừa đảo. Tại Việt Nam, hiện chỉ cho phép mua bán vàng vật chất qua tổ chức được Ngân hàng Nhà nước cấp phép; các sàn vàng tài khoản/CFD XAU/USD chưa được pháp luật Việt Nam cấp phép, tiềm ẩn rủi ro pháp lý và rủi ro đối tác; các kênh quốc tế (ETF, COMEX) cần thực hiện qua kênh đầu tư nước ngoài hợp pháp theo quy định quản lý ngoại hối.</p>
      `,
      keyPoints: [
        'Vàng miếng SJC và nhẫn trơn là kênh trữ giá trị vật chất; trang sức bị trừ thâm hụt, không phải kênh đầu tư.',
        'CFD và tương lai COMEX là phái sinh: dùng đòn bẩy, hai chiều, có spread/swap/margin — rủi ro lớn, không phải trữ vàng.',
        'ETF vàng (GLD ~1/10 oz/chứng chỉ) mua bán như cổ phiếu, phí ~0,1–0,4%/năm, cần kênh chứng khoán quốc tế.',
        'Cổ phiếu mỏ biến động mạnh hơn vàng vì đòn bẩy tự nhiên trên biên lợi nhuận, nhưng kèm rủi ro doanh nghiệp.',
      ],
      sources: [
        { title: 'ESMA – hạn chế CFD cho nhà đầu tư bán lẻ', url: 'https://www.esma.europa.eu/press-news/esma-news/esma-agrees-prohibit-binary-options-and-restrict-cfds-protect-retail-investors' },
        { title: 'SPDR Gold Shares (GLD)', url: 'https://www.spdrgoldshares.com/' },
      ],
    },
    {
      id: 'ch1-l5',
      title: 'Chênh lệch giá SJC – thế giới: vì sao và cách quy đổi',
      minutes: 9,
      body: `
<p>Giá vàng miếng SJC thường <strong>cao hơn giá thế giới quy đổi ra VND</strong> nhiều triệu đồng mỗi lượng. Bài này giải thích nguyên nhân và dạy bạn tự tính phần chênh.</p>

<h3>Bốn nguyên nhân chính của chênh lệch</h3>
<ul>
  <li><strong>Kiểm soát sản xuất và nhập khẩu:</strong> giai đoạn theo Nghị định 24/2012/NĐ-CP, Nhà nước giữ độc quyền sản xuất vàng miếng (SJC) và kiểm soát chặt nhập khẩu vàng nguyên liệu; từ 10/10/2025, Nghị định 232/2025/NĐ-CP xóa bỏ độc quyền nhưng hoạt động sản xuất và xuất nhập khẩu vàng vẫn theo cơ chế cấp phép, hạn mức chặt chẽ — nên nguồn cung vàng miếng nội địa không tự do liên thông để cân giá.</li>
  <li><strong>Thuế, phí trung gian:</strong> bảo hiểm, vận chuyển, đúc và phân phối cộng vào giá bán.</li>
  <li><strong>Cung cầu nội địa:</strong> khi dân mua mạnh (lo lạm phát, tỷ giá), giá SJC tách khỏi thế giới và lệch thêm.</li>
  <li><strong>Kỳ vọng tỷ giá:</strong> người mua "định giá vào" kỳ vọng VND yếu đi, nên giá SJC phản ứng trước khi tỷ giá đổi.</li>
</ul>

<h3>Cách tính quy đổi từng bước</h3>
<p>Công thức: <code>Giá TG quy đổi (VND/lượng) = (XAU/USD ÷ 31,1035) × 37,5 × tỷ giá USD/VND</code></p>
<p>Ví dụ với <code>XAU/USD = 2.650</code>, <code>tỷ giá = 25.400</code>:</p>
<ul>
  <li>Giá USD/gram: 2.650 ÷ 31,1035 ≈ <strong>85,20 USD/g</strong></li>
  <li>Giá USD/lượng: 85,20 × 37,5 ≈ <strong>3.195 USD/lượng</strong></li>
  <li>Quy đổi VND: 3.195 × 25.400 ≈ <strong>81,15 triệu đồng/lượng</strong></li>
</ul>
<p>Giả sử cùng thời điểm, SJC bán ra <strong>88,0 triệu/lượng</strong>:</p>
<ul>
  <li>Chênh theo lượng: 88,0 − 81,15 = <strong>6,85 triệu đồng/lượng</strong></li>
  <li>Chênh theo %: 6,85 ÷ 81,15 ≈ <strong>8,4%</strong></li>
</ul>
<p>Nghĩa là khi mua miếng, bạn "mất trước" ~8% so với mốc thế giới; khoảng chênh này tự co giãn theo cung cầu nội địa, không cố định.</p>

<h3>Ví dụ thật ngày 12/12/2026</h3>
<p>Giá thế giới quy đổi ra VND khoảng <strong>118,1 triệu đồng/lượng</strong> (tỷ giá 26.250), vàng miếng SJC bán ra <strong>135,3 triệu</strong> — cao hơn <strong>17,2 triệu</strong> (khoảng 14,6%), chưa tính thuế phí. Khoảng chênh thật có thể lớn hơn nhiều so với ví dụ số tròn ở trên.</p>

<h3>Vàng nhẫn: phải so từng nơi</h3>
<p>Nhẫn trơn không bị khống chế nguồn cung như miếng, nhưng <strong>chênh mua – bán cũng có thể cao tương tự</strong> vàng miếng. Vì vậy, hãy so giá bán, giá mua lại và mức chênh so với thế giới của từng thương hiệu trước khi mua. Ai cần <strong>trữ dài hạn</strong> cân nhắc nhẫn; ai cần <strong>chuyển nhượng dễ</strong> chọn miếng SJC dù chênh cao hơn.</p>

<h3>Có thể "bắt chênh" giữa hai thị trường không?</h3>
<p>Mua nơi rẻ, bán nơi đắt (arbitrage) nghe hấp dẫn nhưng cá nhân <em>không làm được</em>: không nhập khẩu vàng miếng tự do, chịu thuế phí, bán lại qua giá mua vào thấp hơn. Chênh lệch tồn tại <strong>lâu dài</strong> do quy định — coi nó là <em>chi phí gia nhập</em> thị trường nội địa.</p>

<p><em>Cảnh báo:</em> chênh lệch có thể co lại nếu chính sách nới lỏng — giá SJC khi đó có thể giảm <em>một mình</em> dù thế giới không giảm. Đây là rủi ro riêng của vàng Việt Nam mà kênh quốc tế không có.</p>
      `,
      keyPoints: [
        'Chênh lệch SJC – thế giới do hạn ngạch nhập khẩu, thuế phí, cung cầu nội địa và kỳ vọng tỷ giá.',
        'Công thức quy đổi: (XAU/USD ÷ 31,1035) × 37,5 × tỷ giá USD/VND = giá thế giới quy đổi ra VND/lượng.',
        'Ví dụ: XAU/USD 2.650, tỷ giá 25.400 → ~81,15 triệu/lượng; SJC bán 88 triệu → chênh ~8,4%.',
        'Cá nhân không arbitrage được giữa hai thị trường; vàng SJC có rủi ro "tự giảm" khi khoảng chênh co lại.',
      ],
      sources: [
        { title: 'Xóa bỏ độc quyền sản xuất vàng miếng – Báo Nhân Dân', url: 'https://nhandan.vn/chinh-thuc-xoa-bo-co-che-nha-nuoc-doc-quyen-san-xuat-vang-mieng-post903778.html' },
        { title: 'Giá vàng hôm nay 12/12/2026 – Báo Lào Cai', url: 'https://baolaocai.vn/gia-vang-hom-nay-12122026-vang-the-gioi-bat-tang-sjc-co-dao-chieu-post916772.html' },
      ],
    },
    {
      id: 'ch1-l6',
      title: 'Vàng trú ẩn và chống lạm phát — và những giới hạn cần nhớ',
      minutes: 9,
      body: `
<p>Hai danh xưng nổi tiếng của vàng: "tài sản trú ẩn" (safe haven) và "miễn dịch lạm phát". Cả hai có thật nhưng <strong>đều có điều kiện</strong>.</p>

<h3>Trú ẩn: vàng lên khi thế giới hoảng</h3>
<p>Khi khủng hoảng nổ ra (tài chính, chiến tranh, nợ công), tiền chảy sang trái phiếu Mỹ, USD và <strong>vàng</strong>: sau 9/2008, vàng tăng từ ~740 lên ~1.000 USD/oz trong nửa năm; tháng 8/2020, lần đầu vượt 2.000 USD/oz. Vài đặc điểm:</p>
<ul>
  <li>Vàng thường lên <em>khi rủi ro rõ ràng, kéo dài</em> — khủng hoảng nợ, xung đột lớn.</li>
  <li>Với cú sốc thanh khoản ngắn, vàng có thể <em>giảm trước</em> vì người ta bán lấy tiền mặt bù lỗ chỗ khác (tháng 10/2008, 3/2020) rồi mới phục hồi.</li>
  <li>Ví dụ 2026: chiến sự Mỹ, Israel – Iran nổ ra cuối tháng 2/2026 — vàng tăng vài ngày rồi giảm khoảng 15% trong ba tuần, vì giá dầu đẩy lạm phát và lãi suất lên. Trú ẩn <em>không có nghĩa là luôn tăng khi có chiến tranh</em>.</li>
</ul>

<h3>Chống lạm phát: đúng dài hạn, không chắc ngắn hạn</h3>
<p>Dài hạn, vàng <strong>bảo toàn sức mua</strong> tốt hơn tiền mặt — nhất là qua lạm phát cao thập niên 1970. Nhưng ngắn/trung hạn, vàng <em>không</em> phải "lá chắn lạm phát tức thì":</p>
<ul>
  <li><strong>1980–2000:</strong> lạm phát Mỹ tích lũy hơn 100% (khoảng 109% theo CPI-U 1980–2000) nhưng giá vàng đi ngang rồi giảm — giữ vàng 20 năm vẫn thua lạm phát, vì lãi suất thực rất cao.</li>
  <li><strong>2022:</strong> lạm phát Mỹ trên 9% nhưng Fed nâng lãi suất, lãi suất thực tăng — vàng đi ngang thay vì bùng nổ.</li>
  <li>Biến số chính là <strong>lãi suất thực</strong> (lãi suất trừ lạm phát kỳ vọng) và sức mạnh USD (DXY). Gần đúng: <em>lãi suất thực tăng → vàng yếu; giảm → vàng mạnh</em>, kèm ngoại lệ.</li>
</ul>

<h3>Những giới hạn cần nhớ</h3>
<ul>
  <li><strong>Không sinh dòng tiền:</strong> không lãi, không cổ tức.</li>
  <li><strong>Biến động thật:</strong> vàng từng giảm ~45% từ đỉnh 2011 tới đáy 2015; "trú ẩn" không có nghĩa là không giảm.</li>
  <li><strong>Chi phí nắm giữ vật chất:</strong> cất giữ, bảo hiểm, chênh giá mua bán.</li>
  <li><strong>Vai trò đúng chỗ:</strong> vàng hiệu quả nhất là <em>một phần danh mục</em> (thường được khuyên khoảng 5–15%), không phải nơi dồn hết tiền.</li>
</ul>

<p>Tư duy lành mạnh: vàng là <strong>bảo hiểm danh mục</strong> và <strong>bộ đệm</strong> trước biến động tiền tệ, không phải cỗ máy làm giàu nhanh — gắn mỗi khoản mua với mục tiêu cụ thể (trữ giá trị dài hạn, phòng rủi ro tỷ giá VND, hay giao dịch ngắn hạn), vì mỗi mục tiêu dùng kênh và kỷ luật khác nhau.</p>

<p><em>Lưu ý giáo dục:</em> không có tỷ trọng vàng nào "bảo đảm an toàn". Trước mỗi lệnh, hãy có sẵn câu trả lời: <strong>rủi ro tối đa bao nhiêu?</strong> và <strong>kịch bản sai thì thoát ra sao?</strong></p>
      `,
      keyPoints: [
        'Vàng trú ẩn hiệu quả với khủng hoảng rõ ràng, kéo dài; với cú sốc thanh khoản, vàng có thể giảm trước khi tăng.',
        'Chống lạm phát đúng ở quy mô hàng chục năm, nhưng 1980–2000 vàng thua lạm phát trong 20 năm — lãi suất thực mới là biến số chính.',
        'Nguyên tắc gần đúng: lãi suất thực tăng → vàng yếu; lãi suất thực giảm → vàng mạnh; USD mạnh cản giá vàng.',
        'Vàng chỉ nên là một phần danh mục (thường được khuyên khoảng 5–15%), được gắn với mục tiêu cụ thể; không hứa hẹn lợi nhuận.',
      ],
      sources: [
        { title: 'Vàng giảm dù có chiến tranh (3/2026)', url: 'https://www.caixinglobal.com/2026-03-19/gold-falls-despite-war-as-oil-surge-us-yields-weigh-102424545.html' },
        { title: 'Giá vàng biến động khi thị trường bán tháo', url: 'https://www.gold.org/goldhub/research/gold-prices-swing-as-markets-sell-off' },
      ],
    },
  ],
  quiz: [
    {
      q: '1 ounce troy bằng bao nhiêu gram?',
      options: ['31,1035 gram', '28,35 gram', '37,5 gram', '33,1 gram'],
      answer: 0,
      explain: 'Ounce troy (đơn vị kim loại quý) = 31,1035 gram. 28,35 gram là ounce thường dùng trong đời sống; 37,5 gram là 1 lượng theo chuẩn Việt Nam.',
    },
    {
      q: 'Bảng giá hiện "XAU/USD = 2.650". Ý nghĩa chính xác là gì?',
      options: [
        'Giá 1 gram vàng giao ngay bằng 2.650 USD',
        'Giá 1 ounce troy vàng giao ngay bằng 2.650 USD',
        'Giá 1 lượng vàng quy đổi ra VND bằng 2.650 USD',
        'Giá hợp đồng tương lai COMEX đáo hạn bằng 2.650 USD',
      ],
      answer: 1,
      explain: 'XAU là mã ISO của vàng; XAU/USD = 2.650 nghĩa là 1 ounce troy (~31,1 g) vàng giao ngay đổi được 2.650 USD. Giá mỗi gram ≈ 2.650 ÷ 31,1035 ≈ 85,2 USD.',
    },
    {
      q: 'Kênh nào dưới đây là sản phẩm phái sinh dùng đòn bẩy và KHÔNG sở hữu vàng vật chất?',
      options: ['Vàng miếng SJC', 'Nhẫn trơn 24K', 'ETF vàng GLD', 'CFD XAU/USD'],
      answer: 3,
      explain: 'CFD là hợp đồng chênh lệch: bạn chỉ đánh giá lên/xuống của giá, dùng đòn bẩy, chịu spread và phí swap, không sở hữu vàng. Miếng SJC và nhẫn là vàng vật chất; GLD nắm vàng vật chất trong kho dưới dạng ETF.',
    },
    {
      q: '1 lượng vàng ở Việt Nam bằng bao nhiêu chỉ và bao nhiêu gram?',
      options: ['10 chỉ và 37,5 gram', '8 chỉ và 30 gram', '10 chỉ và 31,1 gram', '12 chỉ và 45 gram'],
      answer: 0,
      explain: 'Hệ đơn vị truyền thống Việt Nam: 1 lượng = 37,5 gram = 10 chỉ; 1 chỉ = 3,75 gram. Chú ý không nhầm 37,5 g với 31,1 g (ounce troy).',
    },
    {
      q: 'Vì sao giá vàng miếng SJC thường cao hơn giá vàng thế giới quy đổi ra VND?',
      options: [
        'Vì nhập khẩu vàng phục vụ sản xuất bị hạn ngạch kiểm soát, cộng thêm thuế phí và cung cầu nội địa lệch khỏi thế giới',
        'Vì vàng SJC có độ tinh khiết cao hơn hẳn vàng thế giới',
        'Vì người bán vàng SJC phải nộp thuế xuất khẩu cao',
        'Vì ngân hàng trung ương bảo hiểm giá vàng SJC cho người mua',
      ],
      answer: 0,
      explain: 'Nguồn cung vàng miếng nội địa bị kiểm soát chặt: giai đoạn Nghị định 24/2012/NĐ-CP Nhà nước độc quyền sản xuất vàng miếng; từ 10/10/2025, Nghị định 232/2025/NĐ-CP bỏ độc quyền nhưng sản xuất và xuất nhập khẩu vàng vẫn theo cơ chế cấp phép, hạn mức chặt chẽ. Cộng thêm thuế, phí vận chuyển, đúc và cung cầu nội địa tạo thành khoảng chênh (thường vài phần trăm, có lúc cao hơn). Độ tinh khiết 99,99% của SJC tương đương chuẩn thế giới.',
    },
    {
      q: 'Phát biểu nào ĐÚNG nhất về vai trò chống lạm phát của vàng?',
      options: [
        'Vàng luôn tăng nhanh hơn lạm phát ở mọi giai đoạn',
        'Vàng bảo toàn sức mua tốt ở quy mô hàng chục năm, nhưng có giai đoạn dài (như 1980–2000) thua lạm phát; lãi suất thực là biến số quyết định chính',
        'Vàng không có mối liên hệ nào với lạm phát',
        'Lạm phát tăng 1% thì giá vàng tăng đúng 1%',
      ],
      answer: 1,
      explain: 'Ở dài hạn vàng giữ được sức mua, nhưng 1980–2000 giá vàng đi ngang/giảm trong khi lạm phát tích lũy hơn 100% (khoảng 109% theo CPI-U 1980–2000). Biến số điều khiển chính là lãi suất thực (lãi suất trừ lạm phát kỳ vọng): lãi suất thực tăng thường làm vàng yếu đi.',
    },
  ],
};
