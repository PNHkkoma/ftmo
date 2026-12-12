/* Sự kiện — trang #/su-kien.
   Dòng thời gian các sự kiện lớn tác động tới giá vàng (GET /api/events):
   44 sự kiện mới nhất, lọc theo loại, mỗi mục có % vàng thay đổi thật,
   cao/thấp, nội dung, chuyên gia, nguồn, và nút "Phân tích thời điểm này"
   dẫn tới #/phan-tich?at=<epoch>. */

import { api, ApiError, errorMessage, shortDomain } from '../api.js';

const MAX_ITEMS = 44;
const VN_MS = 7 * 3600 * 1000;

const KIND_LABELS = {
  fed: 'Fed',
  so_lieu: 'Số liệu',
  dia_chinh_tri: 'Địa chính trị',
  thanh_khoan: 'Thanh khoản',
  loi_suat: 'Lợi suất & USD',
  dong_tien: 'Dòng tiền',
  rui_ro: 'Tâm lý rủi ro',
};
const KIND_ORDER = ['fed', 'so_lieu', 'dia_chinh_tri', 'thanh_khoan', 'loi_suat', 'dong_tien', 'rui_ro'];

function escapeHtml(s) {
  return String(s ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function fmtNum(v) {
  const n = Number(v);
  if (!isFinite(n)) return '—';
  return n.toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/** Số hợp lệ hoặc null (null/undefined/'' không bị tính thành 0). */
function numOrNull(v) {
  if (v === null || v === undefined || v === '') return null;
  const n = Number(v);
  return isFinite(n) ? n : null;
}

function fmtSigned(v) {
  const n = Number(v);
  if (!isFinite(n)) return '—';
  const abs = Math.abs(n).toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (n > 0) return `+${abs}`;
  if (n < 0) return `−${abs}`;
  return abs;
}

/** Epoch giây từ chuỗi ISO ("2013-04-12T12:00Z") hoặc số; null nếu sai. */
export function isoToEpoch(v) {
  if (v === null || v === undefined || v === '') return null;
  if (typeof v === 'number' && isFinite(v)) return Math.floor(v);
  const n = Number(v);
  if (String(v).trim() !== '' && isFinite(n)) return Math.floor(n);
  const ms = Date.parse(String(v));
  return isFinite(ms) ? Math.floor(ms / 1000) : null;
}

function vnDate(epochSec) {
  const d = new Date(Number(epochSec) * 1000 + VN_MS);
  if (isNaN(d.getTime())) return '';
  const p = (x) => String(x).padStart(2, '0');
  return `${p(d.getUTCDate())}/${p(d.getUTCMonth() + 1)}/${d.getUTCFullYear()}`;
}

function vnClock(epochSec) {
  const d = new Date(Number(epochSec) * 1000 + VN_MS);
  if (isNaN(d.getTime())) return '';
  const p = (x) => String(x).padStart(2, '0');
  return `${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`;
}

function vnDateTime(epochSec) {
  const date = vnDate(epochSec);
  if (!date) return '';
  return `${date} ${vnClock(epochSec)}`;
}

/**
 * Chuẩn hóa danh sách sự kiện: nhận mảng thuần hoặc {events|items}.
 * Mỗi mục: {id, from, to, kind, title, body, experts, sources} + `move` =
 * {before, after, high, low, change_pct, high_pct, low_pct} | null từ
 * /api/events (biến động thật quanh sự kiện, tính từ nến H1).
 */
export function normalizeEvents(data) {
  const list = Array.isArray(data)
    ? data
    : data && typeof data === 'object'
      ? (Array.isArray(data.events) ? data.events : Array.isArray(data.items) ? data.items : [])
      : [];
  const out = [];
  for (const raw of list) {
    if (!raw || typeof raw !== 'object') continue;
    const from = isoToEpoch(raw.from);
    const to = isoToEpoch(raw.to);
    if (from === null) continue;
    const move = raw.move && typeof raw.move === 'object' ? raw.move : {};
    const pct = move.change_pct ?? raw.gold_change_pct ?? raw.change_pct ?? raw.gold_move_pct ?? raw.move_pct ?? raw.pct_change ?? null;
    out.push({
      id: String(raw.id || ''),
      from,
      to: to !== null && to >= from ? to : from,
      kind: KIND_LABELS[raw.kind] ? String(raw.kind) : '',
      title: String(raw.title || '').trim(),
      body: String(raw.body || '').trim(),
      experts: Array.isArray(raw.experts) ? raw.experts.filter((x) => x && typeof x === 'object') : [],
      sources: Array.isArray(raw.sources) ? raw.sources.filter((u) => typeof u === 'string' && u) : [],
      before: numOrNull(move.before),
      after: numOrNull(move.after),
      changePct: numOrNull(pct),
      high: numOrNull(move.high ?? raw.high ?? raw.gold_high),
      highPct: numOrNull(move.high_pct ?? raw.high_pct),
      low: numOrNull(move.low ?? raw.low ?? raw.gold_low),
      lowPct: numOrNull(move.low_pct ?? raw.low_pct),
    });
  }
  out.sort((a, b) => b.from - a.from);
  return out;
}

/** Nhãn phần trăm kiểu Việt Nam: "+4,2%", "−1,3%", "—" nếu thiếu. */
export function fmtPctChange(v) {
  const n = numOrNull(v);
  if (n === null) return '—';
  const abs = Math.abs(n).toLocaleString('vi-VN', { maximumFractionDigits: 2 });
  return `${n > 0 ? '+' : n < 0 ? '−' : ''}${abs}%`;
}

function expertsHtml(experts) {
  if (!experts.length) return '';
  const items = experts
    .map((e) => {
      const who = escapeHtml(String(e.who || e.name || ''));
      const view = escapeHtml(String(e.view || ''));
      const url = typeof e.url === 'string' && e.url ? e.url : null;
      return `<li>${who ? `<b>${who}</b>${view ? ' — ' : ''}` : ''}${view}${
        url ? ` <a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(shortDomain(url))}</a>` : ''
      }</li>`;
    })
    .join('');
  return `<div class="evt-experts"><span class="evt-kicker">Chuyên gia nói</span><ul>${items}</ul></div>`;
}

function sourcesHtml(sources) {
  if (!sources.length) return '';
  return `<div class="evt-sources"><span class="evt-kicker">Nguồn</span><ul>${sources
    .map(
      (url) =>
        `<li><a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(shortDomain(url))}</a></li>`
    )
    .join('')}</ul></div>`;
}

function itemHtml(ev) {
  const kindTxt = ev.kind ? KIND_LABELS[ev.kind] : 'Sự kiện';
  const when =
    ev.to > ev.from ? `${vnDateTime(ev.from)} → ${vnDateTime(ev.to)}` : vnDateTime(ev.from);
  const pctCls = ev.changePct === null ? '' : ev.changePct > 0 ? 'pos' : ev.changePct < 0 ? 'neg' : '';
  const priceSpan =
    ev.before !== null && ev.after !== null
      ? `${fmtNum(ev.before)} → ${fmtNum(ev.after)}`
      : '';
  const nums = [
    `<span>Vàng ${priceSpan ? `${escapeHtml(priceSpan)} USD` : 'thay đổi'} <b class="${pctCls}">${fmtPctChange(ev.changePct)}</b></span>`,
    `<span>Cao nhất <b>${ev.high === null ? '—' : fmtNum(ev.high)}</b>${ev.highPct === null ? '' : ` <span class="${ev.highPct > 0 ? 'pos' : ''}">${fmtPctChange(ev.highPct)}</span>`}</span>`,
    `<span>Thấp nhất <b>${ev.low === null ? '—' : fmtNum(ev.low)}</b>${ev.lowPct === null ? '' : ` <span class="${ev.lowPct < 0 ? 'neg' : ''}">${fmtPctChange(ev.lowPct)}</span>`}</span>`,
  ];
  return `
    <li class="evt-item">
      <div class="evt-head">
        <span class="evt-when">${escapeHtml(when)} <span class="muted small">(giờ Việt Nam)</span></span>
        <span class="badge gold">${escapeHtml(kindTxt)}</span>
      </div>
      <h3>${escapeHtml(ev.title || 'Sự kiện chưa có tiêu đề')}</h3>
      ${ev.body ? `<p class="evt-body">${escapeHtml(ev.body)}</p>` : ''}
      <div class="evt-nums">${nums.join('')}</div>
      ${expertsHtml(ev.experts)}
      ${sourcesHtml(ev.sources)}
      <div class="evt-actions">
        <a class="btn small" href="#/phan-tich?at=${ev.from}">Phân tích thời điểm này</a>
      </div>
    </li>`;
}

function filterBarHtml(counts, active) {
  const chips = [
    `<button type="button" class="lib-chip js-kind${active === 'all' ? ' active' : ''}" data-kind="all" aria-pressed="${active === 'all'}">Tất cả (${counts.all})</button>`,
    ...KIND_ORDER.filter((k) => counts[k]).map(
      (k) =>
        `<button type="button" class="lib-chip js-kind${active === k ? ' active' : ''}" data-kind="${k}" aria-pressed="${active === k}">${escapeHtml(KIND_LABELS[k])} (${counts[k]})</button>`
    ),
  ];
  return `<div class="evt-filters" role="group" aria-label="Lọc sự kiện theo loại">${chips.join('')}</div>`;
}

export async function render(root) {
  const state = { events: [], kind: 'all' };

  root.innerHTML = `
    <div class="stack">
      <div>
        <h1 class="page-title">Sự kiện</h1>
        <p class="muted">Dòng thời gian những sự kiện lớn đã thực sự tác động tới giá vàng: mỗi mục có
        <strong>% vàng thay đổi thật</strong>, mức cao/thấp, nội dung, ý kiến chuyên gia và nguồn.
        Bấm “Phân tích thời điểm này” để mở báo cáo tại đúng thời điểm đó trên giá thật XAU/USD.</p>
      </div>
      <div id="ev-body"><div class="page-loading">Đang tải dòng sự kiện…</div></div>
    </div>`;

  const body = root.querySelector('#ev-body');

  function countsOf(events) {
    const counts = { all: Math.min(events.length, MAX_ITEMS) };
    for (const k of KIND_ORDER) counts[k] = 0;
    for (const ev of events.slice(0, MAX_ITEMS)) {
      if (ev.kind && counts[ev.kind] !== undefined) counts[ev.kind] += 1;
    }
    return counts;
  }

  function renderList() {
    const visible = state.events.slice(0, MAX_ITEMS).filter((ev) => state.kind === 'all' || ev.kind === state.kind);
    if (!visible.length) {
      body.innerHTML = `
        ${filterBarHtml(countsOf(state.events), state.kind)}
        <section class="panel center">
          <p class="muted">Không có sự kiện nào thuộc loại này trong ${Math.min(state.events.length, MAX_ITEMS)} sự kiện mới nhất.</p>
        </section>`;
      bindFilters();
      return;
    }
    body.innerHTML = `
      ${filterBarHtml(countsOf(state.events), state.kind)}
      <ul class="evt-list">${visible.map(itemHtml).join('')}</ul>
      <p class="disclaimer">Biến động giá tính từ nến giá thật XAU/USD trong khoảng sự kiện; nội dung và ý kiến chuyên gia kể lại từ nguồn công khai — mang tính giáo dục, không phải khuyến nghị đầu tư.</p>`;
    bindFilters();
  }

  function bindFilters() {
    body.querySelectorAll('.js-kind').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.kind = btn.dataset.kind || 'all';
        renderList();
      });
    });
  }

  async function load() {
    body.innerHTML = '<div class="page-loading">Đang tải dòng sự kiện…</div>';
    try {
      if (typeof api.getEvents !== 'function') {
        throw new ApiError('Máy chủ chưa có API sự kiện (api.getEvents chưa được thêm vào js/api.js).');
      }
      const data = await api.getEvents();
      state.events = normalizeEvents(data);
      if (!state.events.length) {
        body.innerHTML = `
          <section class="panel center">
            <h2>Kho sự kiện đang trống</h2>
            <p class="muted">Máy chủ chưa có dữ liệu events.json hoặc API chưa trả mục nào.</p>
          </section>`;
        return;
      }
      renderList();
    } catch (err) {
      console.error(err);
      body.innerHTML = `
        <section class="panel error-panel">
          <h2>Không tải được dòng sự kiện</h2>
          <p class="muted">${escapeHtml(errorMessage(err))}</p>
          <button type="button" class="btn js-ev-retry">Thử lại</button>
        </section>`;
      body.querySelector('.js-ev-retry').addEventListener('click', load);
    }
  }

  await load();
  return function cleanup() {};
}
