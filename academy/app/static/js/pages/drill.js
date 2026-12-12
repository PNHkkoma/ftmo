/* Luyện tín hiệu thực chiến (T8) — trang #/luyen-tin-hieu.
   Lấy đề từ GET /api/signals/types và GET /api/signals/drill (hợp đồng trong PLAN.md),
   vẽ bối cảnh bằng CandleChart kèm EMA/RSI/MACD/Bollinger phù hợp loại tín hiệu,
   chấm điểm theo R khi phát nốt phần tương lai và lưu thống kê localStorage "ga.drill". */

import { ApiError, toQuery, errorMessage, formatPrice } from '../api.js';
import { load, save } from '../storage.js';
import { CandleChart } from '../chart.js';
import { ema, rsi, macd, bollinger } from '../indicators.js';

const STATS_KEY = 'drill';
const SETTINGS_KEY = 'drill.cauhinh';

const TIMER_OPTIONS = [
  { v: 0, label: 'Tắt đồng hồ' },
  { v: 30, label: '30 giây' },
  { v: 60, label: '60 giây' },
];

export const CHOICE_LABELS = {
  buy: 'Mua',
  sell: 'Bán',
  stand_aside: 'Đứng ngoài',
};

const EXIT_LABELS = {
  tp: 'chạm chốt lời (TP)',
  sl: 'chạm cắt lỗ (SL)',
  ket_thuc: 'hết nến tương lai, đóng theo giá cuối',
};

const TYPE_INFO = {
  breakout_retest: {
    name: 'Phá vỡ và test lại',
    description: 'Giá đóng cửa vượt hỗ trợ/kháng cự rồi quay lại test mức vừa phá vỡ.',
  },
  pinbar_support: {
    name: 'Pin bar tại hỗ trợ',
    description: 'Nến có bóng dưới dài (tối thiểu 2/3 chiều dài nến) xuất hiện tại vùng hỗ trợ.',
  },
  pinbar_resistance: {
    name: 'Pin bar tại kháng cự',
    description: 'Nến có bóng trên dài (tối thiểu 2/3 chiều dài nến) xuất hiện tại vùng kháng cự.',
  },
  rsi_bull_divergence: {
    name: 'Phân kỳ tăng RSI',
    description: 'Giá lập đáy thấp hơn nhưng RSI lại lập đáy cao hơn — lực bán yếu dần.',
  },
  rsi_bear_divergence: {
    name: 'Phân kỳ giảm RSI',
    description: 'Giá lập đỉnh cao hơn nhưng RSI lại lập đỉnh thấp hơn — lực mua yếu dần.',
  },
  ema_pullback_up: {
    name: 'Kéo về EMA trong xu hướng tăng',
    description: 'Xu hướng tăng, giá kéo về vùng EMA rồi tiếp tục đi lên.',
  },
  ema_pullback_down: {
    name: 'Hồi về EMA trong xu hướng giảm',
    description: 'Xu hướng giảm, giá hất lên vùng EMA rồi tiếp tục đi xuống.',
  },
  macd_cross: {
    name: 'Giao cắt MACD tăng',
    description: 'Đường MACD cắt lên hoặc cắt xuống đường tín hiệu (signal 9).',
  },
  bollinger_squeeze_break: {
    name: 'Bóp nén Bollinger rồi bung lên',
    description: 'Dải Bollinger thu hẹp (biến động thấp) rồi giá bứt phá vượt dải.',
  },
  false_breakout: {
    name: 'Phá vỡ giả (bẫy phá vỡ)',
    description: 'Giá vượt mức cũ nhưng đóng cửa quay ngược — bẫy phá vỡ, nên tránh hoặc đánh ngược.',
  },
  choppy_no_trade: {
    name: 'Thị trường nhiễu — đứng ngoài',
    description: 'Giá đi ngang hỗn loạn, không có tín hiệu rõ ràng — không vào lệnh.',
  },
};

const rFmt = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function round2(x) {
  return Math.round(Number(x) * 100) / 100;
}

export function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

/* Định dạng R (risk multiple): +2,00R / −1,00R / 0,00R / — */
export function fmtR(v) {
  const n = Number(v);
  if (!isFinite(n)) return '—';
  const sign = n > 0 ? '+' : n < 0 ? '−' : '';
  return `${sign}${rFmt.format(Math.abs(n))}R`;
}

function pctVi(v) {
  return String(v).replace('.', ',');
}

/**
 * Tính kết quả giao dịch theo R. Quy ước như sim-engine: SL/TP kiểm bằng high/low
 * từng nến tương lai; nếu cả hai cùng chạm trong một nến thì SL chạm trước.
 * choice: 'buy' | 'sell'; entry/sl/tp: số; future: mảng nến {h, l, c, ...}.
 * Trả về { exitPrice, exitIndex, reason: 'tp'|'sl'|'ket_thuc', r, win } hoặc null nếu dữ liệu sai.
 */
export function evaluateTrade(input = {}) {
  const { choice, entry, sl, tp, future } = input || {};
  const side = choice === 'buy' || choice === 'sell' ? choice : null;
  const e = Number(entry);
  const s = Number(sl);
  const t = Number(tp);
  if (!side || !isFinite(e) || !isFinite(s) || !isFinite(t) || e <= 0) return null;
  const risk = side === 'buy' ? e - s : s - e;
  if (!(risk > 0)) return null;
  const tpOk = side === 'buy' ? t > e : t < e;
  if (!tpOk) return null;
  const bars = Array.isArray(future) ? future : [];
  if (!bars.length) return null;
  for (let i = 0; i < bars.length; i++) {
    const b = bars[i];
    const h = Number(b && b.h);
    const l = Number(b && b.l);
    if (!isFinite(h) || !isFinite(l)) return null;
    if (side === 'buy') {
      if (l <= s) return { exitPrice: s, exitIndex: i, reason: 'sl', r: -1, win: false };
      if (h >= t) return { exitPrice: t, exitIndex: i, reason: 'tp', r: (t - e) / risk, win: true };
    } else {
      if (h >= s) return { exitPrice: s, exitIndex: i, reason: 'sl', r: -1, win: false };
      if (l <= t) return { exitPrice: t, exitIndex: i, reason: 'tp', r: (e - t) / risk, win: true };
    }
  }
  const last = bars[bars.length - 1];
  const c = Number(last && last.c);
  if (!isFinite(c)) return null;
  const r = side === 'buy' ? (c - e) / risk : (e - c) / risk;
  return { exitPrice: c, exitIndex: bars.length - 1, reason: 'ket_thuc', r, win: r > 0 };
}

/**
 * Gợi ý SL/TP theo ATR: SL = 1,5×ATR, TP = 3×ATR (tỉ lệ rủi ro:lời 1:2).
 * Trả về { sl, tp } đã làm tròn 2 số lẻ, hoặc null nếu đầu vào không hợp lệ.
 */
export function suggestLevels(entry, atrValue, choice) {
  const e = Number(entry);
  const a = Number(atrValue);
  if (!isFinite(e) || !isFinite(a) || a <= 0 || e <= 0) return null;
  if (choice !== 'buy' && choice !== 'sell') return null;
  const sl = choice === 'buy' ? e - 1.5 * a : e + 1.5 * a;
  const tp = choice === 'buy' ? e + 3 * a : e - 3 * a;
  return { sl: round2(sl), tp: round2(tp) };
}

/* ---- Thống kê luyện tập (lưu localStorage "ga.drill") ---- */

export function emptyDrillStats() {
  return { total: 0, correct: 0, streak: 0, bestStreak: 0, rSum: 0, byType: {} };
}

/**
 * Trả về thống kê MỚI sau một đề (không sửa đối tượng cũ để tránh tác dụng phụ).
 * payload: { type: id loại tín hiệu, correct: bool, r: số|null (null khi đứng ngoài) }.
 */
export function applyDrillResult(stats, payload = {}) {
  const base = stats && typeof stats === 'object' && !Array.isArray(stats) ? stats : {};
  const src = base.byType && typeof base.byType === 'object' && !Array.isArray(base.byType) ? base.byType : {};
  const id = String(payload.type || 'khong_ro');
  const cur = src[id] && typeof src[id] === 'object' ? src[id] : { total: 0, correct: 0 };
  const ok = Boolean(payload.correct);
  const streak = ok ? (Number(base.streak) || 0) + 1 : 0;
  const rNum = Number(payload.r);
  return {
    total: (Number(base.total) || 0) + 1,
    correct: (Number(base.correct) || 0) + (ok ? 1 : 0),
    streak,
    bestStreak: Math.max(Number(base.bestStreak) || 0, streak),
    rSum: (Number(base.rSum) || 0) + (isFinite(rNum) ? rNum : 0),
    byType: { ...src, [id]: { total: (Number(cur.total) || 0) + 1, correct: (Number(cur.correct) || 0) + (ok ? 1 : 0) } },
  };
}

/** Độ chính xác của một loại: { total, correct, accuracy } — accuracy %, null khi chưa luyện. */
export function typeAccuracy(stats, typeId) {
  const byType = stats && stats.byType && typeof stats.byType === 'object' ? stats.byType : {};
  const rec = byType[String(typeId)];
  const total = rec ? Number(rec.total) || 0 : 0;
  const correct = rec ? Number(rec.correct) || 0 : 0;
  return { total, correct, accuracy: total > 0 ? Math.round((correct / total) * 1000) / 10 : null };
}

/** Độ chính xác tổng (%), 0 khi chưa có đề nào. */
export function overallAccuracy(stats) {
  const total = (stats && Number(stats.total)) || 0;
  const correct = (stats && Number(stats.correct)) || 0;
  return total > 0 ? Math.round((correct / total) * 1000) / 10 : 0;
}

/* ---- Bộ cấu hình biểu đồ theo loại tín hiệu ---- */

function swingHighIndices(bars, k = 3) {
  const out = [];
  for (let i = k; i < bars.length - k; i++) {
    let ok = true;
    for (let j = i - k; j <= i + k; j++) {
      if (j !== i && bars[j].h >= bars[i].h) {
        ok = false;
        break;
      }
    }
    if (ok) out.push(i);
  }
  return out;
}

function swingLowIndices(bars, k = 3) {
  const out = [];
  for (let i = k; i < bars.length - k; i++) {
    let ok = true;
    for (let j = i - k; j <= i + k; j++) {
      if (j !== i && bars[j].l <= bars[i].l) {
        ok = false;
        break;
      }
    }
    if (ok) out.push(i);
  }
  return out;
}

/**
 * Dựng overlay/pane/marker phù hợp từng loại tín hiệu:
 * - random (chế độ ngẫu nhiên trước khi chốt): cấu hình trung lập giống hệt nhau
 *   cho mọi đề — EMA 20/50, Bollinger 20/2, pane RSI(14) + MACD(12/26/9),
 *   không marker — để không tiết lộ loại tín hiệu của đề;
 * - phân kỳ RSI: pane RSI(14) + đánh dấu hai đỉnh/đáy giá;
 * - giao cắt MACD: pane MACD(12/26/9);
 * - bóp Bollinger: dải Bollinger 20/2;
 * - còn lại: EMA 20 + EMA 50.
 */
export function buildChartConfig(type, bars) {
  const arr = Array.isArray(bars) ? bars : [];
  const closes = arr.map((b) => Number(b.c));
  const overlays = [];
  const panes = [];
  const markers = [];
  const legend = [];
  if (type === 'random') {
    /* Trung lập: cùng bộ chỉ báo cho mọi đề, không marker gợi ý đáp án. */
    overlays.push({ values: ema(closes, 20), color: '#b8860b' }, { values: ema(closes, 50), color: '#5f635c' });
    const bb = bollinger(closes, 20, 2);
    overlays.push({ values: bb.upper, color: '#8a8d86' }, { values: bb.lower, color: '#8a8d86' });
    const m = macd(closes);
    panes.push(
      { name: 'RSI (14)', series: [{ values: rsi(closes, 14), color: '#b8860b' }], range: [0, 100] },
      {
        name: 'MACD (12/26/9)',
        series: [
          { values: m.hist, type: 'hist', color: 'rgba(95, 99, 92, 0.5)' },
          { values: m.macd, color: '#346538' },
          { values: m.signal, color: '#b8860b' },
        ],
      }
    );
    legend.push(
      { label: 'EMA 20', color: '#b8860b' },
      { label: 'EMA 50', color: '#5f635c' },
      { label: 'Bollinger trên', color: '#8a8d86' },
      { label: 'Bollinger dưới', color: '#8a8d86' },
      { label: 'RSI 14 (ô dưới)', color: '#b8860b' },
      { label: 'MACD (ô dưới)', color: '#346538' }
    );
  } else if (type === 'bollinger_squeeze_break') {
    const bb = bollinger(closes, 20, 2);
    overlays.push(
      { values: bb.upper, color: '#8a8d86' },
      { values: bb.middle, color: '#b8860b' },
      { values: bb.lower, color: '#8a8d86' }
    );
    legend.push({ label: 'Bollinger trên', color: '#8a8d86' }, { label: 'BB giữa (SMA 20)', color: '#b8860b' }, { label: 'Bollinger dưới', color: '#8a8d86' });
  } else if (type === 'rsi_bull_divergence' || type === 'rsi_bear_divergence') {
    const r = rsi(closes, 14);
    panes.push({ name: 'RSI (14)', series: [{ values: r, color: '#b8860b' }], range: [0, 100] });
    legend.push({ label: 'RSI 14 (ô dưới)', color: '#b8860b' });
    const pivots = type === 'rsi_bear_divergence' ? swingHighIndices(arr, 3).slice(-2) : swingLowIndices(arr, 3).slice(-2);
    pivots.forEach((i, n) => {
      const last = n === pivots.length - 1;
      markers.push({
        index: i,
        price: type === 'rsi_bear_divergence' ? arr[i].h : arr[i].l,
        text: last ? 'Đỉnh/đáy mới' : 'Trước đó',
        color: '#a8402f',
      });
    });
  } else if (type === 'macd_cross') {
    const m = macd(closes);
    panes.push({
      name: 'MACD (12/26/9)',
      series: [
        { values: m.hist, type: 'hist', color: 'rgba(95, 99, 92, 0.5)' },
        { values: m.macd, color: '#346538' },
        { values: m.signal, color: '#b8860b' },
      ],
    });
    legend.push({ label: 'EMA 20', color: '#b8860b' }, { label: 'EMA 50', color: '#5f635c' }, { label: 'MACD (ô dưới)', color: '#346538' });
    overlays.push({ values: ema(closes, 20), color: '#b8860b' }, { values: ema(closes, 50), color: '#5f635c' });
  } else {
    overlays.push({ values: ema(closes, 20), color: '#b8860b' }, { values: ema(closes, 50), color: '#5f635c' });
    legend.push({ label: 'EMA 20', color: '#b8860b' }, { label: 'EMA 50', color: '#5f635c' });
  }
  return { overlays, panes, markers, legend };
}

/**
 * Loại cấu hình biểu đồ nên dựng cho đề: ở chế độ ngẫu nhiên, trước khi người học
 * chốt lựa chọn thì trả 'random' (cấu hình trung lập, không lộ loại tín hiệu);
 * sau khi chốt — hoặc khi luyện đúng một loại — trả về loại thật của đề.
 */
export function chartTypeFor(mode, drillType, answered) {
  return mode === 'random' && !answered ? 'random' : drillType;
}

/* Dựng các mục legend (chấm màu + nhãn) từ cấu hình biểu đồ — dùng chung khi
   hiện đề lần đầu và khi cập nhật khối .drill-legend sau khi chốt. */
function legendItemsHtml(legend) {
  return (legend || []).map((l) => `<span><i style="background:${l.color}"></i>${escapeHtml(l.label)}</span>`).join('');
}

function legendBlockHtml(legend) {
  const items = legendItemsHtml(legend);
  return items ? `<div class="drill-legend">${items}</div>` : '';
}

/* ---- Tiện ích mạng ---- */

async function fetchJson(path) {
  let res;
  try {
    res = await fetch(path);
  } catch (err) {
    throw new ApiError('Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.');
  }
  let data = null;
  try {
    const text = await res.text();
    if (text) data = JSON.parse(text);
  } catch (err) {
    data = null;
  }
  if (!res.ok) {
    const detail = data && (data.detail ?? data.error ?? data.message);
    throw new ApiError(detail ? String(detail) : `Lỗi máy chủ (HTTP ${res.status}).`, res.status);
  }
  return data;
}

function normalizeStats(raw) {
  const s = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {};
  const byType = {};
  const src = s.byType && typeof s.byType === 'object' && !Array.isArray(s.byType) ? s.byType : {};
  for (const [id, v] of Object.entries(src)) {
    if (!v || typeof v !== 'object') continue;
    const total = Number(v.total) || 0;
    const correct = Number(v.correct) || 0;
    if (total > 0) byType[id] = { total, correct: Math.max(0, Math.min(correct, total)) };
  }
  const total = Number(s.total) || 0;
  return {
    total,
    correct: Math.max(0, Math.min(Number(s.correct) || 0, total)),
    streak: Number(s.streak) || 0,
    bestStreak: Number(s.bestStreak) || 0,
    rSum: isFinite(Number(s.rSum)) ? Number(s.rSum) : 0,
    byType,
  };
}

export async function render(root) {
  const savedSettings = load(SETTINGS_KEY, {}) || {};
  const savedType = typeof savedSettings.type === 'string' ? savedSettings.type : 'random';
  const savedTimer = Number(savedSettings.timerSec);

  const state = {
    alive: true,
    types: [],
    type: savedType === 'random' || TYPE_INFO[savedType] ? savedType : 'random',
    timerSec: savedTimer === 30 || savedTimer === 60 ? savedTimer : 0,
    stats: normalizeStats(load(STATS_KEY)),
    drill: null,
    seed: 0,
    choice: null,
    answered: false,
    loading: false,
    revealed: 0,
    baseCfg: { overlays: [], panes: [], markers: [], legend: [] },
    revealCfg: { overlays: [], panes: [], markers: [], legend: [] },
    resultLines: [],
    exitMarker: null,
    quick: null,
  };
  const timers = { clock: 0, anim: 0, timeLeft: 0 };
  const q = {};
  let chart = null;

  root.innerHTML = `
    <div class="stack drill-page">
      <div>
        <h1 class="page-title">Luyện tín hiệu</h1>
        <p class="muted">Mỗi đề là một biểu đồ cắt đúng lúc xuất hiện tín hiệu. Hãy đọc đồ thị, chọn
        <strong>Mua / Bán / Đứng ngoài</strong>, đặt SL–TP rồi xem thị trường diễn biến thế nào.</p>
      </div>

      <section class="panel drill-guide">
        <h2>Bắt đầu thế nào?</h2>
        <ol>
          <li>Chọn loại tín hiệu muốn luyện (hoặc để <em>Ngẫu nhiên</em> — phải tự nhận diện), bấm <strong>Nạp đề</strong>.</li>
          <li>Nhìn nến cuối bên phải (đã đánh dấu “Tín hiệu”) và tự hỏi: có setup gì không? Theo hướng nào?</li>
          <li>Chọn <strong>Mua / Bán / Đứng ngoài</strong>. SL/TP được gợi ý theo ATR: SL = 1,5×ATR, TP = 3×ATR (có thể sửa).</li>
          <li>Bấm <strong>Chốt lựa chọn</strong>: biểu đồ phát nốt phần tương lai, chấm điểm theo R kèm giải thích.</li>
        </ol>
        <p class="muted small">Lưu ý: có những đề mà đáp án đúng là <strong>đứng ngoài</strong> — thị trường nhiễu hoặc tín hiệu là bẫy phá vỡ giả. Dữ liệu mô phỏng, mang tính giáo dục, không phải khuyến nghị đầu tư.</p>
      </section>

      <section class="panel">
        <div class="drill-setup-row">
          <div class="field">
            <label for="drill-type">Loại tín hiệu</label>
            <select id="drill-type" class="js-type"></select>
          </div>
          <div class="field">
            <label for="drill-timer">Đồng hồ đếm ngược</label>
            <select id="drill-timer" class="js-timer">
              ${TIMER_OPTIONS.map((o) => `<option value="${o.v}"${o.v === state.timerSec ? ' selected' : ''}>${o.label}</option>`).join('')}
            </select>
          </div>
          <div class="drill-actions">
            <button type="button" class="btn gold js-load">Nạp đề</button>
            <button type="button" class="btn js-quick">Nhanh 10 đề</button>
          </div>
        </div>
        <p class="muted small js-type-hint"></p>
        <p class="badge gold js-quick-badge hidden" role="status"></p>
        <p class="form-error js-setup-error" hidden></p>
      </section>

      <section class="drill-statsbar js-statsbar" aria-label="Thống kê luyện tập"></section>

      <section class="panel">
        <div class="section-head"><h2>Độ chính xác theo loại tín hiệu</h2></div>
        <div class="js-type-table"></div>
      </section>

      <div class="js-drill-area"></div>

      <section class="panel js-quick-summary hidden"></section>
    </div>`;

  const els = {
    type: root.querySelector('.js-type'),
    timer: root.querySelector('.js-timer'),
    typeHint: root.querySelector('.js-type-hint'),
    quickBadge: root.querySelector('.js-quick-badge'),
    setupError: root.querySelector('.js-setup-error'),
    load: root.querySelector('.js-load'),
    quick: root.querySelector('.js-quick'),
    statsbar: root.querySelector('.js-statsbar'),
    typeTable: root.querySelector('.js-type-table'),
    drillArea: root.querySelector('.js-drill-area'),
    quickSummary: root.querySelector('.js-quick-summary'),
  };

  function persistSettings() {
    save(SETTINGS_KEY, { type: state.type, timerSec: state.timerSec });
  }

  function setBusy(b) {
    els.load.disabled = b;
    els.quick.disabled = b;
  }

  function showSetupError(msg) {
    els.setupError.hidden = false;
    els.setupError.textContent = msg;
  }

  function typeLabel(id) {
    const t = state.types.find((x) => x && x.id === id);
    if (t && t.name) return String(t.name);
    return (TYPE_INFO[id] && TYPE_INFO[id].name) || String(id);
  }

  function typeDescription(id) {
    const t = state.types.find((x) => x && x.id === id);
    if (t && t.description) return String(t.description);
    return (TYPE_INFO[id] && TYPE_INFO[id].description) || '';
  }

  function drillTypeLabel(d) {
    if (d && d.name) return String(d.name);
    return typeLabel(d && d.type);
  }

  function renderStatsBar() {
    const s = state.stats;
    els.statsbar.innerHTML = `
      <div class="drill-stat"><span>Điểm (số đề đúng)</span><b>${s.correct}/${s.total}</b></div>
      <div class="drill-stat"><span>Chuỗi đúng hiện tại</span><b>${s.streak}</b></div>
      <div class="drill-stat"><span>Chuỗi đúng tốt nhất</span><b>${s.bestStreak}</b></div>
      <div class="drill-stat"><span>Chính xác chung</span><b>${pctVi(overallAccuracy(s))}%</b></div>
      <div class="drill-stat"><span>Tổng R (các lệnh đã vào)</span><b class="${s.rSum > 0 ? 'pos' : s.rSum < 0 ? 'neg' : ''}">${fmtR(s.rSum)}</b></div>`;
  }

  function renderTypeTable() {
    const entries = Object.entries(state.stats.byType || {})
      .map(([id, v]) => ({ id, total: Number(v && v.total) || 0, correct: Number(v && v.correct) || 0 }))
      .filter((e) => e.total > 0)
      .sort((a, b) => b.total - a.total || a.id.localeCompare(b.id));
    if (!entries.length) {
      els.typeTable.innerHTML =
        '<p class="muted small">Chưa có số liệu theo loại. Hãy luyện vài đề — độ chính xác từng loại sẽ hiện ở đây.</p>';
      return;
    }
    els.typeTable.innerHTML = `
      <div class="table-wrap"><table class="table">
        <thead><tr><th>Loại tín hiệu</th><th class="num">Đúng</th><th class="num">Tổng đề</th><th class="num">Chính xác</th></tr></thead>
        <tbody>
          ${entries
            .map((e) => {
              const t = typeAccuracy(state.stats, e.id);
              const accText = t.accuracy === null ? '—' : `${pctVi(t.accuracy)}%`;
              return `<tr><td>${escapeHtml(typeLabel(e.id))}</td><td class="num">${e.correct}</td><td class="num">${e.total}</td><td class="num">${accText}</td></tr>`;
            })
            .join('')}
        </tbody>
      </table></div>`;
  }

  function updateTypeHint() {
    if (state.type === 'random') {
      els.typeHint.textContent =
        'Chế độ ngẫu nhiên: bạn không được biết trước loại tín hiệu — hãy tự nhận diện như giao dịch thật.';
    } else {
      els.typeHint.textContent = typeDescription(state.type) || '';
    }
  }

  function renderTypeOptions() {
    const list = state.types.length
      ? state.types
      : Object.entries(TYPE_INFO).map(([id, v]) => ({ id, name: v.name, description: v.description }));
    els.type.innerHTML = [
      `<option value="random"${state.type === 'random' ? ' selected' : ''}>Ngẫu nhiên (tự nhận diện)</option>`,
      ...list.map(
        (t) =>
          `<option value="${escapeHtml(String(t.id))}"${state.type === t.id ? ' selected' : ''}>${escapeHtml(String(t.name || t.id))}</option>`
      ),
    ].join('');
    if (state.type !== 'random' && !list.some((t) => t.id === state.type)) {
      state.type = 'random';
      els.type.value = 'random';
    }
    updateTypeHint();
  }

  async function loadTypes() {
    try {
      const list = await fetchJson('/api/signals/types');
      state.types = Array.isArray(list) ? list.filter((t) => t && t.id) : [];
    } catch (err) {
      console.error(err);
      state.types = [];
    }
    renderTypeOptions();
    renderTypeTable();
  }

  /* ---- Biểu đồ câu hỏi ---- */

  function createChart(canvas) {
    const c = new CandleChart(canvas);
    const baseRender = c.render.bind(c);
    c.render = function () {
      baseRender();
      drawZone();
    };
    return c;
  }

  /* Tô vùng tín hiệu bằng canvas phủ lên biểu đồ (không sửa chart.js). */
  function drawZone() {
    const cv = q.zone;
    if (!cv) return;
    const w = cv.clientWidth;
    const h = cv.clientHeight;
    if (w <= 0 || h <= 0) return;
    const dpr = window.devicePixelRatio || 1;
    const bw = Math.round(w * dpr);
    const bh = Math.round(h * dpr);
    if (cv.width !== bw) cv.width = bw;
    if (cv.height !== bh) cv.height = bh;
    const ctx = cv.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const d = state.drill;
    if (!state.answered || !chart || !d || !d.zone) return;
    try {
      const L = chart._layout();
      const range = chart._mainRange();
      if (!L || !range || !L.n) return;
      const pLow = Number(d.zone.price_low);
      const pHigh = Number(d.zone.price_high);
      if (!isFinite(pLow) || !isFinite(pHigh) || pHigh <= pLow) return;
      const yMain = (p) => L.mainBottom - ((p - range.min) / (range.max - range.min)) * L.mainH;
      const fromI = Math.max(0, Math.min(L.n - 1, Math.round(Number(d.zone.from_index) || 0)));
      const toI = Math.max(fromI, Math.min(L.n - 1, Math.round(Number(d.zone.to_index) || fromI)));
      const half = Math.max(2, (L.plotW / L.n) * 0.5);
      const x1 = chart._xAt(L, fromI) - half;
      const x2 = chart._xAt(L, toI) + half;
      const y1 = yMain(pHigh);
      const y2 = yMain(pLow);
      ctx.fillStyle = 'rgba(184, 134, 11, 0.13)';
      ctx.fillRect(x1, y1, x2 - x1, y2 - y1);
      ctx.strokeStyle = 'rgba(184, 134, 11, 0.85)';
      ctx.setLineDash([5, 4]);
      ctx.lineWidth = 1.2;
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      ctx.setLineDash([]);
    } catch (err) {
      /* nếu chart đổi cấu trúc nội bộ thì bỏ qua việc tô vùng */
    }
  }

  function signalBarOf(d) {
    const idx = Math.max(0, Math.min(Number(d.signal_index) || 0, d.bars.length - 1));
    return { index: idx, bar: d.bars[idx] };
  }

  function updateChart(futureCount) {
    const d = state.drill;
    if (!d || !chart) return;
    const fut = d.future.slice(0, Math.max(0, Math.min(futureCount, d.future.length)));
    const visible = d.bars.concat(fut);
    /* Chế độ ngẫu nhiên chưa chốt → cấu hình trung lập; đã chốt → cấu hình đúng loại.
       Overlays/panes/legend tính trên `visible` (d.bars + nến tương lai) để EMA,
       Bollinger, RSI, MACD chạy tiếp qua các nến được phát thêm. Marker lấy từ
       bản tính trên d.bars (baseCfg/revealCfg lúc renderQuestion) để các đỉnh/đáy
       phân kỳ không dịch chuyển khi nến tương lai xuất hiện. */
    const cfgType = chartTypeFor(state.type, d.type, state.answered);
    const fullCfg = buildChartConfig(cfgType, visible);
    const barCfg = cfgType === 'random' ? state.baseCfg : state.revealCfg;
    chart.setBars(visible);
    chart.setOverlays(fullCfg.overlays);
    chart.setPanes(fullCfg.panes);
    const markers = barCfg.markers.slice();
    const sig = signalBarOf(d);
    if (sig.bar) markers.push({ index: sig.index, price: sig.bar.h, text: 'Tín hiệu', color: '#b8860b' });
    if (state.exitMarker && fut.length >= d.future.length) markers.push(state.exitMarker);
    chart.setMarkers(markers);
    chart.setLines(state.answered ? state.resultLines : []);
    if (q.legend) {
      const items = legendItemsHtml(fullCfg.legend);
      if (q.legend.innerHTML !== items) q.legend.innerHTML = items;
    }
    chart.schedule();
  }

  /* ---- Hiển thị một đề ---- */

  function renderQuestion(d) {
    const sig = signalBarOf(d);
    /* Trước khi chốt: chế độ ngẫu nhiên dựng cấu hình trung lập (chartTypeFor trả
       'random') để không lộ loại đề; sau khi chốt chuyển sang cấu hình đúng loại. */
    state.baseCfg = buildChartConfig(chartTypeFor(state.type, d.type, false), d.bars);
    state.revealCfg = buildChartConfig(d.type, d.bars);
    const showType = state.type !== 'random';
    const safeCorrect = CHOICE_LABELS[d.correct] ? d.correct : 'stand_aside';
    els.drillArea.innerHTML = `
      <section class="panel drill-question">
        <div class="drill-qhead">
          <span class="badge green">XAU/USD · ${escapeHtml(String(d.timeframe || 'H1'))}</span>
          ${showType ? `<span class="badge gold">${escapeHtml(drillTypeLabel(d))}</span>` : '<span class="badge">Đề ngẫu nhiên — tự nhận diện</span>'}
          <span class="badge">Dữ liệu mô phỏng</span>
          <span class="muted small">Mã đề ${state.seed}</span>
          <span class="drill-timer js-timerbox hidden">⏱ <b class="js-timer-val">—</b></span>
        </div>
        <div class="chart-wrap drill-chart-wrap">
          <canvas class="drill-canvas" aria-label="Biểu đồ nến luyện tín hiệu"></canvas>
          <canvas class="drill-zone-canvas js-zone" aria-hidden="true"></canvas>
        </div>
        ${legendBlockHtml(state.baseCfg.legend)}
        <div class="drill-answer">
          <div class="drill-choices" role="group" aria-label="Chọn cách xử lý tín hiệu">
            <button type="button" class="choice-btn buy js-choice" data-choice="buy">▲ Mua (Long)</button>
            <button type="button" class="choice-btn sell js-choice" data-choice="sell">▼ Bán (Short)</button>
            <button type="button" class="choice-btn aside js-choice" data-choice="stand_aside">Đứng ngoài</button>
          </div>
          <div class="drill-levels">
            <div class="field">
              <label for="drill-sl">Cắt lỗ (SL)</label>
              <input id="drill-sl" class="js-sl" type="number" step="0.01" inputmode="decimal" placeholder="—">
            </div>
            <div class="field">
              <label for="drill-tp">Chốt lời (TP)</label>
              <input id="drill-tp" class="js-tp" type="number" step="0.01" inputmode="decimal" placeholder="—">
            </div>
            <button type="button" class="btn small js-suggest">Gợi ý ATR</button>
            <p class="muted small drill-atr-note">ATR(14) ≈ <b>${formatPrice(d.atr)}</b> USD · gợi ý SL = 1,5×ATR,
            TP = 3×ATR so với giá nến tín hiệu (${formatPrice(sig.bar ? sig.bar.c : NaN)} USD).</p>
          </div>
          <p class="form-error js-ans-error" hidden></p>
          <button type="button" class="btn primary drill-submit js-submit">Chốt lựa chọn</button>
        </div>
        <section class="drill-result js-result hidden" aria-live="polite"></section>
      </section>`;

    q.choiceBtns = Array.from(els.drillArea.querySelectorAll('.js-choice'));
    q.sl = els.drillArea.querySelector('.js-sl');
    q.tp = els.drillArea.querySelector('.js-tp');
    q.suggest = els.drillArea.querySelector('.js-suggest');
    q.submit = els.drillArea.querySelector('.js-submit');
    q.ansError = els.drillArea.querySelector('.js-ans-error');
    q.result = els.drillArea.querySelector('.js-result');
    q.zone = els.drillArea.querySelector('.js-zone');
    q.legend = els.drillArea.querySelector('.drill-legend');
    q.timerBox = els.drillArea.querySelector('.js-timerbox');
    q.timerVal = els.drillArea.querySelector('.js-timer-val');

    if (chart) {
      chart.destroy();
      chart = null;
    }
    chart = createChart(els.drillArea.querySelector('.drill-canvas'));

    q.choiceBtns.forEach((btn) => {
      btn.addEventListener('click', () => choose(btn.dataset.choice));
    });
    q.suggest.addEventListener('click', () => {
      if (state.choice && state.choice !== 'stand_aside') fillSuggest(state.choice);
    });
    q.sl.addEventListener('input', () => {
      q.ansError.hidden = true;
    });
    q.tp.addEventListener('input', () => {
      q.ansError.hidden = true;
    });
    q.submit.addEventListener('click', () => submitAnswer(''));

    state.choice = null;
    state.answered = false;
    state.revealed = 0;
    state.exitMarker = null;
    state.resultLines = [];
    updateChart(0);
  }

  function fillSuggest(choice) {
    const d = state.drill;
    if (!d) return;
    const sig = signalBarOf(d);
    if (!sig.bar) return;
    const lv = suggestLevels(sig.bar.c, d.atr, choice);
    if (!lv) return;
    q.sl.value = String(lv.sl);
    q.tp.value = String(lv.tp);
    q.ansError.hidden = true;
  }

  function choose(c, auto = false) {
    if (state.answered || !state.drill) return;
    state.choice = c;
    q.choiceBtns.forEach((btn) => btn.classList.toggle('active', btn.dataset.choice === c));
    if (c === 'stand_aside') {
      q.sl.value = '';
      q.tp.value = '';
      q.sl.disabled = true;
      q.tp.disabled = true;
    } else {
      q.sl.disabled = false;
      q.tp.disabled = false;
      fillSuggest(c);
    }
    q.ansError.hidden = true;
    if (!auto) q.submit.focus();
  }

  /* ---- Đồng hồ đếm ngược ---- */

  function stopTimer() {
    clearInterval(timers.clock);
    timers.clock = 0;
  }

  function updateTimerUI() {
    if (!q.timerBox) return;
    if (!state.timerSec || state.answered || !state.drill) {
      q.timerBox.classList.add('hidden');
      return;
    }
    q.timerBox.classList.remove('hidden');
    q.timerVal.textContent = `${Math.max(0, timers.timeLeft)}s`;
    q.timerBox.classList.toggle('warn', timers.timeLeft <= 10);
  }

  function startTimer() {
    stopTimer();
    if (!state.timerSec || state.answered || !state.drill) {
      updateTimerUI();
      return;
    }
    timers.timeLeft = state.timerSec;
    updateTimerUI();
    timers.clock = setInterval(() => {
      timers.timeLeft -= 1;
      updateTimerUI();
      if (timers.timeLeft <= 0) {
        stopTimer();
        if (!state.answered && state.drill) {
          choose('stand_aside', true);
          submitAnswer('Hết giờ — hệ thống tự động chọn “Đứng ngoài”');
        }
      }
    }, 1000);
  }

  /* ---- Nạp đề mới ---- */

  function renderQuickBadge() {
    if (!state.quick) {
      els.quickBadge.classList.add('hidden');
      els.quickBadge.textContent = '';
      return;
    }
    els.quickBadge.classList.remove('hidden');
    if (state.quick.done >= state.quick.total) {
      els.quickBadge.textContent = `Nhanh 10 đề — hoàn thành ${state.quick.done}/${state.quick.total}`;
    } else {
      els.quickBadge.textContent = `Nhanh 10 đề — đang làm đề ${Math.min(state.quick.done + 1, state.quick.total)}/${state.quick.total}`;
    }
  }

  async function newDrill() {
    if (state.loading || !state.alive) return;
    state.loading = true;
    setBusy(true);
    clearInterval(timers.anim);
    timers.anim = 0;
    stopTimer();
    els.setupError.hidden = true;
    els.setupError.textContent = '';
    renderQuickBadge();
    els.drillArea.innerHTML = '<div class="page-loading">Đang nạp đề…</div>';
    try {
      const seed = Math.floor(Math.random() * 2147483648);
      state.seed = seed;
      const data = await fetchJson(`/api/signals/drill${toQuery({ type: state.type, seed })}`);
      if (!state.alive) return;
      if (
        !data ||
        !Array.isArray(data.bars) ||
        !data.bars.length ||
        !Array.isArray(data.future) ||
        !data.future.length
      ) {
        throw new ApiError('Đề luyện trả về không hợp lệ. Hãy nạp đề khác.');
      }
      state.drill = data;
      renderQuestion(data);
      startTimer();
    } catch (err) {
      console.error(err);
      if (!state.alive) return;
      els.drillArea.innerHTML = `
        <section class="panel error-panel">
          <h2>Không nạp được đề luyện</h2>
          <p class="muted">${escapeHtml(errorMessage(err))}</p>
          <button type="button" class="btn js-retry">Thử lại</button>
        </section>`;
      els.drillArea.querySelector('.js-retry').addEventListener('click', newDrill);
    } finally {
      state.loading = false;
      setBusy(false);
    }
  }

  /* ---- Chốt lựa chọn, phát nến tương lai, chấm điểm ---- */

  function setAnsweredUI() {
    q.choiceBtns.forEach((b) => {
      b.disabled = true;
    });
    q.submit.disabled = true;
    q.sl.disabled = true;
    q.tp.disabled = true;
    q.suggest.disabled = true;
    q.timerBox.classList.add('hidden');
  }

  function submitAnswer(note) {
    const d = state.drill;
    if (state.answered || !d || state.loading) return;
    q.ansError.hidden = true;
    q.ansError.textContent = '';
    const fail = (m) => {
      q.ansError.hidden = false;
      q.ansError.textContent = m;
    };
    const choice = state.choice;
    if (!choice) {
      fail('Hãy chọn Mua, Bán hoặc Đứng ngoài trước khi chốt.');
      return;
    }
    const sig = signalBarOf(d);
    const entry = sig.bar ? Number(sig.bar.c) : NaN;
    let trade = null;
    if (choice !== 'stand_aside') {
      const slRaw = q.sl.value === '' ? NaN : Number(q.sl.value);
      const tpRaw = q.tp.value === '' ? NaN : Number(q.tp.value);
      if (!isFinite(slRaw) || !isFinite(tpRaw) || slRaw <= 0 || tpRaw <= 0) {
        fail('Hãy nhập SL và TP (bấm “Gợi ý ATR” nếu chưa có).');
        return;
      }
      trade = evaluateTrade({ choice, entry, sl: slRaw, tp: tpRaw, future: d.future });
      if (!trade) {
        fail(
          choice === 'buy'
            ? 'Lệnh Mua cần SL thấp hơn và TP cao hơn giá đóng của nến tín hiệu.'
            : 'Lệnh Bán cần SL cao hơn và TP thấp hơn giá đóng của nến tín hiệu.'
        );
        return;
      }
      state.resultLines = [
        { price: entry, color: '#b8860b', label: 'Vào lệnh' },
        { price: Number(q.sl.value), color: '#a8402f', label: 'SL' },
        { price: Number(q.tp.value), color: '#346538', label: 'TP' },
      ];
    }
    state.answered = true;
    stopTimer();
    setAnsweredUI();
    const safeCorrect = CHOICE_LABELS[d.correct] ? d.correct : 'stand_aside';
    const correct = choice === safeCorrect;
    const r = choice === 'stand_aside' ? null : trade.r;
    updateChart(0);
    startReveal(trade, { choice, correct, r, note: note || '' });
  }

  function startReveal(trade, info) {
    const d = state.drill;
    if (!d) return;
    q.submit.textContent = 'Đang phát nến tương lai…';
    let k = 0;
    state.revealed = 0;
    clearInterval(timers.anim);
    timers.anim = setInterval(() => {
      k += 1;
      state.revealed = k;
      updateChart(k);
      if (k >= d.future.length) {
        clearInterval(timers.anim);
        timers.anim = 0;
        if (trade) {
          state.exitMarker = {
            index: signalBarOf(d).index + trade.exitIndex,
            price: trade.exitPrice,
            text: 'Thoát',
            color: trade.win ? '#346538' : '#a8402f',
          };
        }
        updateChart(d.future.length);
        finishDrill({ trade, ...info });
      }
    }, 60);
  }

  function finishDrill(payload) {
    const d = state.drill;
    if (!d) return;
    const { choice, correct, r, trade, note } = payload;
    drawZone();
    state.stats = applyDrillResult(state.stats, { type: d.type, correct, r });
    save(STATS_KEY, state.stats);
    renderStatsBar();
    renderTypeTable();
    if (q.submit) q.submit.textContent = 'Đã chốt';
    if (state.quick) {
      const qk = state.quick;
      qk.done += 1;
      if (correct) qk.correct += 1;
      qk.streak = correct ? qk.streak + 1 : 0;
      qk.bestStreak = Math.max(qk.bestStreak, qk.streak);
      const rNum = Number(r);
      if (trade && isFinite(rNum)) qk.rSum += rNum;
      qk.rows.push({ type: d.type, correct });
      renderQuickBadge();
    }
    renderResult({ choice, correct, r, trade, note });
    if (state.quick && state.quick.done >= state.quick.total) renderQuickSummary();
  }

  function renderResult({ choice, correct, r, trade, note }) {
    const d = state.drill;
    const qk = state.quick;
    const rows = [];
    rows.push([
      'Lựa chọn của bạn',
      `<b>${escapeHtml(CHOICE_LABELS[choice] || String(choice))}</b>${note ? ` <span class="muted small">(${escapeHtml(note)})</span>` : ''}`,
    ]);
    const correctCls = d.correct === 'buy' ? 'pos' : d.correct === 'sell' ? 'neg' : '';
    rows.push([
      'Đáp án đúng',
      `<b class="${correctCls}">${escapeHtml(CHOICE_LABELS[d.correct] || String(d.correct))}</b>`,
    ]);
    if (trade) {
      const rCls = trade.r > 0 ? 'pos' : trade.r < 0 ? 'neg' : '';
      rows.push([
        'Kết quả theo R',
        `<b class="${rCls}">${fmtR(trade.r)}</b> — ${EXIT_LABELS[trade.reason] || trade.reason} ở nến tương lai thứ ${trade.exitIndex + 1} (giá ${formatPrice(trade.exitPrice)} USD)`,
      ]);
    } else if (choice === 'stand_aside') {
      rows.push(['Kết quả', 'Không vào lệnh — không mất vốn, R = 0.']);
    }
    rows.push(['Số nến tương lai đã phát', `${d.future.length}`]);
    const desc = typeDescription(d.type);
    const checklist = Array.isArray(d.checklist) ? d.checklist.filter(Boolean) : [];
    q.result.innerHTML = `
      <div class="drill-verdict ${correct ? 'ok' : 'bad'}">${correct ? '✔ Chính xác!' : '✘ Chưa chính xác'}</div>
      <div class="table-wrap"><table class="table drill-result-table">
        <tbody>
          ${rows.map(([k, v]) => `<tr><th scope="row">${k}</th><td>${v}</td></tr>`).join('')}
        </tbody>
      </table></div>
      <h3>Loại tín hiệu: ${escapeHtml(drillTypeLabel(d))}</h3>
      ${desc ? `<p class="muted small">${escapeHtml(desc)}</p>` : ''}
      ${d.explanation ? `<p>${escapeHtml(String(d.explanation)).replaceAll('\n', '<br>')}</p>` : ''}
      ${checklist.length ? `<h3>Checklist tự kiểm</h3><ul class="drill-checklist">${checklist.map((c) => `<li>${escapeHtml(String(c))}</li>`).join('')}</ul>` : ''}
      <p class="disclaimer">Kết quả sinh từ dữ liệu mô phỏng theo seed ${state.seed} — mang tính giáo dục, không phải khuyến nghị đầu tư.</p>
      <div class="drill-next">
        ${qk && qk.done < qk.total ? `<button type="button" class="btn primary js-next-drill">Đề tiếp theo (${qk.done}/${qk.total})</button>` : ''}
        ${!qk ? '<button type="button" class="btn primary js-next-drill">Đề mới</button>' : ''}
        ${qk && qk.done >= qk.total ? '<span class="badge gold">Đã đủ 10 đề — xem tổng kết bên dưới</span>' : ''}
      </div>`;
    q.result.classList.remove('hidden');
    const nextBtn = q.result.querySelector('.js-next-drill');
    if (nextBtn) nextBtn.addEventListener('click', newDrill);
    q.result.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  /* ---- Chế độ Nhanh 10 đề ---- */

  function startQuick() {
    state.quick = { total: 10, done: 0, correct: 0, streak: 0, bestStreak: 0, rSum: 0, rows: [] };
    els.quickSummary.classList.add('hidden');
    els.quickSummary.innerHTML = '';
    newDrill();
  }

  function renderQuickSummary() {
    const qk = state.quick;
    if (!qk) return;
    const acc = qk.done ? Math.round((qk.correct / qk.done) * 1000) / 10 : 0;
    const byTypeMap = {};
    for (const row of qk.rows) {
      const rec = byTypeMap[row.type] || (byTypeMap[row.type] = { total: 0, correct: 0 });
      rec.total += 1;
      if (row.correct) rec.correct += 1;
    }
    const rowsHtml = Object.entries(byTypeMap)
      .map(([id, v]) => {
        const accT = v.total ? Math.round((v.correct / v.total) * 1000) / 10 : 0;
        return `<tr><td>${escapeHtml(typeLabel(id))}</td><td class="num">${v.correct}</td><td class="num">${v.total}</td><td class="num">${pctVi(accT)}%</td></tr>`;
      })
      .join('');
    els.quickSummary.innerHTML = `
      <h2>Tổng kết “Nhanh 10 đề”</h2>
      <div class="stat-grid">
        <div class="stat-cell"><span>Số đề đúng</span><b>${qk.correct}/${qk.done}</b></div>
        <div class="stat-cell"><span>Chính xác</span><b>${pctVi(acc)}%</b></div>
        <div class="stat-cell"><span>Chuỗi đúng dài nhất</span><b>${qk.bestStreak}</b></div>
        <div class="stat-cell"><span>Tổng R các lệnh đã vào</span><b class="${qk.rSum > 0 ? 'pos' : qk.rSum < 0 ? 'neg' : ''}">${fmtR(qk.rSum)}</b></div>
      </div>
      <h3>Chi tiết theo loại tín hiệu</h3>
      <div class="table-wrap"><table class="table">
        <thead><tr><th>Loại tín hiệu</th><th class="num">Đúng</th><th class="num">Tổng đề</th><th class="num">Chính xác</th></tr></thead>
        <tbody>${rowsHtml}</tbody>
      </table></div>
      <div class="drill-next">
        <button type="button" class="btn primary js-exit-quick">Luyện tiếp — thoát nhanh 10 đề</button>
        <button type="button" class="btn js-again-quick">Chạy lại 10 đề</button>
      </div>
      <p class="disclaimer">Toàn bộ quá trình luyện: ${state.stats.correct}/${state.stats.total} đề đúng (${pctVi(overallAccuracy(state.stats))}% chính xác) — lưu trên trình duyệt của bạn.</p>`;
    els.quickSummary.classList.remove('hidden');
    els.quickSummary.querySelector('.js-exit-quick').addEventListener('click', () => {
      state.quick = null;
      renderQuickBadge();
      els.quickSummary.classList.add('hidden');
      newDrill();
    });
    els.quickSummary.querySelector('.js-again-quick').addEventListener('click', startQuick);
    els.quickSummary.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  /* ---- Gắn sự kiện và khởi tạo ---- */

  els.type.addEventListener('change', () => {
    state.type = els.type.value;
    persistSettings();
    updateTypeHint();
  });
  els.timer.addEventListener('change', () => {
    state.timerSec = Number(els.timer.value) || 0;
    persistSettings();
    if (state.drill && !state.answered) startTimer();
  });
  els.load.addEventListener('click', newDrill);
  els.quick.addEventListener('click', startQuick);

  renderStatsBar();
  renderTypeTable();
  renderTypeOptions();
  renderQuickBadge();

  await loadTypes();
  if (!state.alive) return;
  await newDrill();

  return function cleanup() {
    state.alive = false;
    stopTimer();
    clearInterval(timers.anim);
    timers.anim = 0;
    if (chart) {
      chart.destroy();
      chart = null;
    }
  };
}
