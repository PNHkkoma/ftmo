// Ô giải thích một lệnh đã đóng: gọi POST /api/explain rồi render kết quả
// theo bố cục trong THIET-KE-V2.md. Dùng chung cho Demo và Giả lập tình huống.

import { api, errorMessage, formatVNDate, formatVNTime, formatVNDateTime, formatVNDateTimeFull, shortDomain } from './api.js';
import { findLesson } from './lessons-data.js';

const TIMEFRAMES = new Set(['M15', 'H1', 'H4', 'D1']);

// reason của engine -> reason theo hợp đồng /api/explain.
const REASON_MAP = {
  sl: 'sl',
  sl_gap: 'sl',
  tp: 'tp',
  manual: 'manual',
  stop_out: 'stopout',
  stopout: 'stopout',
  ket_thuc: 'end',
  end: 'end',
};

const VERDICT_BADGE = {
  avoidable: 'badge red',
  market: 'badge gold',
  normal: 'badge',
  good_win: 'badge green',
  lucky_win: 'badge gold',
  flat: 'badge',
};

const GROUP_INFO = {
  market: { label: 'Thị trường', badge: 'badge gold' },
  avoidable: { label: 'Có thể tránh', badge: 'badge red' },
  normal: { label: 'Bình thường', badge: 'badge' },
  info: { label: 'Lưu ý', badge: 'badge' },
};

export function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function num(v) {
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

export function groupInfo(group) {
  return GROUP_INFO[group] || GROUP_INFO.info;
}

export function verdictBadgeClass(code) {
  return VERDICT_BADGE[code] || 'badge';
}

export function formatMove(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return null;
  const sign = n > 0 ? '+' : n < 0 ? '−' : '';
  return `${sign}${new Intl.NumberFormat('vi-VN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Math.abs(n))}`;
}

/**
 * Hàm thuần: dựng payload cho POST /api/explain từ một lệnh đã đóng của engine.
 * now: epoch giây của nến hiện tại khi phiên còn chạy (tùy chọn) — có `now` thì
 * payload gửi kèm để máy chủ giấu tin chưa công bố và diễn biến tương lai;
 * phiên đã kết thúc (now bỏ trống) thì không gửi trường này.
 * Trả về null nếu thiếu dữ liệu bắt buộc (side, giá/giờ vào–ra, khung hợp lệ).
 */
export function buildExplainPayload(trade, timeframe, now) {
  if (!trade || typeof trade !== 'object' || !TIMEFRAMES.has(timeframe)) return null;
  if (trade.side !== 'buy' && trade.side !== 'sell') return null;
  const entry = num(trade.entry ?? trade.openPrice);
  const exit = num(trade.exit ?? trade.closePrice);
  const entryTime = num(trade.entry_time ?? trade.openTime);
  const exitTime = num(trade.exit_time ?? trade.closeTime);
  if (entry === null || exit === null || entryTime === null || exitTime === null) return null;
  const sl = num(trade.sl);
  const tp = num(trade.tp);
  const payload = {
    timeframe,
    side: trade.side,
    entry_time: Math.round(entryTime),
    exit_time: Math.round(exitTime),
    entry,
    exit,
    sl: sl !== null && sl > 0 ? sl : null,
    tp: tp !== null && tp > 0 ? tp : null,
    reason: REASON_MAP[trade.reason] || 'manual',
  };
  if (nowActive(now)) payload.now = Math.round(Number(now));
  return payload;
}

function extLink(href, text) {
  return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(text)}</a>`;
}

/** Chuẩn hóa chuỗi để so sánh nội dung: bỏ hoa/thường, dấu câu và khoảng trắng thừa. */
function normText(s) {
  return String(s || '')
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s%]/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Epoch giây từ chuỗi ISO UTC ("2013-04-12T12:00Z") hoặc số; null nếu sai. */
function isoToEpoch(v) {
  if (v === null || v === undefined || v === '') return null;
  if (typeof v === 'number' && Number.isFinite(v)) return Math.floor(v);
  const n = Number(v);
  if (String(v).trim() !== '' && Number.isFinite(n)) return Math.floor(n);
  const ms = Date.parse(String(v));
  return Number.isFinite(ms) ? Math.floor(ms / 1000) : null;
}

/* Yếu tố nói về diễn biến SAU khi thoát lệnh — chỉ mở khi phiên đã kết thúc. */
const FUTURE_FACTOR_CODES = new Set(['swept_then_right']);

/* `now` được coi là còn hiệu lực chỉ khi là số thật (null/''/undefined = phiên đã kết thúc). */
function nowActive(now) {
  return now !== null && now !== undefined && now !== '' && Number.isFinite(Number(now));
}

/**
 * Hàm thuần: chọn nội dung hiển thị của một mục news theo mốc `now`.
 * now: epoch giây của nến hiện tại trong phiên; bỏ trống/null = phiên đã kết thúc.
 * Khi phiên còn chạy (`now` có giá trị) mà sự kiện chưa kết thúc (`to` > now)
 * thì chỉ được hiện câu trung tính `flash` — `body`/`experts`/`sources` có thể
 * tiết lộ diễn biến giá về sau nên phải ẩn.
 * Trả về { flash, body, experts, sources, locked }:
 * - flash: câu trung tính (thiếu `flash` thì lùi về `title`);
 * - locked = true: chỉ được hiện flash, kèm dòng nhỏ hẹn mở sau;
 * - locked = false: hiện đủ flash, body, experts, sources.
 */
export function newsView(item, now) {
  const it = item && typeof item === 'object' ? item : {};
  const flash = String(it.flash || '').trim() || String(it.title || '').trim();
  const toEpoch = isoToEpoch(it.to);
  const locked = nowActive(now) && toEpoch !== null && toEpoch > Number(now);
  return {
    flash,
    body: locked ? '' : String(it.body || ''),
    experts: locked ? [] : Array.isArray(it.experts) ? it.experts.filter((x) => x && typeof x === 'object') : [],
    sources: locked ? [] : Array.isArray(it.sources) ? it.sources.filter((u) => typeof u === 'string' && u) : [],
    locked,
  };
}

/**
 * Hàm thuần: lọc yếu tố "Vì sao" theo mốc `now` của phiên. Khi phiên còn chạy
 * (`now` có giá trị) thì ẩn các yếu tố nói về tương lai (swept_then_right —
 * "bị quét cắt lỗ rồi giá đi đúng" chỉ biết sau khi phiên hết); ngược lại giữ
 * nguyên danh sách.
 */
export function filterFactorsForNow(factors, now) {
  const list = Array.isArray(factors) ? factors : [];
  if (!nowActive(now)) return list.slice();
  return list.filter((f) => !(f && typeof f === 'object' && FUTURE_FACTOR_CODES.has(f.code)));
}

/**
 * (a) Lọc các yếu tố trùng nội dung với verdict (lặp gần như nguyên văn):
 * trùng tiêu đề, hoặc text của yếu tố nằm gọn trong text verdict (hoặc ngược lại).
 * Chỉ giữ lại các yếu tố KHÁC — nếu không còn gì thì mục "Vì sao" được ẩn.
 */
export function filterFactorsLikeVerdict(factors, verdict) {
  const list = Array.isArray(factors) ? factors : [];
  const vTitle = normText(verdict && verdict.title);
  const vText = normText(verdict && verdict.text);
  if (!vTitle && !vText) return list.slice();
  const out = [];
  for (const f of list) {
    if (!f || typeof f !== 'object') continue;
    const fTitle = normText(f.title);
    const fText = normText(f.text);
    if (vTitle && fTitle && fTitle === vTitle) continue;
    const dupByText =
      (vText && fText && fText.length >= 15 && vText.includes(fText)) ||
      (vText && fText && vText.length >= 15 && fText.includes(vText)) ||
      (vText && fTitle && fTitle.length >= 15 && vText.includes(fTitle));
    if (dupByText) continue;
    out.push(f);
  }
  return out;
}

/* Tên nước tiếng Việt cho mã lịch kinh tế phổ biến; mã lạ giữ nguyên. */
const COUNTRY_VI = {
  US: 'Mỹ',
  EU: 'Khu vực euro',
  EMU: 'Khu vực euro',
  GB: 'Anh',
  UK: 'Anh',
  JP: 'Nhật',
  CN: 'Trung Quốc',
  CA: 'Canada',
  AU: 'Úc',
  NZ: 'New Zealand',
  CH: 'Thụy Sĩ',
  DE: 'Đức',
  FR: 'Pháp',
  KR: 'Hàn Quốc',
  IN: 'Ấn Độ',
  BR: 'Brazil',
  RU: 'Nga',
};

/** (f) Tên nước hiển thị cho một mục tin: ưu tiên country_name, fallback bảng mã phổ biến. */
export function countryLabel(ev) {
  if (!ev || typeof ev !== 'object') return '';
  const direct = ev.country_name ?? ev.countryName;
  if (typeof direct === 'string' && direct.trim()) return direct.trim();
  const code = String(ev.country || '').trim().toUpperCase();
  if (!code) return '';
  return COUNTRY_VI[code] || code;
}

/** Độ quan trọng của một mục tin: impact cao hơn đứng trước, có số thực tế hơn thiếu. */
function eventImportance(ev) {
  let score = Number(ev && ev.impact) || 0;
  if (ev && ev.actual !== null && ev.actual !== undefined && String(ev.actual).trim() !== '') score += 0.5;
  return score;
}

/**
 * (b) Gom các tin cùng mốc thời gian hiển thị thành nhóm: tin quan trọng nhất
 * (impact cao, đã có số thực tế) làm tin chính, còn lại là tin phụ hiện nhỏ ngay dưới.
 * timeOf(ev) trả chuỗi mốc thời gian dùng làm khóa nhóm; nhóm giữ thứ tự danh sách đầu vào.
 */
export function groupEventsByTime(events, timeOf) {
  const groups = [];
  const byKey = new Map();
  for (const ev of events || []) {
    if (!ev || typeof ev !== 'object') continue;
    const key = typeof timeOf === 'function' ? String(timeOf(ev) || '') : '';
    const found = byKey.get(key);
    if (!found) {
      const group = { key, primary: ev, rest: [] };
      groups.push(group);
      byKey.set(key, group);
      continue;
    }
    if (eventImportance(ev) > eventImportance(found.primary)) {
      found.rest.unshift(found.primary);
      found.primary = ev;
    } else {
      found.rest.push(ev);
    }
  }
  return groups;
}

/** Số thực tế/kỳ trước/gold_move của một mục tin; thiếu thực tế thì nói rõ. */
function eventNums(ev) {
  const parts = [];
  if (ev.actual === null || ev.actual === undefined || String(ev.actual).trim() === '') {
    parts.push('Thực tế: không có trong dữ liệu');
  } else {
    parts.push(`Thực tế ${escapeHtml(ev.actual)}`);
  }
  if (ev.previous !== null && ev.previous !== undefined && String(ev.previous).trim() !== '') {
    parts.push(`Kỳ trước ${escapeHtml(ev.previous)}`);
  }
  const move = formatMove(ev.gold_move);
  if (move) parts.push(`vàng đi ${move} USD trong nến đó`);
  return parts.length ? ` <span class="ex-event-nums">(${parts.join(' · ')})</span>` : '';
}

function renderVerdict(data) {
  const v = data.verdict || {};
  const badge = verdictBadgeClass(v.code);
  const title = v.title || v.label || '';
  const text = v.text || '';
  return `
    <div class="ex-verdict">
      <p class="ex-verdict-badge"><span class="${badge}">${escapeHtml(v.label || '')}</span></p>
      ${title ? `<h3 class="ex-verdict-title">${escapeHtml(title)}</h3>` : ''}
      ${text ? `<p class="ex-verdict-text">${escapeHtml(text)}</p>` : ''}
    </div>`;
}

function renderFactors(data, options = {}) {
  /* (a) Bỏ yếu tố trùng nội dung với verdict; không còn yếu tố nào thì ẩn mục "Vì sao".
     (now) Phiên còn chạy thì ẩn thêm yếu tố nói về tương lai (swept_then_right). */
  const factors = filterFactorsForNow(filterFactorsLikeVerdict(data.factors, data.verdict), options.now);
  if (!factors.length) return '';
  const items = factors
    .map((f) => {
      const g = groupInfo(f.group);
      return `<li class="ex-factor">
        <span class="${g.badge} ex-group">${g.label}</span>
        <span class="ex-factor-body"><strong>${escapeHtml(f.title || '')}</strong>${f.text ? ` — ${escapeHtml(f.text)}` : ''}</span>
      </li>`;
    })
    .join('');
  return `<div class="ex-section"><h4>Vì sao</h4><ul class="ex-factors">${items}</ul></div>`;
}

function renderKeyBar(data, options) {
  const kb = data.key_bar || {};
  const bits = [];
  if (Number.isFinite(Number(kb.t))) bits.push(escapeHtml(formatVNDateTimeFull(kb.t)));
  if (Number.isFinite(Number(kb.range))) bits.push(`biên ${escapeHtml(fmt2(kb.range))} USD`);
  if (Number.isFinite(Number(kb.shock))) bits.push(`gấp ${escapeHtml(fmt1(kb.shock))} lần nến bình thường`);
  if (Number.isFinite(Number(kb.move))) bits.push(`mức giá đi mạnh nhất ${escapeHtml(fmt2(Math.abs(Number(kb.move))))} USD`);
  const btn =
    typeof options.onShowBar === 'function' && Number.isFinite(Number(kb.t))
      ? `<button type="button" class="btn small js-ex-showbar">Xem trên biểu đồ</button>`
      : '';
  if (!bits.length && !btn) return '';
  return `<div class="ex-section ex-keybar"><h4>Nến then chốt</h4><p>${bits.join(' · ')}</p>${btn}</div>`;
}

function renderEventsSection(data, options = {}) {
  const events = Array.isArray(data.events) ? data.events : [];
  /* (f) Lệnh kéo dài hơn một ngày thì tin hiện cả ngày, không chỉ giờ. */
  const showDate = Boolean(options.fullDate);
  const timeOf = (ev) => {
    const t = Number(ev && ev.t);
    if (!Number.isFinite(t)) return '';
    return showDate ? formatVNDateTime(t) : formatVNTime(t);
  };
  let body;
  if (!events.length) {
    body = `<p class="muted small">Kho tin không ghi nhận tin lớn nào trong lúc bạn giữ lệnh.</p>`;
  } else {
    /* (b) Tin cùng giờ gộp một nhóm: tin quan trọng nhất hiện đầy đủ, tin phụ nhỏ dưới. */
    const groups = groupEventsByTime(events, timeOf);
    const lines = groups
      .map((group) => {
        const ev = group.primary;
        const country = countryLabel(ev);
        const time = group.key ? `<span class="ex-event-time">${escapeHtml(group.key)}${country ? ` · ${escapeHtml(country)}` : ''} · </span>` : '';
        const subs = group.rest
          .map(
            (sub) =>
              `<div class="ex-event-sub">${escapeHtml(sub.title || '')}${eventNums(sub)}</div>`
          )
          .join('');
        return `<li class="ex-event">${time}${escapeHtml(ev.title || '')}${eventNums(ev)}${subs}</li>`;
      })
      .join('');
    body = `<ul class="ex-events">${lines}</ul>
      <p class="muted small ex-cov-note">Trang không có mức dự báo đồng thuận của thị trường nên chỉ ghi số thực tế và kỳ trước.</p>`;
  }
  const cov = data.coverage || {};
  const covNote =
    cov.has_calendar === false
      ? '<p class="muted small ex-cov-note">Kho lịch kinh tế chưa có dữ liệu cho khoảng thời gian này.</p>'
      : '';
  return `<details class="ex-details js-ex-details"><summary>Tin trong lúc giữ lệnh</summary>${body}${covNote}</details>`;
}

function renderNewsSection(data, options = {}) {
  const news = Array.isArray(data.news) ? data.news : [];
  if (!news.length) return '';
  const blocks = news
    .map((item) => {
      /* (now) Phiên còn chạy mà sự kiện chưa kết thúc thì chỉ hiện câu trung
         tính `flash`; body/experts/sources mở khi phiên kết thúc. */
      const view = newsView(item, options.now);
      const lockNote = view.locked
        ? `<p class="muted small ex-news-lock">Phần diễn biến và ý kiến chuyên gia sẽ mở khi phiên kết thúc.</p>`
        : '';
      const experts = view.experts
        .map((ex) =>
          ex && (ex.view || ex.who)
            ? `<p class="ex-expert small">${ex.who ? `<strong>${escapeHtml(ex.who)}</strong>: ` : ''}${escapeHtml(
                ex.view || ''
              )}${ex.url ? ` — ${extLink(ex.url, shortDomain(ex.url))}` : ''}</p>`
            : ''
        )
        .join('');
      const sources = view.sources
        .filter((u) => typeof u === 'string' && u)
        .map((u) => `<li>${extLink(u, shortDomain(u))}</li>`)
        .join('');
      return `<article class="ex-news-item">
        <h4>${escapeHtml(view.flash || '')}</h4>
        ${view.body ? `<p>${escapeHtml(view.body)}</p>` : ''}
        ${experts}
        ${sources ? `<ul class="ex-news-sources">${sources}</ul>` : ''}
        ${lockNote}
      </article>`;
    })
    .join('');
  return `<details class="ex-details js-ex-details"><summary>Chuyện gì xảy ra lúc đó</summary>${blocks}</details>`;
}

function fmtSigned(v, digits = 2) {
  const n = Number(v);
  if (!Number.isFinite(n)) return null;
  const sign = n > 0 ? '+' : n < 0 ? '−' : '';
  return `${sign}${new Intl.NumberFormat('vi-VN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Math.abs(n))}`;
}

function fmt2(v) {
  return new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(
    Number(v)
  );
}

function fmt1(v) {
  return new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(
    Number(v)
  );
}

function macroLine(name, unitSuffix, point, changeDigits) {
  const p = point || {};
  const value = p.value === null || p.value === undefined ? '—' : `${fmt2(p.value)}${unitSuffix}`;
  const change = fmtSigned(p.change, changeDigits);
  const changeText = change === null ? '' : ` (${change} so với 5 số liệu trước)`;
  /* (d) Ngày số liệu kiểu Việt Nam: "13/11/2023" thay cho "2023-11-13". */
  const date = p.date ? `, số liệu ngày ${escapeHtml(formatVNDate(p.date) || String(p.date))}` : '';
  return `<li><strong>${name}:</strong> ${escapeHtml(value)}${escapeHtml(changeText)}${date}</li>`;
}

function renderMacroSection(data) {
  const macro = data.macro || {};
  if (!macro.real_yield && !macro.dxy) return '';
  const items = [
    macroLine('Lợi suất trái phiếu Mỹ điều chỉnh lạm phát (10 năm)', '%', macro.real_yield, 2),
    macroLine('Chỉ số sức mạnh USD (DTWEXBGS)', '', macro.dxy, 1),
  ];
  return `<details class="ex-details js-ex-details"><summary>Bối cảnh</summary><ul class="ex-macro">${items.join(
    ''
  )}</ul></details>`;
}

function renderBaseRateSection(data) {
  const base = data.base_rate;
  if (!base || typeof base !== 'object') {
    return `<details class="ex-details js-ex-details"><summary>So với vào lệnh ngẫu nhiên</summary>
      <p class="muted small">Phép so sánh chỉ chạy khi lệnh có cả cắt lỗ và chốt lời.</p></details>`;
  }
  const n = Number(base.n) || 0;
  if (n <= 0) {
    return `<details class="ex-details js-ex-details"><summary>So với vào lệnh ngẫu nhiên</summary>
      <p class="muted small">Chưa đủ mẫu lịch sử để so sánh với cách vào này.</p></details>`;
  }
  const sl = Math.max(0, Number(base.sl_first_pct) || 0);
  const tp = Math.max(0, Number(base.tp_first_pct) || 0);
  const rest = Math.max(0, 100 - sl - tp);
  return `<details class="ex-details js-ex-details"><summary>So với vào lệnh ngẫu nhiên</summary>
    <div class="ex-bar" role="img" aria-label="Chạm cắt lỗ trước ${sl}%, chạm chốt lời trước ${tp}% trên ${n} mẫu">
      <span class="ex-bar-sl" style="width:${sl}%"></span><span class="ex-bar-tp" style="width:${tp}%"></span><span class="ex-bar-rest" style="width:${rest}%"></span>
    </div>
    <p class="small ex-bar-legend">
      <span class="ex-dot ex-dot-sl"></span>Chạm SL trước ${escapeHtml(fmt1(sl))}%
      <span class="ex-dot ex-dot-tp"></span>Chạm TP trước ${escapeHtml(fmt1(tp))}%
      ${rest > 0.05 ? `<span class="ex-dot ex-dot-rest"></span>Chưa chạm cả hai ${escapeHtml(fmt1(rest))}%` : ''}
      — trên <strong>${n}</strong> lệnh vào ngẫu nhiên cùng kiểu, cùng khung.
    </p>
  </details>`;
}

function renderLessonsSection(data) {
  const ids = Array.isArray(data.lessons) ? data.lessons : [];
  if (!ids.length) return '';
  const links = ids
    .map((id) => {
      const lesson = findLesson(id);
      const title = lesson && lesson.title ? lesson.title : id;
      return `<li><a href="#/hoc/${encodeURIComponent(id)}">${escapeHtml(title)}</a></li>`;
    })
    .join('');
  return `<div class="ex-section ex-lessons"><h4>Học lại</h4><ul>${links}</ul></div>`;
}

function renderError(container, message, retry) {
  container.innerHTML = `
    <div class="ex-error">
      <p class="form-error">${escapeHtml(message)}</p>
      ${retry ? '<button type="button" class="btn small js-ex-retry">Thử lại</button>' : ''}
    </div>`;
  const btn = container.querySelector('.js-ex-retry');
  if (btn && retry) btn.addEventListener('click', retry);
}

/**
 * Render ô giải thích cho một lệnh đã đóng vào container.
 * options: { onShowBar(barT), isCancelled(), now } — onShowBar (nếu có) hiện nút
 * "Xem trên biểu đồ" ở mục nến then chốt; isCancelled dùng để bỏ kết quả cũ
 * khi đã có yêu cầu giải thích mới hơn cho cùng một ô; now là epoch giây của
 * nến hiện tại trong phiên phát lại — khi còn `now`, mục news chỉ hiện câu
 * trung tính `flash` (kèm dòng hẹn mở sau khi phiên kết thúc), yếu tố
 * swept_then_right bị ẩn, và phần `after` (diễn biến sau khi thoát lệnh) cũng
 * chỉ được mở khi hết `now`. Bỏ trống `now` = phiên đã kết thúc, hiện đầy đủ.
 * Trả về dữ liệu trả về từ API, hoặc null khi lỗi/thiếu dữ liệu/bị hủy.
 */
export async function renderExplain(container, trade, timeframe, options = {}) {
  const opts = options || {};
  /* (now) Phiên còn chạy thì gửi kèm mốc nến hiện tại để máy chủ chặn lộ tin
     chưa công bố; phiên đã kết thúc (now rỗng) thì không gửi. */
  const payload = buildExplainPayload(trade, timeframe, opts.now);
  if (!payload) {
    renderError(container, 'Không đủ dữ liệu lệnh để giải thích.');
    return null;
  }
  const cancelled = () => typeof opts.isCancelled === 'function' && opts.isCancelled();
  container.innerHTML = '<p class="ex-loading muted small">Đang giải thích lệnh…</p>';
  let data;
  try {
    data = await api.explain(payload);
  } catch (err) {
    console.error(err);
    if (cancelled()) return null;
    renderError(container, errorMessage(err), () => {
      renderExplain(container, trade, timeframe, opts);
    });
    return null;
  }
  if (cancelled()) return null;
  if (!data || typeof data !== 'object') {
    renderError(container, 'Phản hồi giải thích không hợp lệ.');
    return null;
  }
  const openDetails = data.verdict && data.verdict.code === 'market';
  /* (f) Lệnh giữ quá một ngày: các tin hiển thị kèm cả ngày (dd/mm/yyyy hh:mm). */
  const longTrade =
    Number.isFinite(payload.entry_time) &&
    Number.isFinite(payload.exit_time) &&
    payload.exit_time - payload.entry_time > 86400;
  container.classList.add('explain-panel');
  container.innerHTML = `
    ${renderVerdict(data)}
    ${renderFactors(data, opts)}
    ${renderKeyBar(data, opts)}
    ${renderEventsSection(data, { fullDate: longTrade })}
    ${renderNewsSection(data, opts)}
    ${renderMacroSection(data)}
    ${renderBaseRateSection(data)}
    ${renderLessonsSection(data)}`;
  if (openDetails) {
    for (const d of container.querySelectorAll('.js-ex-details')) d.open = true;
  }
  const showBar = container.querySelector('.js-ex-showbar');
  if (showBar) {
    showBar.addEventListener('click', () => {
      const t = Number(data.key_bar && data.key_bar.t);
      if (Number.isFinite(t) && typeof opts.onShowBar === 'function') opts.onShowBar(t);
    });
  }
  return data;
}
