// Dòng sự kiện phát lại: lịch kinh tế hiện trước dạng "Sắp có" (kèm kỳ trước và
// đếm số nến), kết quả thật chỉ hiện khi nến chứa tin đã đóng; tin bất ngờ
// (news) chỉ hiện khi phát lại tới nến đầu tiên có giờ mở >= `reveal` của tin
// (không phải `from`), và nội dung là câu trung tính `flash` vì `title`/`body`
// có thể tiết lộ diễn biến giá về sau. Mục lịch ưu tiên các trường có cấu trúc
// backend trả (title/actual/previous/gold_move); thiếu mới tách text. Phần
// "Vàng … trong nến đó" chỉ hiện khi có gold_move thật (không hiện 0,00).
// Trang không có mức dự báo đồng thuận của thị trường nên chỉ ghi số thực tế và
// kỳ trước. Feed tách hai khối: "Sắp tới" (gần nhất trước) và "Đã xảy ra" (mới
// nhất trước); tin cùng giờ gộp một nhóm (tin quan trọng nhất hiện đầy đủ, tin
// phụ cỡ nhỏ ngay dưới); giờ hiện kèm cả ngày (dd/mm/yyyy hh:mm). Tối đa 12 mục.

const MAX_ITEMS = 12;
const AHEAD_BARS = 24;

export function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

const numFmt = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function fmtMove(v) {
  if (v === null || v === undefined || v === '') return '';
  const n = Number(v);
  if (!isFinite(n)) return '';
  return `${n > 0 ? '+' : n < 0 ? '−' : ''}${numFmt.format(Math.abs(n))}`;
}

/**
 * Tách text sự kiện lịch do backend tự soạn ("Tiêu đề: thực tế X, kỳ trước Y.",
 * "Tiêu đề sắp công bố, kỳ trước Y.", "Tiêu đề được công bố.") thành trường có cấu
 * trúc, để trạng thái "Sắp có" không lộ số thực tế trước khi nến tin đóng.
 * Vẫn đọc được text lưu theo dạng cũ "…, dự báo Y." — số đó chỉ giữ lại trong
 * kết quả parse, giao diện không bao giờ hiển thị.
 */
export function parseCalendarText(text) {
  const raw = String(text || '').trim();
  let m = raw.match(/^(.+?): thực tế (.+?), kỳ trước (.+?)\.?$/);
  if (m) return { title: m[1].trim(), actual: m[2].trim(), previous: m[3].trim() };
  m = raw.match(/^(.+?): thực tế (.+?), dự báo (.+?)\.?$/);
  if (m) return { title: m[1].trim(), actual: m[2].trim(), forecast: m[3].trim() };
  m = raw.match(/^(.+?) sắp công bố, kỳ trước (.+?)\.?$/);
  if (m) return { title: m[1].trim(), previous: m[2].trim() };
  m = raw.match(/^(.+?) sắp công bố, dự báo (.+?)\.?$/);
  if (m) return { title: m[1].trim(), forecast: m[2].trim() };
  m = raw.match(/^(.+?) được công bố\.?$/);
  if (m) return { title: m[1].trim() };
  return { title: raw };
}

/** Epoch giây từ chuỗi ISO UTC ("2013-04-12T12:00Z") hoặc số; null nếu sai. */
export function isoToEpoch(v) {
  if (v === null || v === undefined || v === '') return null;
  if (typeof v === 'number' && isFinite(v)) return Math.floor(v);
  const n = Number(v);
  if (String(v).trim() !== '' && isFinite(n)) return Math.floor(n);
  const ms = Date.parse(String(v));
  return isFinite(ms) ? Math.floor(ms / 1000) : null;
}

/**
 * Chuẩn hóa danh sách sự kiện thành mục của feed:
 * { t (epoch giây), kind: 'calendar'|'news', title, actual, previous, gold_move, impact, url }.
 * Ưu tiên các trường có cấu trúc (title/actual/previous/gold_move) do backend
 * trả cho mục lịch; chỉ tách text khi thiếu các trường đó. gold_move thiếu
 * (null/undefined) thì phần "Vàng" không được hiện — không bao giờ hiện 0,00.
 * Mục cũ chỉ có bar + text (không có t): lấy giờ mở nến tương ứng nếu có bars.
 * Tin bất ngờ (news) tính giờ theo `reveal` (ISO UTC lúc tin ra) chứ không phải
 * `from`, và nội dung hiển thị trong phiên là câu trung tính `flash` — vì
 * `title`/`body` có thể tiết lộ diễn biến giá về sau.
 */
export function toFeedItems(list, bars = null) {
  const out = [];
  if (!Array.isArray(list)) return out;
  for (const ev of list) {
    if (!ev || typeof ev !== 'object') continue;
    const kind = ev.kind === 'calendar' ? 'calendar' : 'news';
    let t = Number(ev.t);
    if (!isFinite(t) && bars && Number.isInteger(ev.bar) && bars[ev.bar]) {
      t = Number(bars[ev.bar].t);
    }
    if (kind === 'news') {
      const revealT = isoToEpoch(ev.reveal);
      if (revealT !== null) t = revealT;
    }
    if (!isFinite(t)) continue;
    let actual = ev.actual ?? null;
    let previous = ev.previous ?? null;
    // Ưu tiên các trường có cấu trúc (title/actual/previous) do backend trả cho
    // mục lịch; chỉ tách text khi thiếu các trường đó (dữ liệu cũ chỉ có text).
    let title = String(ev.title || '').trim();
    const fromText = !title;
    if (!title) title = String(ev.text || '').trim();
    if (kind === 'calendar' && fromText && title) {
      const parsed = parseCalendarText(title);
      title = parsed.title;
      actual = actual ?? parsed.actual ?? null;
      previous = previous ?? parsed.previous ?? null;
    }
    // Trong phiên, tin bất ngờ chỉ hiện câu trung tính `flash`.
    if (kind === 'news') {
      const flash = String(ev.flash || '').trim();
      if (flash) title = flash;
    }
    out.push({
      t,
      kind,
      title,
      actual,
      previous,
      gold_move: ev.gold_move ?? null,
      impact: Number(ev.impact) || 0,
      url: typeof ev.url === 'string' && ev.url ? ev.url : null,
    });
  }
  out.sort((a, b) => a.t - b.t);
  return out;
}

/** "12/04/2013 14:30" theo giờ Việt Nam (UTC+7) từ epoch giây; '' nếu sai. */
export function vnWhen(epochSec) {
  const d = new Date(epochSec * 1000 + 7 * 3600 * 1000);
  if (isNaN(d.getTime())) return '';
  const p = (x) => String(x).padStart(2, '0');
  return `${p(d.getUTCDate())}/${p(d.getUTCMonth() + 1)}/${d.getUTCFullYear()} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`;
}

/** Độ quan trọng của một mục feed: impact cao hơn trước, đã có số thực tế hơn thiếu. */
export function eventImportance(item) {
  let score = Number(item && item.impact) || 0;
  if (item && item.actual !== null && item.actual !== undefined && String(item.actual).trim() !== '') score += 0.5;
  return score;
}

/**
 * Gom các mục cùng mốc giờ (cùng t) thành nhóm: mục quan trọng nhất làm mục chính,
 * còn lại là mục phụ hiện nhỏ ngay dưới. Danh sách đầu vào phải đã sắp xếp;
 * nhóm giữ thứ tự lần đầu xuất hiện. Trả [{t, primary, rest:[...]}].
 */
export function groupFeedByTime(sorted) {
  const groups = [];
  const byT = new Map();
  for (const item of sorted || []) {
    if (!item || typeof item !== 'object' || !isFinite(Number(item.t))) continue;
    const t = Number(item.t);
    const found = byT.get(t);
    if (!found) {
      const group = { t, primary: item, rest: [] };
      groups.push(group);
      byT.set(t, group);
      continue;
    }
    if (eventImportance(item) > eventImportance(found.primary)) {
      found.rest.unshift(found.primary);
      found.primary = item;
    } else {
      found.rest.push(item);
    }
  }
  return groups;
}

function part(label, value) {
  return value === null || value === undefined || String(value).trim() === ''
    ? ''
    : `<span class="ev-part"><span class="ev-part-label">${label}</span> ${escapeHtml(value)}</span>`;
}

export function createEventFeed(container) {
  let items = [];
  let barTime = null;
  let barSeconds = 3600;

  const list = document.createElement('ul');
  list.className = 'event-feed js-feed';
  list.setAttribute('aria-live', 'polite');
  container.classList.add('event-feed-wrap');
  container.appendChild(list);

  // Phân loại một mục tại thời điểm barTime (giờ mở nến hiện tại):
  // - 'done': nến chứa sự kiện đã đóng (calendar).
  // - 'upcoming': nằm trong 24 nến tới (calendar), chưa tới giờ công bố.
  // - 'live': tin bất ngờ đã tới nến đầu tiên có giờ mở >= reveal của tin.
  // - null: chưa được phép hiển thị.
  function classify(item) {
    if (!isFinite(barTime)) return null;
    if (item.kind === 'calendar') {
      if (item.t + barSeconds <= barTime) return 'done';
      if (item.t < barTime + AHEAD_BARS * barSeconds) return 'upcoming';
      return null;
    }
    return item.t <= barTime ? 'live' : null;
  }

  /* Nội dung một dòng tin (không gồm cột giờ): dùng cho cả tin chính và tin phụ. */
  function lineHtml(item, state, isSub) {
    if (state === 'upcoming') {
      const pv = item.previous === null || item.previous === undefined || String(item.previous).trim() === ''
        ? ''
        : ` – kỳ trước ${escapeHtml(item.previous)}`;
      let countdown = '';
      if (!isSub) {
        const barsLeft = Math.ceil((item.t - barTime) / barSeconds);
        const when = barsLeft <= 0 ? 'nến này' : `còn ${barsLeft} nến`;
        countdown = ` <span class="ev-countdown">(${when})</span>`;
      }
      return `<strong>Sắp có:</strong> ${escapeHtml(item.title)}${pv}${countdown}`;
    }
    const move = fmtMove(item.gold_move);
    const movePart = move
      ? `<span class="ev-part"><span class="ev-part-label">Vàng</span> ${move} USD trong nến đó</span>`
      : '';
    const titleHtml = item.url
      ? `<a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>`
      : escapeHtml(item.title);
    return `<span class="ev-tag">${item.kind === 'calendar' ? 'Lịch' : 'Tin'}</span> ${titleHtml} ${part(
      'Thực tế',
      item.actual
    )} ${part('Kỳ trước', item.previous)} ${movePart}`;
  }

  function renderItem(item, state) {
    const li = document.createElement('li');
    const time = vnWhen(item.t);
    li.className = state === 'upcoming' ? 'event-item ev-upcoming' : state === 'done' ? 'event-item ev-done' : 'event-item ev-news';
    li.innerHTML = `<span class="ev-time">${time}</span><span>${lineHtml(item, state, false)}</span>`;
    return li;
  }

  /* Nhóm tin cùng giờ: tin chính hiển thị đầy đủ, tin phụ cỡ nhỏ ngay dưới. */
  function renderGroup(group, state) {
    const li = renderItem(group.primary, state);
    for (const sub of group.rest) {
      const div = document.createElement('div');
      div.className = 'ev-sub';
      div.innerHTML = lineHtml(sub, state, true);
      li.appendChild(div);
    }
    return li;
  }

  function sectionLabel(text) {
    const li = document.createElement('li');
    li.className = 'ev-sep';
    li.setAttribute('role', 'presentation');
    li.textContent = text;
    return li;
  }

  function render() {
    const upcoming = [];
    const past = [];
    for (const item of items) {
      const state = classify(item);
      if (!state) continue;
      if (state === 'upcoming') upcoming.push(item);
      else past.push(item);
    }
    upcoming.sort((a, b) => a.t - b.t); // gần nhất trước
    past.sort((a, b) => b.t - a.t); // mới nhất trước
    const upcomingGroups = groupFeedByTime(upcoming);
    const pastGroups = groupFeedByTime(past);
    list.innerHTML = '';
    let shown = 0;
    if (upcomingGroups.length) list.appendChild(sectionLabel('Sắp tới'));
    for (const group of upcomingGroups) {
      if (shown >= MAX_ITEMS) break;
      list.appendChild(renderGroup(group, 'upcoming'));
      shown += 1;
    }
    if (pastGroups.length) list.appendChild(sectionLabel('Đã xảy ra'));
    for (const group of pastGroups) {
      if (shown >= MAX_ITEMS) break;
      list.appendChild(renderGroup(group, 'done'));
      shown += 1;
    }
    if (!shown) {
      const li = document.createElement('li');
      li.className = 'event-item ev-empty muted';
      li.innerHTML = escapeHtml('Chưa có sự kiện nào trong đoạn này.');
      list.appendChild(li);
    }
  }

  return {
    setEvents(next) {
      items = toFeedItems(next);
      render();
    },
    advance(newBarTime, seconds) {
      const t = Number(newBarTime);
      if (isFinite(t)) barTime = t;
      const s = Number(seconds);
      if (isFinite(s) && s > 0) barSeconds = s;
      render();
    },
    clear() {
      items = [];
      barTime = null;
      render();
    },
  };
}
