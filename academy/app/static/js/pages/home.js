import { loadProgress } from '../storage.js';

const STEPS = [
  { n: 1, title: 'Nền tảng về vàng', desc: 'Vì sao vàng giữ giá, các loại vàng, đơn vị đo: oz, lượng, chỉ và cách quy đổi.' },
  { n: 2, title: 'Cơ chế thị trường', desc: 'Spread, pip, lot, đòn bẩy, margin, swap và các phiên giao dịch trên thế giới.' },
  { n: 3, title: 'Phân tích kỹ thuật', desc: 'Nến, xu hướng, hỗ trợ/kháng cự, MA/EMA, RSI, MACD, Bollinger, ATR, Fibonacci, đa khung.' },
  { n: 4, title: 'Phân tích cơ bản', desc: 'Lãi suất thực, Fed/FOMC, DXY, CPI, NFP, ngân hàng trung ương mua vàng, dòng tiền ETF.' },
  { n: 5, title: 'Quản lý rủi ro & tâm lý', desc: 'Quản trị vốn, cắt lỗ, giới hạn rủi ro mỗi lệnh, kỷ luật và kiểm soát cảm xúc.' },
  { n: 6, title: 'Xây kế hoạch giao dịch', desc: 'Từ kiến thức tới kế hoạch cụ thể: khi nào vào lệnh, bao nhiêu vốn, khi nào thoát.' },
];

const AREAS = [
  { href: '#/hoc', mark: 'H', title: 'Học', desc: 'Lộ trình 6 chương, mỗi chương có bài học ngắn và bài kiểm tra cuối chương.' },
  { href: '#/theo-doi', mark: 'T', title: 'Theo dõi', desc: 'Giá vàng thế giới, danh mục vàng nắm giữ, nhật ký giao dịch và cảnh báo giá.' },
  { href: '#/demo', mark: 'D', title: 'Demo huấn luyện', desc: 'Giao dịch giấy theo từng nến với tài khoản ảo, đặt SL/TP và tổng kết lỗi kỷ luật sau mỗi phiên.' },
  { href: '#/phan-tich', mark: 'P', title: 'Phân tích', desc: 'Biểu đồ giá thật XAU/USD với MA, EMA, Bollinger, RSI, MACD; xem lại được một ngày giờ trong quá khứ.' },
  { href: '#/luyen-tin-hieu', mark: 'L', title: 'Luyện tín hiệu', desc: 'Đề cắt từ lịch sử giá thật, chọn Mua/Bán/Đứng ngoài, chấm điểm đọc mẫu và kết quả thật theo R.' },
  { href: '#/gia-lap', mark: 'G', title: 'Giả lập', desc: 'Các tình huống thị trường thực chiến từ dễ tới siêu kỳ lạ, có rút kinh nghiệm.' },
  { href: '#/su-kien', mark: 'S', title: 'Sự kiện', desc: 'Dòng thời gian các sự kiện lớn tác động tới giá vàng, kèm % thay đổi thật, cao/thấp và nguồn.' },
  { href: '#/huyen-thoai', mark: 'H', title: 'Huyền thoại', desc: 'Chuyện trader nổi tiếng với vàng: bài học, cách áp dụng và phép thử trên giá vàng thật.' },
];

function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export async function render(root) {
  const progress = loadProgress();
  const doneIds = new Set(Object.keys(progress).filter((k) => progress[k] === true));

  let chapters = null;
  try {
    const mod = await import('../lessons-data.js');
    if (Array.isArray(mod.CHAPTERS) && mod.CHAPTERS.length) chapters = mod.CHAPTERS;
  } catch (err) {
    chapters = null;
  }

  let total = 0;
  let done = 0;
  let nextLesson = null;
  if (chapters) {
    const lessons = chapters.flatMap((c) => (Array.isArray(c.lessons) ? c.lessons : []));
    total = lessons.length;
    done = lessons.filter((l) => doneIds.has(l.id)).length;
    nextLesson = lessons.find((l) => !doneIds.has(l.id)) || null;
  }
  const percent = total ? Math.round((done / total) * 100) : 0;

  const statLessons = total ? `<div class="stat-chip"><b>${total}</b>bài học</div>` : '';
  const statDone = total
    ? `<div class="stat-chip"><b>${percent}%</b>hoàn thành</div>`
    : `<div class="stat-chip"><b>${done}</b>bài đã hoàn thành</div>`;

  const progressBlock = total
    ? `
      <div class="progress" role="progressbar" aria-valuenow="${percent}" aria-valuemin="0" aria-valuemax="100">
        <div class="progress-fill" style="width:${percent}%"></div>
      </div>
      <p class="muted small">Bạn đã hoàn thành <strong>${done}/${total}</strong> bài học (${percent}%).</p>
      ${
        done === total
          ? '<p class="badge green">Chúc mừng! Bạn đã hoàn thành toàn bộ chương trình.</p>'
          : nextLesson
            ? `<p class="small">Bài tiếp theo: <a href="#/hoc/${encodeURIComponent(nextLesson.id)}">${escapeHtml(nextLesson.title)}</a></p>`
            : ''
      }`
    : `<p class="muted">Bạn đã hoàn thành <strong>${done}</strong> bài học. Nội dung chương trình đang được cập nhật, hãy quay lại sau.</p>`;

  root.innerHTML = `
    <div class="stack">
      <section class="hero">
        <h1>Gold Academy</h1>
        <p>Lộ trình học đầu tư và giao dịch vàng (XAU/USD và vàng vật chất) dành cho người mới:
        đi từ khái niệm cơ bản, phân tích thị trường, tới luyện phản xạ qua demo và tình huống
        thực chiến. Biểu đồ, sự kiện và bài luyện đều dùng <strong>giá thật XAU/USD</strong> với
        khoảng ngày ghi rõ; <strong>tài khoản giao dịch vẫn là tài khoản ảo</strong>; giá trên
        thanh trên cùng là giá thật.</p>
        <p><span class="badge gold">Tài khoản ảo — mang tính giáo dục, không phải khuyến nghị đầu tư</span></p>
        <div class="hero-stats">
          <div class="stat-chip"><b>6</b>chương</div>
          ${statLessons}
          ${statDone}
        </div>
      </section>

      <section>
        <div class="section-head">
          <h2>Lộ trình 6 bước</h2>
          <span class="muted">Học theo thứ tự để nền tảng chắc nhất</span>
        </div>
        <ol class="roadmap">
          ${STEPS.map(
            (s) => `
          <li>
            <span class="step-num" aria-hidden="true">${s.n}</span>
            <div>
              <div class="step-title">${escapeHtml(s.title)}</div>
              <p class="step-desc">${escapeHtml(s.desc)}</p>
            </div>
          </li>`
          ).join('')}
        </ol>
        <p style="margin-top:12px"><a class="btn primary" href="#/hoc">Bắt đầu học</a></p>
      </section>

      <section>
        <div class="section-head">
          <h2>Khu học tập</h2>
          <span class="muted">Chọn khu phù hợp với mục tiêu hôm nay</span>
        </div>        <div class="grid-cards">
          ${AREAS.map(
            (a) => `
          <a class="card" href="${a.href}">
            <span class="card-mark" aria-hidden="true">${a.mark}</span>
            <h3>${escapeHtml(a.title)}</h3>
            <p>${escapeHtml(a.desc)}</p>
          </a>`
          ).join('')}
        </div>
      </section>

      <section class="panel">
        <div class="section-head">
          <h2>Tiến độ học tập</h2>
          <span class="muted">Được lưu trong trình duyệt của bạn</span>
        </div>
        ${progressBlock}
        <p class="disclaimer">Mọi số liệu trên trang này mang tính giáo dục, không phải khuyến nghị đầu tư.</p>
      </section>
    </div>`;
}
