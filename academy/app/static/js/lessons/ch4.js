// Chương 4 — Phân tích cơ bản và chỉ số vĩ mô
// Nội dung mang tính giáo dục, không phải khuyến nghị đầu tư.

export default {
  id: 'ch4',
  title: 'Phân tích cơ bản và chỉ số vĩ mô',
  summary: 'Vì sao vàng tăng giảm: lãi suất thực và lợi suất TIPS 10 năm, Fed và FOMC với dot plot, chỉ số DXY, lạm phát qua CPI và PCE, việc làm Mỹ (NFP), dòng tiền ngân hàng trung ương mua vàng, dòng tiền ETF, báo cáo COT, địa chính trị – khủng hoảng, và kỷ luật làm việc với lịch kinh tế.',
  lessons: [
    {
      id: 'ch4-l1',
      title: 'Lãi suất thực và lợi suất TIPS 10 năm: động cơ giá số một của vàng',
      minutes: 10,
      body: `
<p>Nếu bạn chỉ được theo dõi <strong>một</strong> chỉ số vĩ mô để hiểu giá vàng, hãy chọn <strong>lãi suất thực</strong> (real yield). Bài này giải thích vì sao và cách đo nó bằng lợi suất trái phiếu TIPS kỳ hạn 10 năm của Mỹ.</p>

<h3>Vì sao lãi suất chi phối vàng?</h3>
<p>Như chương 1 đã nói, vàng <em>không trả lãi</em>. Khi giữ vàng, bạn từ bỏ lãi suất có thể kiếm được từ trái phiếu Chính phủ Mỹ — tài sản được coi là "không rủi ro". Lãi suất càng cao, chi phí cơ hội của việc giữ vàng càng lớn, và ngược lại. Nhưng điều quan trọng là <strong>lãi suất thực</strong>:</p>
<p><code>Lãi suất thực ≈ Lãi suất danh nghĩa − Lạm phát kỳ vọng</code></p>
<p>Ví dụ: trái phiếu Chính phủ Mỹ 10 năm trả 4,5%/năm, nhưng thị trường kỳ vọng lạm phát 3%/năm → lãi suất thực chỉ còn ~1,5%. Người giữ trái phiếu chỉ "giàu thêm" 1,5% sức mua mỗi năm, trong khi vàng truyền thống giữ được sức mua. Lãi suất thực thấp (đặc biệt khi âm) làm vàng rất hấp dẫn.</p>

<h3>Đo bằng lợi suất TIPS 10 năm</h3>
<p><strong>TIPS</strong> (Treasury Inflation-Protected Securities) là trái phiếu Chính phủ Mỹ được điều chỉnh theo lạm phát. Lợi suất của TIPS kỳ hạn 10 năm chính là lãi suất thực mà thị trường đang định giá. Con số này công bố miễn phí trên trang dữ liệu của Fed (chuỗi DFII10) và các trang tài chính lớn.</p>
<ul>
  <li>Lợi suất TIPS <strong>tăng</strong> → giữ tiền sinh lời thực nhiều hơn → áp lực giảm lên vàng.</li>
  <li>Lợi suất TIPS <strong>giảm</strong> (nhất là về âm) → chi phí cơ hội thấp → hỗ trợ vàng tăng.</li>
</ul>

<h3>Đọc lịch sử bằng ví dụ số</h3>
<ul>
  <li><strong>2020:</strong> TIPS 10 năm âm sâu quanh −1% → vàng vượt 2.000 USD/oz lần đầu tiên.</li>
  <li><strong>2022–2023:</strong> Fed tăng lãi mạnh, TIPS lên ~+1,5–2,5% → vàng dao động trong vùng rộng khoảng 1.615–2.145 USD/oz, đi ngang dài dù lạm phát rất cao.</li>
  <li><strong>2024–2025:</strong> TIPS vẫn quanh 2% nhưng vàng lập các đỉnh mới — nhờ lực mua khác bù lại: năm 2024 chủ yếu là ngân hàng trung ương (trên 1.000 tấn), năm 2025 thêm ETF (801 tấn). Quy tắc bị "phá" một phần.</li>
  <li><strong>2026:</strong> lợi suất thực tăng từ khoảng 1,7% lên gần 3% và vàng giảm mạnh từ đỉnh — quan hệ ngược chiều quay lại rõ rệt.</li>
</ul>

<h3>Cách dùng đúng</h3>
<p>Theo dõi <strong>xu hướng</strong> của TIPS 10 năm theo tuần/tháng, đừng phản ứng với từng ngày: tương quan vàng – TIPS là nghịch "theo khuynh hướng", độ mạnh dao động theo giai đoạn. Đừng coi nó là phép tính chính xác từng điểm.</p>

<p><em>Cảnh báo:</em> giai đoạn 2022–2025 cho thấy quan hệ lãi suất thực – vàng có thể yếu đi kéo dài; nhưng năm 2026, khi lợi suất thực tăng mạnh, quan hệ nghịch chiều đã quay lại rõ ràng. Nếu chỉ nhìn TIPS mà bỏ qua dòng tiền ngân hàng trung ương và ETF (hai bài sau), bạn sẽ đọc sai thị trường. Mọi con số trong bài là minh họa, không phải dự báo.</p>
      `,
      keyPoints: [
        'Vàng không trả lãi, nên lãi suất thực (danh nghĩa − lạm phát kỳ vọng) là thước đo chi phí cơ hội quan trọng nhất của việc giữ vàng.',
        'Lợi suất TIPS 10 năm (chuỗi DFII10 của Fed) là cách đo lãi suất thực chuẩn: tăng → áp lực giảm vàng; giảm/âm → hỗ trợ vàng.',
        'Ví dụ: TIPS âm sâu năm 2020 đi cùng vàng vượt 2.000 USD/oz; TIPS ~2% năm 2022–2023 đi cùng vàng dao động khoảng 1.615–2.145 USD/oz.',
        'Năm 2026 lợi suất thực tăng từ khoảng 1,7% lên gần 3% và vàng giảm mạnh từ đỉnh — quan hệ nghịch chiều quay lại rõ rệt.',
        'Quan hệ là nghịch theo khuynh hướng, không phải từng ngày; giai đoạn 2022–2025 nó yếu đi vì dòng tiền ngân hàng trung ương và ETF.',
      ],
      sources: [
        { title: 'Lợi suất TIPS 10 năm (chuỗi DFII10) – FRED', url: 'https://fred.stlouisfed.org/series/DFII10' },
      ],
    },
    {
      id: 'ch4-l2',
      title: 'Fed, FOMC và dot plot: đọc ý định chính sách tiền tệ Mỹ',
      minutes: 10,
      body: `
<p>Vì vàng định giá bằng USD và nhạy với lãi suất Mỹ, <strong>Fed</strong> — ngân hàng trung ương Mỹ — là nhân vật quan trọng nhất của phân tích cơ bản vàng. Bài này dạy bạn đọc họp FOMC và dot plot như một nhà phân tích.</p>

<h3>Fed và FOMC làm gì?</h3>
<p>Cục Dự trữ Liên bang (Fed) có mục tiêu kép: việc làm tối đa và lạm phát ổn định quanh 2%. Cơ quan quyết định lãi suất là <strong>FOMC</strong> (Ủy ban Thị trường Mở Liên bang), họp <strong>8 lần/năm</strong>, mỗi kỳ 2 ngày, công bố quyết định lúc 14:00 giờ Mỹ (01:00 sáng mùa hè hoặc 02:00 sáng mùa đông ngày hôm sau giờ Việt Nam), và sau đó 30 phút (14:30 giờ Mỹ) chủ tịch Fed họp báo. Quyết định chính là mục tiêu lãi suất liên ngân hàng (federal funds rate), được nêu dưới dạng khoảng — ví dụ 4,25–4,50%.</p>

<h3>Hawkish và dovish</h3>
<ul>
  <li><strong>Hawkish (cứng rắn):</strong> nghiêng giữ hoặc tăng lãi để chống lạm phát → USD mạnh, áp lực giảm lên vàng.</li>
  <li><strong>Dovish (mềm mỏng):</strong> nghiêng cắt lãi hoặc nới lỏng, lo việc làm → lãi suất thực giảm, hỗ trợ vàng.</li>
</ul>
<p>Giọng điệu quan trọng không kém con số. Cùng cắt 0,25 điểm %, một lần kèm cảnh báo "sẽ chậm tay lại" có thể khiến vàng giảm thay vì tăng. Mức lãi suất cũng thay đổi theo chu kỳ: Fed đã giảm còn 3,50–3,75% cuối năm 2025, rồi tháng 12/2026 tăng lãi suất trở lại lên 4,00–4,25%.</p>

<h3>Dot plot là gì?</h3>
<p>Bốn lần mỗi năm (kèm các kỳ họp tháng 3, 6, 9, 12), FOMC công bố <strong>Dự báo Kinh tế (SEP)</strong>, trong đó có <strong>dot plot</strong>: mỗi chấm là dự báo lãi suất cuối năm của một thành viên. Trung vị (median) của các chấm là con số thị trường đọc kỹ nhất.</p>
<p>Ví dụ: trước kỳ họp, thị trường đã định giá 3 lần cắt 0,25% trong năm tới. Dot plot mới chỉ ra median chỉ 2 lần cắt → "cứng hơn kỳ vọng" → USD bật tăng, vàng rơi vài chục USD trong vài phút. Ngược lại, nếu median "mềm" hơn kỳ vọng, vàng bật lên. <em>Phản ứng phụ thuộc sự chênh lệch với kỳ vọng, không phải con số tuyệt đối.</em></p>

<h3>Kỷ luật quanh họp FOMC</h3>
<ul>
  <li>Đọc trước kỳ vọng thị trường: công cụ CME FedWatch cho biết xác suất thị trường gán cho từng kịch bản lãi suất.</li>
  <li>Cảnh giác "tin đã được định giá": quyết định đúng như kỳ vọng thường vẫn đi kèm biến động lớn ở phần họp báo, khi chủ tịch trả lời phỏng vấn.</li>
  <li>Giờ công bố rơi ban đêm tại Việt Nam — nếu không thức canh, đừng giữ lệnh "ngủ qua" mà không có SL.</li>
</ul>

<p><em>Cảnh báo:</em> quanh FOMC, spread giãn mạnh và giá có thể nhảy qua cả mức SL của bạn (trượt giá). Đây là một trong những khung giờ nguy hiểm nhất trong năm với tài khoản nhỏ.</p>
      `,
      keyPoints: [
        'FOMC họp 8 lần/năm, quyết định mục tiêu lãi suất funds rate (nêu dạng khoảng); công bố 14:00 giờ Mỹ (01:00 sáng mùa hè hoặc 02:00 sáng mùa đông hôm sau giờ Việt Nam) và 30 phút sau đó chủ tịch Fed họp báo.',
        'Hawkish = giữ/tăng lãi → USD mạnh, áp lực giảm vàng; dovish = cắt/nới lỏng → hỗ trợ vàng.',
        'Dot plot (trong SEP 4 lần/năm) là dự báo lãi suất của từng thành viên; median so với kỳ vọng thị trường quyết định phản ứng giá.',
        'Lãi suất funds rate thay đổi theo chu kỳ: giảm còn 3,50–3,75% cuối 2025, rồi tăng trở lại lên 4,00–4,25% tháng 12/2026 — luôn kiểm tra mức mới nhất khi học.',
        'Giá phản ứng theo sự chênh lệch với kỳ vọng, không theo con số tuyệt đối; spread và trượt giá quanh FOMC rất nguy hiểm.',
      ],
      sources: [
        { title: 'Quyết định và họp báo FOMC – Fed', url: 'https://www.federalreserve.gov/monetarypolicy/fomc.htm' },
        { title: 'Lịch họp FOMC – Fed', url: 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm' },
      ],
    },
    {
      id: 'ch4-l3',
      title: 'Chỉ số DXY: vàng và đô la đi ngược chiều',
      minutes: 9,
      body: `
<p>Vàng được báo giá bằng USD. Vậy khi USD mạnh lên hay yếu đi so với các đồng tiền khác, giá vàng bằng USD tất yếu bị ảnh hưởng. Chỉ số đo "sức mạnh USD" được dùng nhiều nhất là <strong>DXY</strong> (US Dollar Index).</p>

<h3>DXY là gì?</h3>
<p>DXY so sánh USD với rổ 6 đồng tiền lớn, thiết lập từ 1973; rổ gần như không đổi, chỉ được điều chỉnh một lần khi đồng euro ra đời năm 1999:</p>
<table>
  <tr><th>Đồng tiền</th><th>Trọng số</th></tr>
  <tr><td>EUR</td><td>57,6%</td></tr>
  <tr><td>JPY</td><td>13,6%</td></tr>
  <tr><td>GBP</td><td>11,9%</td></tr>
  <tr><td>CAD</td><td>9,1%</td></tr>
  <tr><td>SEK</td><td>4,2%</td></tr>
  <tr><td>CHF</td><td>3,6%</td></tr>
</table>
<p>Lưu ý: hơn nửa rổ là EUR, nên DXY phản ánh chủ yếu chênh lệch lãi suất và sức khỏe kinh tế giữa Mỹ và khu vực đồng euro.</p>

<h3>Vì sao vàng thường nghịch DXY?</h3>
<ul>
  <li>Vàng định giá bằng USD: USD yếu đi → cần nhiều USD hơn để mua cùng một ounce → giá vàng (USD) có xu hướng tăng.</li>
  <li>USD mạnh thường đi cùng lãi suất thực cao — vốn là áp lực lên vàng (bài 1).</li>
  <li>USD và vàng cùng là "tài sản trú ẩn": khi tâm lý phòng thủ, dòng tiền chia cho cả hai nên quan hệ yếu đi.</li>
</ul>

<h3>Ví dụ số</h3>
<p>Giả sử XAU/USD = 2.650 khi DXY = 105. Nếu DXY giảm 3% về ~101,8 do Fed "dove" hơn kỳ vọng, trong khi các yếu tố khác đứng yên, vùng giá cân bằng của vàng đơn giản có thể dịch lên vài phần trăm — quanh 2.700–2.750. Trên thực tế phản ứng không tuyến tính và còn phụ thuộc dòng tiền, nhưng <em>hướng</em> thường vậy: DXY giảm kéo dài là cơn gió thuận cho vàng.</p>
<p>Đối chứng: tháng 9–10/2022, DXY chạm ~114 — đỉnh 20 năm — cùng lúc vàng rơi về vùng ~1.615 USD/oz. Hai con số đó đi cùng nhau không phải ngẫu nhiên.</p>

<h3>Khi nào quy tắc phá vỡ?</h3>
<p>Trong khủng hoảng thanh khoản (nửa cuối 2008, tháng 3/2020), nhà đầu tư bán mọi thứ để lấy USD — DXY tăng vọt và vàng cũng bị bán rơi theo vài ngày, rồi phục hồi mạnh khi Fed bơm tiền. Ngược lại, cả hai cùng tăng cũng xảy ra khi khủng hoảng chạm vào niềm tin về chính sách/lạm phát Mỹ.</p>

<h3>Cách dùng</h3>
<p>Xem DXY như <strong>gió</strong>: gió thuận giúp thuyền đi nhanh hơn, nhưng không bảo đảm thuyền không gặp sự cố vì lý do khác. Đừng mở lệnh ngược đà DXY đang chạy mạnh chỉ vì "vàng thường nghịch DXY".</p>

<p><em>Cảnh báo:</em> hệ số tương quan vàng–DXY dao động mạnh theo giai đoạn (từ gần 0 đến dưới −0,6). DXY là chỉ báo ngữ cảnh, không phải tín hiệu giao dịch.</p>
      `,
      keyPoints: [
        'DXY đo USD so với rổ 6 đồng tiền (EUR chiếm 57,6%); rổ gần như cố định, chỉ điều chỉnh một lần khi euro ra đời năm 1999.',
        'Vàng định giá bằng USD nên theo khuynh hướng nghịch DXY: DXY giảm kéo dài là gió thuận cho vàng.',
        'Mốc minh họa: DXY ~114 tháng 9–10/2022 đi cùng vùng đáy vàng ~1.615 USD/oz.',
        'Quy tắc phá vỡ trong khủng hoảng thanh khoản (2008, 3/2020): DXY và vàng có thể cùng tăng vọt; đừng dùng DXY làm tín hiệu duy nhất.',
      ],
      sources: [
        { title: 'Tài liệu chỉ số USDX – ICE', url: 'https://www.ice.com/publicdocs/ICE_USDX_Brochure.pdf' },
      ],
    },
    {
      id: 'ch4-l4',
      title: 'CPI và PCE: đo lạm phát đúng cách',
      minutes: 11,
      body: `
<p>Lạm phát quyết định lãi suất, lãi suất quyết định vàng. Hai chỉ số lạm phát của Mỹ bạn cần theo là <strong>CPI</strong> và <strong>PCE</strong> — và điều quan trọng nhất khi đọc tin là <strong>kỳ vọng</strong> của thị trường.</p>

<h3>CPI: chỉ số giá tiêu dùng</h3>
<p>CPI do Cục Thống kê Lao động Mỹ (BLS) công bố khoảng giữa mỗi tháng, lúc 8:30 sáng giờ Mỹ. Thị trường so sánh mức tăng so tháng trước (m/m) và so cùng kỳ năm trước (y/y). Vì thực phẩm – năng lượng biến động ồn ào, mọi người còn chú ý <strong>Core CPI</strong> (đã trừ hai mục này). CPI là một trong những tin "chấn động" nhất lịch kinh tế: công bố một lần, cùng lúc, cho cả thế giới.</p>

<h3>PCE: chuẩn mà Fed dùng</h3>
<p><strong>PCE</strong> (chỉ số chi tiêu tiêu dùng cá nhân) do Cục Phân tích Kinh tế (BEA) công bố cuối tháng kèm báo cáo thu nhập – chi tiêu, có tính cả việc người tiêu dùng thay thế hàng hóa khi giá đổi — phản ánh chi tiêu thực tế hơn CPI. <strong>PCE tổng thể</strong> là chỉ số Fed dùng làm chuẩn cho mục tiêu lạm phát 2%; còn <strong>Core PCE</strong> (đã bỏ thực phẩm và năng lượng) là thước đo Fed theo dõi sát để đọc xu hướng nền của lạm phát. Vì thế CPI dẫn dắt kỳ vọng trước, PCE "chốt đơn" hướng chính sách sau.</p>

<h3>Đọc tin theo sự bất ngờ</h3>
<p>Giá phản ứng với <strong>chênh lệch giữa thực tế và kỳ vọng (consensus)</strong>, không phải với con số tuyệt đối:</p>
<ul>
  <li><strong>Ví dụ 1:</strong> kỳ vọng CPI y/y 3,1%, thực tế 3,4% — "nóng hơn kỳ vọng" → thị trường gán xác suất Fed giữ lãi cao hơn → USD bật, lợi suất trái phiếu tăng, vàng thường rơi ngay 15–25 USD trong vài phút (con số minh họa).</li>
  <li><strong>Ví dụ 2:</strong> kỳ vọng 3,2%, thực tế 3,1% và core mát hơn → kỳ vọng cắt lãi tăng lên → vàng bật lên.</li>
</ul>
<p>Ngoại lệ đáng nhớ: khi lạm phát tăng do <em>chi phí năng lượng/chiến tranh</em> (như 2022), vàng đôi khi vẫn chịu áp lực vì lãi suất tăng nhanh hơn lạm phát — lạm phát "chi phí đẩy" không tự động tốt cho vàng; chốt hạ luôn là lãi suất thực sau cùng (bài 1).</p>

<h3>Thói quen thực hành</h3>
<ul>
  <li>Xem trước consensus của core CPI m/m — con số 0,1 điểm % là ranh giới thị trường quan tâm.</li>
  <li>Đọc cấu phần "shelter" (giá thuê nhà) trong CPI: chiếm trọng số lớn và quyết định xu hướng core.</li>
  <li>Sau 15–30 phút, đọc lại các ghi chú phân tích: đợt phản ứng đầu thường bị "sửa" khi thị trường tiêu hóa chi tiết (xem bài lịch kinh tế).</li>
</ul>

<p><em>Cảnh báo:</em> qua 49 lần công bố CPI từ tháng 9/2022, nến 15 phút đầu có biên điển hình khoảng 0,7% giá, và cứ 10 lần thì có 1 lần vượt 1,35% — cộng thêm spread giãn và trượt giá, mức SL rất dễ bị khớp lệch trong vài phút. Người mới nên quan sát, không nên giao dịch ngay trong phút công bố.</p>
      `,
      keyPoints: [
        'CPI (BLS, giữa tháng) là tin lạm phát chấn động nhất; Core CPI trừ thực phẩm – năng lượng được chú ý nhất.',
        'Mục tiêu lạm phát 2% của Fed đo bằng PCE tổng thể (BEA, cuối tháng); Core PCE (bỏ thực phẩm – năng lượng) là thước đo Fed theo dõi sát để đọc xu hướng nền.',
        'Giá phản ứng theo sự bất ngờ so với consensus, không phải con số tuyệt đối; nến 15 phút đầu sau CPI có biên điển hình ~0,7% giá (49 lần từ 9/2022).',
        'Lạm phát do chi phí/năng lượng không tự động tốt cho vàng — lãi suất thực sau cùng mới quyết định.',
      ],
      sources: [
        { title: 'Chỉ số giá tiêu dùng CPI – BLS', url: 'https://www.bls.gov/cpi/' },
        { title: 'Chỉ số giá PCE – BEA', url: 'https://www.bea.gov/data/personal-consumption-expenditures-price-index' },
        { title: 'Lạm phát PCE – Fed', url: 'https://www.federalreserve.gov/economy-at-a-glance-inflation-pce.htm' },
      ],
    },
    {
      id: 'ch4-l5',
      title: 'NFP và thị trường lao động Mỹ',
      minutes: 10,
      body: `
<p>Trong lịch kinh tế, ít tin nào được thị trường chú ý bằng <strong>NFP</strong> — báo cáo việc làm phi nông nghiệp của Mỹ, công bố 8:30 sáng giờ Mỹ (19:30 giờ Việt Nam mùa hè hoặc 20:30 mùa đông), thường vào <strong>thứ Sáu đầu tiên của mỗi tháng</strong>. Qua 48 lần công bố từ tháng 9/2022, nến 15 phút đầu sau NFP có biên điển hình khoảng 0,8% giá — lớn hơn CPI (0,7%) và FOMC (0,6%).</p>

<h3>Báo cáo NFP có gì?</h3>
<ul>
  <li><strong>Nonfarm Payrolls:</strong> số việc làm mới tạo thêm ngoài ngành nông nghiệp — tiêu đề của tin.</li>
  <li><strong>Tỷ lệ thất nghiệp:</strong> phần trăm lực lượng lao động không có việc làm.</li>
  <li><strong>Tăng trưởng lương trung bình theo giờ (AHE):</strong> quan trọng với lạm phát — lương tăng nóng thì chi phí đẩy giá lên, Fed khó cắt lãi.</li>
  <li><strong>Điều chỉnh số tháng trước (revisions):</strong> hay bị bỏ sót nhưng rất "dậy mùi" khi thị trường tỉnh lại.</li>
</ul>

<h3>Đọc NFP theo kịch bản</h3>
<ul>
  <li><strong>NFP mạnh hơn kỳ vọng rõ rệt</strong> (ví dụ minh họa: consensus +185k, thực tế +320k, lương tăng 0,4%): kinh tế nóng → kỳ vọng lãi suất cao kéo dài → USD tăng, lợi suất tăng → vàng giảm ngay.</li>
  <li><strong>NFP yếu hơn kỳ vọng rõ rệt</strong> (ví dụ +90k, số tháng trước bị sửa xuống, thất nghiệp tăng): lo suy thoái → kỳ vọng cắt lãi → vàng bật lên.</li>
  <li><strong>NFP đúng kỳ vọng:</strong> biến động chủ yếu nằm ở chi tiết (lương, thất nghiệp, revisions) và phần diễn giải.</li>
</ul>
<p>Chú ý hiện tượng <strong>"tốt tin = tin xấu"</strong>: khi thị trường chỉ lo Fed thắt chặt quá tay, số việc làm quá đẹp lại làm vàng bật (kỳ vọng nới lỏng sớm); khi thị trường lo suy thoái, NFP yếu vẫn hỗ trợ vàng. Hãy xác định trước tin rằng thị trường đang "lo cái gì".</p>

<h3>Đặc sản NFP: đợt 1 – đợt 2</h3>
<p>Vài giây sau công bố, giá lao đi mạnh trong spread cực rộng. 15–45 phút sau, khi trader đọc chi tiết và các ngân hàng công bố ghi chú, giá có xu hướng đi đợt hai: 62% số lần, 45 phút tiếp theo giá đi ngược hướng nến đầu. Ví dụ minh họa: tin ra khi giá 2.650 → rơi nhanh về 2.632 trong 90 giây → 30 phút sau quay về 2.658 và đi tiếp theo hướng đó. Ai vào lệnh đợt đầu theo "cảm giác" rất dễ bị trượt giá và quét SL ở cả hai chiều.</p>

<h3>Thực hành an toàn</h3>
<ul>
  <li>Trước thứ Sáu đầu tháng: kiểm tra lịch, cân nhắc giảm quy mô hoặc đóng lệnh ngắn hạn trước tin.</li>
  <li>Mọi lệnh giữ qua tin phải có SL và kích thước vị thế tính cho kịch bản trượt giá 10–20 USD/oz.</li>
  <li>Chờ 15–30 phút sau tin để đọc "đợt 2" — ý tưởng giao dịch không đi đâu, nhưng thanh khoản đã quay về bình thường.</li>
</ul>

<p><em>Cảnh báo:</em> NFP là một trong những khung giờ trượt giá và spread giãn tệ nhất. Không có chiến lược nào "luôn thắng" quanh NFP; giao dịch quanh tin phải đi kèm kỷ luật quản lý vị thế chặt chẽ.</p>
      `,
      keyPoints: [
        'NFP thường công bố thứ Sáu đầu tiên của tháng lúc 8:30 giờ Mỹ: số việc làm mới, tỷ lệ thất nghiệp, tăng lương AHE và điều chỉnh số cũ.',
        'NFP nóng hơn kỳ vọng → kỳ vọng lãi cao kéo dài → USD mạnh, áp lực giảm vàng; NFP yếu → kỳ vọng cắt lãi → hỗ trợ vàng.',
        'Hiện tượng "tốt tin = tin xấu" xảy ra — xác định trước thị trường đang lo suy thoái hay lo lạm phát.',
        'Biên nến 15 phút đầu sau NFP điển hình ~0,8% giá, và 62% số lần giá đi ngược hướng nến đầu trong 45 phút sau; chờ đợt 2, mọi lệnh giữ qua tin phải có SL.',
      ],
      sources: [
        { title: 'Việc làm Mỹ – Cục Thống kê Lao động (BLS)', url: 'https://www.bls.gov/ces/' },
      ],
    },
    {
      id: 'ch4-l6',
      title: 'Ngân hàng trung ương mua vàng: dòng tiền lớn và bền bỉ',
      minutes: 9,
      body: `
<p>Từ 2010, các ngân hàng trung ương thế giới đảo chiều từ <strong>bán ròng</strong> sang <strong>mua ròng</strong> vàng — và giai đoạn 2022–2024, mức mua đạt kỷ lục trên 1.000 tấn mỗi năm. Đây là một trong những dòng tiền lớn và bền bỉ, đồng thời khó thấy nhất trên biểu đồ.</p>

<h3>Quy mô của dòng tiền</h3>
<p>Theo Hội đồng Vàng Thế giới (World Gold Council — WGC), ngân hàng trung ương mua ròng trên 1.000 tấn mỗi năm trong ba năm 2022–2024, còn 863 tấn năm 2025 và 675 tấn trong chín tháng đầu 2026. So với sản lượng khai thác mới toàn cầu khoảng 3.650–3.670 tấn/năm, dòng này chiếm gần một phần tư tới gần một phần ba nguồn cung mới. Người mua nổi bật: Trung Quốc (PBoC công bố tăng dự trữ liên tiếp nhiều tháng), Ba Lan, Thổ Nhĩ Kỳ, Ấn Độ, Singapore… và nhiều nước mua thêm nhưng không công bố ngay.</p>

<h3>Vì sao họ mua?</h3>
<ul>
  <li><strong>Đa dạng hóa khỏi USD:</strong> dự trữ ngoại hối quá tập trung vào USD và trái phiếu Mỹ là rủi ro chính sách lớn.</li>
  <li><strong>Phòng chế tài:</strong> việc đóng băng một phần dự trữ Nga năm 2022 là lời cảnh tỉnh — vàng không phải cam kết của chính phủ nào nên khó bị "đóng băng" như tiền gửi.</li>
  <li><strong>Lo lạm phát và nợ công:</strong> nhiều năm in tiền làm giảm sức mua của giấy bạc.</li>
  <li><strong>Tăng niềm tin nội địa:</strong> với người dân, ngân hàng trung ương giữ vàng là tín hiệu ổn định.</li>
</ul>

<h3>Vì sao dòng này quan trọng với bạn?</h3>
<p>Mua của ngân hàng trung ương là <em>dài hạn, kỷ luật</em>; họ không dùng biểu đồ, không đặt SL, và ít nhạy với giá ngắn hạn. Nhưng "vô điều kiện" chỉ là cách nói: khi giá quá cao, họ vẫn giảm mua. Dòng tiền này tạo nền hỗ trợ từ phía dưới và góp phần khiến quan hệ lãi suất thực – vàng yếu đi từ 2022: khi TIPS ở ~2%, vàng vẫn tăng nhờ lực mua nền này.</p>
<p>Ví dụ quy mô: 1.000 tấn ≈ 32,15 triệu oz; tính theo giá 2.650 USD/oz, tương đương dòng mua ròng ~85 tỷ USD/năm. Dòng ETF cũng có lúc gần ngang tầm: năm 2025 ETF vàng hút ròng 801 tấn, gần bằng mức mua 863 tấn của ngân hàng trung ương (xem bài sau).</p>

<h3>Cách theo dõi</h3>
<ul>
  <li><strong>Gold Demand Trends</strong> của WGC (hằng quý): nhu cầu ngân hàng trung ương, ETF, trang sức, công nghệ.</li>
  <li>Dữ liệu dự trữ các nước báo lên IMF (hàng tháng, có trễ) và thông báo chính thức của từng ngân hàng trung ương.</li>
  <li>Khảo sát hằng năm của WGC về ý định mua của ngân hàng trung ương.</li>
</ul>

<p><em>Cảnh báo:</em> đây là yếu tố nền dài hạn, không phải tín hiệu thời điểm. Đừng "mua đuổi" vàng chỉ vì đọc tin ngân hàng trung ương mua nhiều — giá ngắn hạn vẫn có thể giảm mạnh vì lãi suất và dòng tiền ETF. Dữ liệu này có độ trễ vài tuần đến vài tháng.</p>
      `,
      keyPoints: [
        'Giai đoạn 2022–2024 ngân hàng trung ương mua trên 1.000 tấn/năm, 2025 còn 863 tấn và 675 tấn trong 9 tháng đầu 2026 (WGC) — một trong những dòng tiền lớn và bền bỉ.',
        'Động cơ: đa dạng hóa khỏi USD, phòng chế tài sau vụ Nga 2022, lo lạm phát, tăng niềm tin nội địa.',
        '"Vô điều kiện" chỉ là cách nói: họ ít nhạy với giá ngắn hạn nhưng vẫn giảm mua khi giá quá cao.',
        'Theo dõi Gold Demand Trends của WGC và dữ liệu IMF; đây là yếu tố nền, không phải tín hiệu mua bán từng ngày.',
      ],
      sources: [
        { title: 'Nhu cầu ngân hàng trung ương 2025 – WGC', url: 'https://www.gold.org/goldhub/research/gold-demand-trends/gold-demand-trends-full-year-2025/central-banks' },
        { title: 'Gold Demand Trends quý 3/2026 – WGC', url: 'https://www.gold.org/goldhub/research/gold-demand-trends/gold-demand-trends-q3-2026' },
      ],
    },
    {
      id: 'ch4-l7',
      title: 'Dòng tiền ETF vàng: lực "điều kiện" đối trọng với ngân hàng trung ương',
      minutes: 9,
      body: `
<p>Nếu ngân hàng trung ương mua "vô điều kiện" thì <strong>ETF vàng</strong> lại là dòng tiền "điều kiện" nhất — nhạy với lãi suất và tâm lý. Đọc đúng dòng ETF giúp bạn hiểu vì sao vàng tăng hay đi ngang trong những giai đoạn vĩ mô im ắng.</p>

<h3>ETF vàng làm gì với giá?</h3>
<p>ETF vàng (GLD, IAU…) phát hành cổ phiếu lấy tiền mua <strong>vàng vật chất</strong> cất trong kho. Tiền chảy vào quỹ → quỹ mua vàng giao ngay → cầu tăng → giá được hỗ trợ. Tiền rút → quỹ bán vàng → áp lực giảm. Vì thế <strong>lượng nắm giữ (holdings)</strong> của các ETF là chỉ báo dòng tiền trực tiếp, công bố hằng ngày.</p>

<h3>Đọc lịch sử bằng số</h3>
<ul>
  <li><strong>2020:</strong> lãi suất về 0, ETF hút ròng kỷ lục 877 tấn, đưa tổng nắm giữ lên đỉnh khoảng 3.900 tấn — vàng vượt 2.000 USD/oz lần đầu.</li>
  <li><strong>2021–2022:</strong> Fed tăng lãi, lãi suất thực chuyển từ âm sang dương, nhà đầu tư phương Tây rút khỏi ETF hàng trăm tấn → vàng đi ngang/giảm dù ngân hàng trung ương mua mạnh. Đây là lý do hiện tượng "tin tốt nhưng giá không tăng" năm 2022.</li>
  <li><strong>2024–2025:</strong> nửa cuối 2024 dòng ETF mới hồi, nhưng cả năm 2024 vẫn rút ròng nhẹ (khoảng 3–7 tấn); đến năm 2025 mới hút ròng mạnh 801 tấn, cùng chiều với ngân hàng trung ương → đà tăng bền hơn.</li>
  <li><strong>Quý 3/2026:</strong> tổng nắm giữ ETF lập kỷ lục khoảng 4.256 tấn, nhưng giá vàng vẫn thấp hơn nhiều so với đỉnh tháng 1/2026 — dòng tiền là một mảnh ghép, không quyết định giá một mình.</li>
</ul>

<h3>Tính quy mô một cú chảy vào</h3>
<p>Giả sử trong một tuần, tổng nắm giữ ETF tăng 500.000 oz (~15,5 tấn). Với giá 2.650 USD/oz, dòng mua tương đương <strong>500.000 × 2.650 = 1,325 tỷ USD</strong> trong tuần — đủ tạo xu hướng khi không có tin lớn. Ngược lại, một tháng rút 1 triệu oz là áp lực bán ~2,65 tỷ USD; không đợt tăng nào bền khi dòng này âm sâu kéo dài.</p>

<h3>Ai là người trong quỹ?</h3>
<p>Chủ yếu nhà đầu tư phương Tây (Mỹ, châu Âu): quỹ hưu trí, gia đình, quỹ đầu cơ. Họ quyết định dựa trên lãi suất thực, USD và định giá tương đối. Vì thế ETF thường <em>chạy ngược lại</em> với ngân hàng trung ương: khi TIPS tăng, ETF bị rút nhưng NHTW vẫn mua — hai lực triệt tiêu nhau, vàng đi ngang (2022); khi cả hai cùng mua (2025), xu hướng mạnh và bền.</p>

<h3>Cách theo dõi</h3>
<ul>
  <li>Dữ liệu holdings hằng ngày trên trang từng quỹ và trang tổng hợp của WGC.</li>
  <li>Dòng tiền ETF theo tháng/quý trong báo cáo Gold Demand Trends.</li>
</ul>

<p><em>Cảnh báo:</em> dòng ETF là hệ quả của kỳ vọng lãi suất, nên dùng nó để <strong>xác nhận</strong> xu hướng chứ không phải dự báo trước. Và đừng nhầm tăng giá do dòng ETF với "cầu trang sức" — hai loại cầu này có độ bền rất khác nhau theo chu kỳ giá.</p>
      `,
      keyPoints: [
        'ETF vàng nắm vàng vật chất; tiền vào → mua giao ngay (hỗ trợ giá), tiền rút → bán (áp lực giảm); holdings công bố hằng ngày.',
        '2020 ETF hút ròng kỷ lục 877 tấn, đưa tổng nắm giữ lên đỉnh khoảng 3.900 tấn, cùng vàng vượt 2.000 USD/oz; 2021–2022 rút hàng trăm tấn khiến vàng đi ngang dù NHTW mua mạnh.',
        'Ví dụ quy mô: +500.000 oz/tuần tại giá 2.650 ≈ 1,325 tỷ USD mua ròng — đủ tạo xu hướng ngắn hạn.',
        'ETF (nhạy lãi suất, phương Tây) và ngân hàng trung ương là hai lực khác nhau; cùng chiều (2025) thì xu hướng mạnh — nhưng kỷ lục nắm giữ ~4.256 tấn quý 3/2026 vẫn đi cùng giá thấp hơn nhiều đỉnh 1/2026.',
      ],
      sources: [
        { title: 'Dòng tiền đầu tư quý 3/2026 – WGC', url: 'https://www.gold.org/goldhub/research/gold-demand-trends/gold-demand-trends-q3-2026/investment' },
        { title: 'Nắm giữ và dòng tiền ETF vàng – WGC', url: 'https://www.gold.org/goldhub/data/gold-etfs-holdings-and-flows' },
      ],
    },
    {
      id: 'ch4-l8',
      title: 'Báo cáo COT: vị thế của đám đông lớn',
      minutes: 10,
      body: `
<p><strong>COT</strong> (Commitments of Traders) là báo cáo của Ủy ban Giao dịch Hàng hóa Tương lai Mỹ (CFTC), công bố lúc 15:30 giờ Mỹ <strong>thứ Sáu hằng tuần</strong>, phản ánh vị thế các nhóm lớn trên thị trường tương lai COMEX tính đến <strong>thứ Ba</strong> cùng tuần (dữ liệu trễ 3 ngày).</p>

<h3>Các nhóm vị thế</h3>
<ul>
  <li><strong>Commercial (phòng hộ):</strong> công ty mỏ, người tiêu dùng vàng, ngân hàng giao dịch phục vụ khách hàng — họ vào thị trường để phòng rủi ro kinh doanh, không phải để đánh giá hướng đi.</li>
  <li><strong>Non-commercial (đầu cơ lớn):</strong> quỹ đầu tư, hedge fund — nhóm mà thị trường soi kỹ nhất. Vị thế ròng mua (net long) của nhóm này thể hiện cược tăng của tiền lớn.</li>
  <li><strong>Non-reportable (nhỏ lẻ):</strong> tổng hợp các vị thế dưới ngưỡng báo cáo.</li>
</ul>

<h3>Đọc COT đúng cách</h3>
<p>Đừng đọc con số tuyệt đối — hãy so với <strong>khoảng lịch sử vài năm</strong>:</p>
<ul>
  <li><strong>Net long non-commercial ở cực trị cao</strong> (ví dụ 300.000+ hợp đồng khi trung bình vài năm chỉ ~180.000): đám đông lớn đã đặt cược tăng dày, phần "tiền mới" còn lại ít. Khi xu hướng lung lay, chính nhóm này bán ra có thể đẩy giá xuống nhanh — "chỗ leo" đã cạn.</li>
  <li><strong>Net long cực thấp hoặc net short:</strong> đầu cơ đã bán nặng; một tin tốt nhỏ cũng đủ khiến họ mua lại — mức sàn dễ bật.</li>
</ul>
<p>Ví dụ quy mô: 1 hợp đồng COMEX = 100 oz, nên net long 300.000 hợp đồng ≈ 30 triệu oz ≈ ~930 tấn vàng "giấy" do đầu cơ lớn nắm — tương đương khoảng ba tháng sản lượng khai thác toàn cầu. Khi nhóm này rút 100.000 hợp đồng trong vài tuần, tương đương áp lực bán ~310 tấn — lý giải được những đợt giảm 5–10% mà không cần tin xấu.</p>

<h3>COT không phải tín hiệu thời điểm</h3>
<p>Vị thế cực trị có thể <em>cực trị rất lâu</em> trước khi giá quay: khi xu hướng mạnh, quỹ đầu cơ vẫn có thể tăng tiếp vị thế. Hãy dùng COT như <strong>thước đo khí thế đám đông</strong>: cực trị là <em>điều kiện cần</em> cho đảo chiều, chưa đủ. Cần cộng thêm vĩ mô (bài 1–5), dòng tiền (bài 6–7) và kỹ thuật (chương 3) để ra quyết định.</p>

<h3>Thói quen thực hành</h3>
<ul>
  <li>Xem net non-commercial và so percentile 3 năm (nhiều trang tài chính có sẵn biểu đồ).</li>
  <li>Chú ý tốc độ thay đổi: rút 80.000 hợp đồng trong 4 tuần là tín hiệu "đám đông đang rút" rõ hơn mức tuyệt đối.</li>
</ul>

<p><em>Cảnh báo:</em> dữ liệu trễ 3 ngày và không phản ánh trực tiếp dòng ETF spot; đừng dùng COT một mình để "bắt đáy bán đỉnh".</p>
      `,
      keyPoints: [
        'COT (CFTC, công bố thứ Sáu, dữ liệu thứ Ba) chia vị thế COMEX: commercial, non-commercial (đầu cơ lớn) và nhỏ lẻ.',
        'Net long non-commercial ở cực trị cao = đám đông lớn đã đặt cược tăng dày, "chỗ leo" cạn — điều kiện cần (chưa đủ) cho đảo chiều.',
        '1 hợp đồng = 100 oz; 300.000 net long ≈ ~930 tấn; đợt rút 100.000 hợp đồng ≈ áp lực bán ~310 tấn.',
        'COT là thước đo khí thế, không phải tín hiệu thời điểm; vị thế cực trị có thể kéo dài rất lâu trước khi giá quay.',
      ],
      sources: [
        { title: 'Báo cáo COT – CFTC', url: 'https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm' },
      ],
    },
    {
      id: 'ch4-l9',
      title: 'Địa chính trị và khủng hoảng: vàng như bảo hiểm',
      minutes: 10,
      body: `
<p>Chiến tranh, xung đột, khủng hoảng nợ, chế tài — những tin "không ai mong" lại là chất xúc tác mạnh nhất trong ngắn hạn của vàng. Bài này dạy bạn đọc vai trò <em>bảo hiểm</em> của vàng mà không tự lừa mình rằng có thể bắt được mọi cú bật.</p>

<h3>Vì sao vàng bật khi địa chính trị căng?</h3>
<ul>
  <li><strong>Tài sản không chịu chế tài:</strong> vàng không phải cam kết của chính phủ nào; trong chiến tranh hay đóng băng dự trữ, vàng vẫn di chuyển và được chấp nhận (liên hệ bài 6).</li>
  <li><strong>Bảo hiểm rủi ro cực đoan:</strong> quỹ lớn mua vàng phòng kịch bản xấu nhất — chiến tranh lan rộng, dầu tăng vọt, thị trường đóng cửa.</li>
  <li><strong>Kênh lạm phát:</strong> khủng hoảng năng lượng/chuỗi cung ứng đẩy chi phí lên → nhu cầu giữ sức mua bằng vàng tăng.</li>
</ul>

<h3>Đọc ví dụ số: Nga – Ukraine 2022</h3>
<p>Trước ngày 24/2/2022, vàng giao quanh 1.900 USD/oz. Tin Nga tiến vào Ukraine, vàng bật nhanh lên gần <strong>2.070 USD/oz</strong> đầu tháng 3 — tăng khoảng 9% trong chưa đầy hai tuần. Nhưng ngay sau đó, khi hoảng loạn hạ nhiệt và Fed chuẩn bị tăng lãi mạnh, vàng lùi về <strong>khoảng 1.895 USD ngày 16/3</strong> — <em>thấp hơn cả mốc trước khi tin ra</em>. Bài học: phần "premium rủi ro" địa chính trị nổ nhanh rồi xả nhanh, nếu khủng hoảng không đổi được hướng chính sách tiền tệ.</p>
<p>Đợt căng thẳng Trung Đông 2023–2024 cho thấy quy luật tương tự ở quy mô nhỏ: mỗi cú leo căng thẳng đẩy vàng bật vài chục USD trong vài ngày, rồi phần lớn phần bật đó thoát ra khi tình hình hạ nhiệt.</p>
<p>Ví dụ 2026 là trường hợp ngược: chiến sự Mỹ, Israel – Iran nổ ra cuối tháng 2/2026 — vàng tăng vài ngày rồi giảm khoảng 15% trong ba tuần, vì giá dầu đẩy lạm phát và lãi suất lên. Trú ẩn <em>không có nghĩa là luôn tăng khi có chiến tranh</em>.</p>

<h3>Cấu trúc "bảo hiểm"</h3>
<p>Như bảo hiểm nhà: bạn trả phí (vàng đi ngang/giảm trong giai đoạn bình yên) để đổi lấy chỗ trú khi cháy. Với <strong>danh mục dài hạn</strong>, vai trò này là thật. Nhưng với <strong>lệnh phái sinh ngắn hạn</strong>, "mua bảo hiểm" bằng cách nhảy vào đúng phút tin chiến sự là chuyện khác: bạn mua ở đỉnh premium và thường bán lại khi premium thoát ra.</p>

<h3>Kỷ luật khi tin khủng hoảng</h3>
<ul>
  <li>Tin chiến sự có thể ra lúc bất kỳ giờ nào; spread có thể giãn gấp 5–10 lần lúc đêm khuya khi thanh khoản mỏng.</li>
  <li>Tin giả lan rất nhanh trong khủng hoảng — chờ xác nhận từ ít nhất hai nguồn tin lớn trước khi hành động.</li>
  <li>Phần bật "thuần địa chính trị" có xu hướng cho lại phần lớn trong vài tuần nếu lãi suất thực và USD không đổi hướng.</li>
</ul>

<p><em>Cảnh báo:</em> không ai dự báo được chiến tranh; giao dịch theo tin địa chính trị là một trong những hoạt động rủi ro nhất thị trường. Với người mới, vị thế hợp lý là phần vàng dài hạn <em>đã có trước</em> trong danh mục — không phải lệnh phái sinh mở lúc 2 giờ sáng.</p>
      `,
      keyPoints: [
        'Địa chính trị đẩy vàng qua ba kênh: tài sản không chịu chế tài, bảo hiểm rủi ro cực đoan, và lạm phát năng lượng.',
        'Ví dụ Nga–Ukraine 2022: vàng 1.900 → ~2.070 USD/oz trong chưa đầy hai tuần, rồi về ~1.895 ngày 16/3 — premium rủi ro nổ nhanh, xả nhanh.',
        'Ví dụ 2026 (trường hợp ngược): chiến sự Mỹ, Israel – Iran cuối 2/2026, vàng tăng vài ngày rồi giảm khoảng 15% trong ba tuần vì lãi suất lên.',
        'Phần bật "thuần địa chính trị" thường cho lại phần lớn trong vài tuần nếu lãi suất thực và USD không đổi hướng.',
        'Kỷ luật: xác nhận tin từ hai nguồn, cảnh giác spread giãn đêm khuya; người mới nên giữ vàng dài hạn trong danh mục thay vì lệnh phái sinh theo tin.',
      ],
      sources: [
        { title: 'Vàng giảm dù có chiến tranh (3/2026)', url: 'https://www.caixinglobal.com/2026-03-19/gold-falls-despite-war-as-oil-surge-us-yields-weigh-102424545.html' },
      ],
    },
    {
      id: 'ch4-l10',
      title: 'Lịch kinh tế và cách giao dịch quanh tin',
      minutes: 11,
      body: `
<p>Bài tổng hợp của chương: biến mọi thứ đã học thành <strong>quy trình làm việc quanh lịch kinh tế</strong> — thói quen hằng tuần của trader vĩ mô chuyên nghiệp.</p>

<h3>Lịch kinh tế: các mốc cố định của Mỹ</h3>
<table>
  <tr><th>Tin</th><th>Thời điểm</th><th>Ảnh hưởng chính tới vàng</th></tr>
  <tr><td>NFP (việc làm phi nông nghiệp)</td><td>Thường thứ Sáu đầu tiên của tháng, 8:30 giờ Mỹ</td><td>Kỳ vọng lãi suất; biến động mạnh nhất</td></tr>
  <tr><td>CPI</td><td>Giữa tháng, 8:30 giờ Mỹ</td><td>Kỳ vọng lạm phát → lãi suất; biến động mạnh</td></tr>
  <tr><td>PCE / Core PCE</td><td>Cuối tháng, 8:30 giờ Mỹ</td><td>PCE là thước đo mục tiêu 2% của Fed; Core PCE cho thấy xu hướng nền</td></tr>
  <tr><td>FOMC + dot plot</td><td>8 kỳ/năm, 14:00 giờ Mỹ</td><td>Định giá lại toàn bộ đường lãi suất</td></tr>
  <tr><td>PMI, bán lẻ, GDP</td><td>Rải trong tháng</td><td>Sức khỏe kinh tế → kỳ vọng chính sách</td></tr>
  <tr><td>Lời khai chủ tịch Fed</td><td>Vài lần/quý, 10:00 giờ Mỹ</td><td>Giọng điệu hawkish/dovish, không kèm số liệu</td></tr>
</table>
<p>Giờ Mỹ 8:30 ET tương đương 19:30 giờ Việt Nam vào mùa hè (EDT, khoảng tháng 3–11) hoặc 20:30 vào mùa đông (EST, khoảng tháng 11–3); FOMC rơi 01:00 sáng (mùa hè) hoặc 02:00 sáng (mùa đông) hôm sau. Ai giao dịch trong khung này cần quyết định rõ: <em>canh tin hay né tin</em>.</p>

<h3>Quy trình 5 bước trước tin</h3>
<ul>
  <li><strong>Bước 1 — biết giờ tin:</strong> đầu tuần mở lịch kinh tế, đánh dấu mốc lớn (NFP, CPI, FOMC).</li>
  <li><strong>Bước 2 — biết kỳ vọng:</strong> ghi consensus; quyết định của bạn xoay quanh sự bất ngờ, không phải con số tuyệt đối.</li>
  <li><strong>Bước 3 — quyết định giữ hay né:</strong> lệnh ngắn hạn không SL thì đóng trước tin; lệnh có SL thì tính rủi ro theo kịch bản trượt giá 10–20 USD/oz.</li>
  <li><strong>Bước 4 — không mở lệnh mới trong 15 phút quanh công bố:</strong> spread giãn, trượt giá, dữ liệu chưa "chốt".</li>
  <li><strong>Bước 5 — đọc đợt 2:</strong> 15–45 phút sau tin, đọc lại hướng thực sự (kèm chi tiết: lương, core, revisions) rồi mới hành động nếu có thiết lập tốt.</li>
</ul>

<h3>Ví dụ tổng hợp</h3>
<p>Thứ Tư trước CPI, bạn có lệnh Buy 0,1 lot (10 oz) từ 2.650. Consensus là 3,1%. Kế hoạch: SL 2.640 → rủi ro danh nghĩa (2.650 − 2.640) × 10 = 100 USD. Nhưng nếu CPI ra 3,4%, kịch bản trượt giá có thể khớp SL ở 2.637 thay vì 2.640 — lỗ thực tế ~130 USD. Bạn chấp nhận mức đó hay giảm quy mô trước tin? Đó chính là loại quyết định mà phân tích cơ bản đặt lên bàn — trước khi tin ra, không phải sau.</p>

<h3>Những lỗi kinh điển quanh tin</h3>
<ul>
  <li>Nhồi lệnh "bắt đáy" ngay khi nến tin đang chạy — cả hai chiều đều có thể bị quét SL.</li>
  <li>Đọc tin theo tiêu đề, bỏ qua chi tiết (core, lương, revisions) — trong khi đợt 2 thường đi ngược tiêu đề.</li>
  <li>Không kiểm tra lịch kinh tế: giữ lệnh qua FOMC "vì tin tưởng" mà không có SL.</li>
</ul>

<p><em>Cảnh báo:</em> giao dịch quanh tin là kỹ năng nâng cao, cần luyện trên tài khoản mô phỏng (phần Demo và Giả lập của khóa này) trước khi dùng tiền thật. Không có lệnh nào "phải thắng" quanh tin; chỉ có rủi ro được đo trước hay không.</p>
      `,
      keyPoints: [
        'Lịch kinh tế Mỹ có mốc cố định: NFP (thường thứ Sáu đầu tiên), CPI (giữa tháng), PCE / Core PCE (cuối tháng), FOMC 8 kỳ/năm kèm dot plot.',
        'Quy trình 5 bước: biết giờ tin → biết consensus → quyết giữ/né lệnh → không mở lệnh mới trong 15 phút quanh công bố → đọc đợt 2 sau 15–45 phút.',
        'Tính rủi ro lệnh cho kịch bản trượt giá (khoảng cách SL 10 USD/oz có thể trượt thành 13 USD/oz, tức lỗ ~130 USD thay vì 100 USD cho 0,1 lot) — quyết định quy mô trước tin, không phải sau.',
        'Lỗi kinh điển: bắt đáy lúc nến tin chạy, đọc tin theo tiêu đề, quên lịch. Luyện trên mô phỏng trước khi dùng tiền thật.',
      ],
      sources: [
        { title: 'Lịch họp FOMC – Fed', url: 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm' },
      ],
    },
  ],
  quiz: [
    {
      q: 'Lợi suất TIPS 10 năm của Mỹ tăng từ 1,5% lên 2,2% trong vài tuần. Theo quan hệ kinh điển, tác động khuynh hướng tới XAU/USD là gì?',
      options: [
        'Tạo áp lực giảm lên vàng vì chi phí cơ hội của việc giữ vàng tăng',
        'Tạo động lực tăng mạnh vì vàng luôn đi cùng lãi suất',
        'Không ảnh hưởng vì vàng không trả lãi',
        'Chỉ ảnh hưởng khi lạm phát danh nghĩa tăng',
      ],
      answer: 0,
      explain: 'Vàng không trả lãi; lợi suất TIPS 10 năm đo lãi suất thực. Khi nó tăng (1,5% → 2,2%), giữ trái phiếu sinh lời thực nhiều hơn, chi phí cơ hội của vàng tăng nên vàng thường chịu áp lực giảm theo khuynh hướng. Tuy nhiên quan hệ này có giai đoạn yếu đi (2022–2025) do dòng tiền ngân hàng trung ương và ETF.',
    },
    {
      q: 'Dot plot trong báo cáo SEP của FOMC thể hiện điều gì?',
      options: [
        'Giá vàng dự báo của Fed cho năm tới',
        'Dự báo lãi suất liên bang của từng thành viên FOMC; trung vị (median) được thị trường đọc kỹ nhất',
        'Danh mục trái phiếu Fed đang nắm giữ',
        'Mục tiêu lạm phát của từng nước G7',
      ],
      answer: 1,
      explain: 'Mỗi chấm trong dot plot là dự báo lãi suất cuối kỳ của một thành viên FOMC, công bố 4 lần/năm trong SEP (tháng 3, 6, 9, 12). Thị trường so median với kỳ vọng đã định giá trước: chính sự chênh lệch đó (không phải con số tuyệt đối) quyết định phản ứng của USD và vàng.',
    },
    {
      q: 'XAU/USD được báo giá bằng USD. Khi DXY tăng mạnh trong nhiều tuần (các yếu tố khác không đổi), khuynh hướng thường thấy là gì?',
      options: [
        'Vàng tăng cùng DXY vì cả hai đều là tài sản trú ẩn',
        'Vàng không đổi vì DXY không liên quan tới vàng',
        'Vàng chịu áp lực giảm vì USD mạnh thường đi cùng lãi suất thực cao và làm giá vàng bằng USD bị ép xuống',
        'DXY chỉ ảnh hưởng tới EUR/USD, không ảnh hưởng vàng',
      ],
      answer: 2,
      explain: 'Vàng định giá bằng USD nên theo khuynh hướng nghịch DXY. Mốc minh họa: DXY ~114 tháng 9–10/2022 đi cùng vùng đáy vàng ~1.615 USD/oz. Ngoại lệ cần nhớ: trong khủng hoảng thanh khoản (2008, tháng 3/2020), DXY và vàng có thể cùng tăng vọt trong vài ngày.',
    },
    {
      q: 'Thị trường kỳ vọng CPI Mỹ y/y là 3,1%. Thực tế công bố 3,4%. Phản ứng khả dĩ nhất trong phút đầu là gì?',
      options: [
        'Vàng bật tăng vì lạm phát cao luôn tốt cho vàng',
        'USD bật tăng, lợi suất trái phiếu tăng, vàng thường giảm nhanh vài chục USD',
        'Không có phản ứng vì chênh 0,3 điểm % là quá nhỏ',
        'Vàng tăng ngay vì thị trường mua vàng phòng lạm phát lập tức',
      ],
      answer: 1,
      explain: 'Giá phản ứng theo sự bất ngờ so với consensus. CPI "nóng hơn kỳ vọng" khiến thị trường gán xác suất Fed giữ lãi cao hơn → USD và lợi suất tăng, vàng thường rơi nhanh 15–25 USD trong vài phút (con số minh họa). Lưu ý spread giãn và trượt giá quanh giờ công bố.',
    },
    {
      q: 'Trong báo cáo COT, net long non-commercial của vàng COMEX đang ở mức cực trị cao so với 3 năm gần nhất. Cách đọc đúng là gì?',
      options: [
        'Chắc chắn giá sẽ giảm ngay trong tuần sau',
        'Đây là tín hiệu mua theo đám đông thông minh ngay lập tức',
        'Đám đông lớn đã đặt cược tăng dày, lực mua mới cạn — đó là điều kiện cần (chưa đủ) cho đảo chiều, cần cộng thêm yếu tố khác',
        'COT không có ý nghĩa gì với vàng',
      ],
      answer: 2,
      explain: 'Net long cực trị cao nghĩa là quỹ đầu cơ lớn đã nắm cược tăng rất dày (mỗi hợp đồng 100 oz; 300.000 hợp đồng ≈ ~930 tấn). Lúc đó lực mua mới ít, và nếu xu hướng lung lay, chính nhóm này bán ra sẽ đẩy giá xuống nhanh. Nhưng vị thế cực trị có thể kéo dài rất lâu trước khi giá quay — COT là thước đo khí thế, không phải tín hiệu thời điểm.',
    },
    {
      q: 'Bạn giữ lệnh Buy 0,1 lot XAU/USD và tối mai có tin CPI. Nguyên tắc an toàn nào đúng nhất?',
      options: [
        'Không cần SL vì CPI thường ra đúng kỳ vọng',
        'Đặt SL trước và tính rủi ro cho kịch bản trượt giá; không mở lệnh mới trong 15 phút quanh công bố; chờ đợt 2 (15–45 phút sau tin) trước khi hành động',
        'Mở thêm lệnh cùng hướng để gỡ lỗ nếu tin ra ngược dự kiến',
        'Vào lệnh mới đúng giây tin công bố để tận dụng biến động mạnh',
      ],
      answer: 1,
      explain: 'Quanh tin lớn (CPI, NFP, FOMC), spread giãn và trượt giá có thể khiến SL đặt ở 2.640 khớp ở 2.637. Kỷ luật chuẩn: SL đặt trước, quy mô tính cho trượt giá 10–20 USD/oz, không mở lệnh mới trong 15 phút quanh công bố, và đọc "đợt 2" sau 15–45 phút khi thị trường tiêu hóa chi tiết (core, lương, revisions).',
    },
  ],
};
