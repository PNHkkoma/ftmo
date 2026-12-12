/* Phân tích (V2) — trang #/phan-tich.
   100% giá thật XAU/USD: không còn seed hay nguồn mô phỏng. Chọn "Mới nhất" hoặc
   một ngày giờ trong quá khứ (input datetime-local, giờ Việt Nam UTC+7) rồi
   POST /api/analysis {timeframe, at?, fundamentals?}. Checklist cơ bản tự điền
   từ macro_auto (kèm số và ngày số liệu), người dùng đổi được rồi bấm Áp dụng.
   Báo cáo có thêm: Tin vừa qua, Sắp tới trong 7 ngày, Nhìn lại (đóng sẵn). */

import { api, errorMessage, formatPrice, formatVNDate, formatVNDateTime } from '../api.js';
import { load, save } from '../storage.js';
import { CandleChart } from '../chart.js';
import { atr, bollinger, closes, ema, macd, rsi, sma } from '../indicators.js';

const BAR_COUNT = 400;
const FETCH_BARS = 2000;
const MIN_BARS = 40;
const CHART_MAIN_MIN_PX = 220;
const CHART_CHROME_PX = 32;
const CHART_PANE_PX = 82;
const VN_MS = 7 * 3600 * 1000;

const TIMEFRAMES = [
  { value: 'M15', label: 'M15 · 15 phút' },
  { value: 'H1', label: 'H1 · 1 giờ' },
  { value: 'H4', label: 'H4 · 4 giờ' },
  { value: 'D1', label: 'D1 · 1 ngày' },
];

const TREND_LABEL = { tang: 'Tăng', giam: 'Giảm', di_ngang: 'Đi ngang', khong_co: 'Không có dữ liệu' };
const BIAS_LABEL = { tang: 'Thiên hướng tăng', giam: 'Thiên hướng giảm', trung_lap: 'Trung lập' };
const BIAS_CLASS = { tang: 'badge green', giam: 'badge red', trung_lap: 'badge' };
const FIB_KEYS = ['23.6', '38.2', '50.0', '61.8', '78.6'];
const PIVOT_KEYS = ['r3', 'r2', 'r1', 'p', 's1', 's2', 's3'];
const SCENARIO_LABEL = { bull: 'Kịch bản tăng', bear: 'Kịch bản giảm', none: 'Không kịch bản nào kích hoạt' };

const DIR_LABEL = { up: 'Đang tăng', down: 'Đang giảm', flat: 'Đi ngang' };
const FED_LABEL = { hawkish: 'Diều hâu — thắt chặt', dovish: 'Bồ câu — nới lỏng', neutral: 'Trung lập' };

const FUND_FIELDS = [
  {
    key: 'real_yield',
    label: 'Lãi suất thực',
    options: [
      ['up', 'Đang tăng'],
      ['down', 'Đang giảm'],
      ['flat', 'Đi ngang'],
    ],
  },
  {
    key: 'dxy',
    label: 'Chỉ số USD (DXY)',
    options: [
      ['up', 'Đang tăng'],
      ['down', 'Đang giảm'],
      ['flat', 'Đi ngang'],
    ],
  },
  {
    key: 'fed',
    label: 'Chiến lược Fed',
    options: [
      ['hawkish', 'Diều hâu — thắt chặt'],
      ['dovish', 'Bồ câu — nới lỏng'],
      ['neutral', 'Trung lập'],
    ],
  },
  {
    key: 'geopolitics',
    label: 'Rủi ro địa chính trị',
    options: [
      ['high', 'Cao'],
      ['normal', 'Bình thường'],
      ['low', 'Thấp'],
    ],
  },
  {
    key: 'cb_buying',
    label: 'NHTW mua vàng',
    options: [
      ['strong', 'Mạnh'],
      ['normal', 'Bình thường'],
      ['weak', 'Yếu'],
    ],
  },
];

const AUTO_FUND_KEYS = ['real_yield', 'dxy', 'fed'];

const TOGGLES = [
  { key: 'ma', label: 'MA 20/50' },
  { key: 'ema', label: 'EMA 20/50/200' },
  { key: 'bb', label: 'Bollinger' },
  { key: 'fib', label: 'Fibonacci' },
  { key: 'pivot', label: 'Pivot' },
  { key: 'rsi', label: 'RSI' },
  { key: 'macd', label: 'MACD' },
  { key: 'atr', label: 'ATR' },
];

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
  return n.toLocaleString('vi-VN', { maximumFractionDigits: 2 });
}

function fmtSigned(v) {
  const n = Number(v);
  if (!isFinite(n)) return '—';
  const abs = Math.abs(n).toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (n > 0) return `+${abs}`;
  if (n < 0) return `−${abs}`;
  return abs;
}

/** Epoch giây từ số (giây/ms) hoặc chuỗi ISO; null nếu không đọc được. */
export function toEpoch(v) {
  if (v === null || v === undefined || v === '') return null;
  if (typeof v === 'number' && isFinite(v)) return v > 1e12 ? Math.floor(v / 1000) : Math.floor(v);
  const n = Number(v);
  if (String(v).trim() !== '' && isFinite(n)) return n > 1e12 ? Math.floor(n / 1000) : Math.floor(n);
  const ms = Date.parse(String(v));
  return isFinite(ms) ? Math.floor(ms / 1000) : null;
}

/** "12/04/2013" theo giờ Việt Nam (UTC+7) từ epoch giây; '' nếu sai. */
export function vnDate(epochSec) {
  const d = new Date(Number(epochSec) * 1000 + VN_MS);
  if (isNaN(d.getTime())) return '';
  const day = String(d.getUTCDate()).padStart(2, '0');
  const month = String(d.getUTCMonth() + 1).padStart(2, '0');
  return `${day}/${month}/${d.getUTCFullYear()}`;
}

/** "14:30" theo giờ Việt Nam (UTC+7) từ epoch giây; '' nếu sai. */
export function vnClock(epochSec) {
  const d = new Date(Number(epochSec) * 1000 + VN_MS);
  if (isNaN(d.getTime())) return '';
  return `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`;
}

/** "12/04/2013 14:30" theo giờ Việt Nam; '' nếu sai. */
export function vnDateTime(epochSec) {
  const date = vnDate(epochSec);
  if (!date) return '';
  return `${date} ${vnClock(epochSec)}`;
}

/** Giá trị input datetime-local → epoch giây, hiểu là giờ Việt Nam (UTC+7). */
export function localInputToEpoch(value) {
  const s = String(value || '').trim();
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/.test(s)) return null;
  const iso = s.length === 16 ? `${s}:00` : s;
  const ms = Date.parse(`${iso}+07:00`);
  return isFinite(ms) ? Math.floor(ms / 1000) : null;
}

/** Epoch giây → giá trị input datetime-local theo giờ Việt Nam. */
export function epochToLocalInput(epochSec) {
  const t = toEpoch(epochSec);
  if (t === null) return '';
  const d = new Date(t * 1000 + VN_MS);
  const p = (x) => String(x).padStart(2, '0');
  return `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())}T${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`;
}

/**
 * Dựng thân yêu cầu POST /api/analysis theo hợp đồng V2:
 * {timeframe, at?, fundamentals?} — không còn seed và source.
 */
export function buildAnalysisPayload({ timeframe, at = null, fundamentals = null } = {}) {
  const payload = { timeframe: String(timeframe || 'H1') };
  const t = toEpoch(at);
  if (t !== null && t > 0) payload.at = t;
  if (fundamentals && typeof fundamentals === 'object' && !Array.isArray(fundamentals)) {
    payload.fundamentals = { ...fundamentals };
  }
  return payload;
}

/** Phần mô tả số và ngày của một chỉ số macro_auto, ví dụ "1,85% · đổi −0,12 · số liệu 01/11/2026". */
function macroDetail(part, unit) {
  if (!part || typeof part !== 'object') return '';
  const bits = [];
  if (isFinite(Number(part.value))) bits.push(`${fmtNum(part.value)}${unit || ''}`);
  /* macro_auto.change (và change_points của máy chủ) là mức đổi so với 20 số liệu trước. */
  if (isFinite(Number(part.change))) bits.push(`đổi ${fmtSigned(part.change)} so với 20 số liệu trước`);
  const dateTxt = part.date ? vnDate(toEpoch(part.date)) : '';
  if (dateTxt) bits.push(`số liệu ngày ${dateTxt}`);
  return bits.length ? ` — ${bits.join(' · ')}` : '';
}

/**
 * Gộp số liệu change_points do máy chủ trả về (so với 20 số liệu trước) vào
 * macro_auto: phần tử có `change`/`date` hợp lệ sẽ đè phần tương ứng. Hàm thuần,
 * không có change_points thì trả nguyên macro_auto.
 */
export function mergeChangePoints(macroAuto, changePoints) {
  const m = macroAuto && typeof macroAuto === 'object' ? macroAuto : {};
  const cp = changePoints && typeof changePoints === 'object' && !Array.isArray(changePoints) ? changePoints : null;
  if (!cp) return m;
  const mergeOne = (part, extra) => {
    if (!extra || typeof extra !== 'object') return part;
    const merged = part && typeof part === 'object' ? { ...part } : {};
    if (isFinite(Number(extra.change))) merged.change = Number(extra.change);
    if (extra.date) merged.date = extra.date;
    if (isFinite(Number(extra.value))) merged.value = Number(extra.value);
    return merged;
  };
  return {
    ...m,
    real_yield: mergeOne(m.real_yield, cp.real_yield),
    dxy: mergeOne(m.dxy, cp.dxy),
    fed: mergeOne(m.fed, cp.fed),
  };
}

/**
 * Tự điền checklist từ macro_auto (chỉ các khóa chưa do người dùng tự chỉnh).
 * Trả { values, notes } — notes là các dòng giải thích kèm số và ngày.
 */
export function applyMacroAuto(current, macroAuto, userSet = {}) {
  const m = macroAuto && typeof macroAuto === 'object' ? macroAuto : {};
  const values = { ...current };
  const notes = [];
  const locked = (k) => userSet && userSet[k];
  const ry = m.real_yield;
  if (ry && DIR_LABEL[ry.dir]) {
    notes.push(`<b>Lãi suất thực:</b> ${DIR_LABEL[ry.dir].toLowerCase()}${macroDetail(ry, '%')}`);
    if (!locked('real_yield')) values.real_yield = ry.dir;
  }
  const dx = m.dxy;
  if (dx && DIR_LABEL[dx.dir]) {
    notes.push(`<b>Chỉ số USD (DXY):</b> ${DIR_LABEL[dx.dir].toLowerCase()}${macroDetail(dx, '')}`);
    if (!locked('dxy')) values.dxy = dx.dir;
  }
  const fd = m.fed;
  if (fd && FED_LABEL[fd.dir]) {
    const bits = [];
    if (isFinite(Number(fd.rate))) bits.push(`lãi suất ${fmtNum(fd.rate)}%`);
    /* last_change là mức đổi điểm % gần nhất (số), date là ngày số liệu. */
    if (isFinite(Number(fd.last_change)) && Number(fd.last_change) !== 0) {
      bits.push(`đổi gần nhất ${fmtSigned(fd.last_change)} điểm`);
    } else if (isFinite(Number(fd.last_change))) {
      bits.push('giữ nguyên lãi suất gần nhất');
    }
    const dTxt = fd.date ? vnDate(toEpoch(fd.date)) : '';
    if (dTxt) bits.push(`số liệu ngày ${dTxt}`);
    notes.push(`<b>Fed:</b> ${FED_LABEL[fd.dir].toLowerCase()}${bits.length ? ` — ${bits.join(' · ')}` : ''}`);
    if (!locked('fed')) values.fed = fd.dir;
  }
  return { values, notes };
}

function normalizeToggles(raw) {
  const base = { ma: true, ema: true, bb: false, fib: false, pivot: false, rsi: true, macd: false, atr: false };
  if (!raw || typeof raw !== 'object') return base;
  for (const t of TOGGLES) {
    if (typeof raw[t.key] === 'boolean') base[t.key] = raw[t.key];
  }
  return base;
}

function neutralFund() {
  return { real_yield: 'flat', dxy: 'flat', fed: 'neutral', geopolitics: 'normal', cb_buying: 'normal' };
}

function impactBadge(impact) {
  const n = Number(impact);
  if (n >= 3) return '<span class="badge red">Quan trọng</span>';
  if (n === 2) return '<span class="badge gold">Trung bình</span>';
  return '';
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

/** Tên nước hiển thị: ưu tiên country_name từ máy chủ, fallback bảng mã phổ biến. */
export function countryLabel(item) {
  if (!item || typeof item !== 'object') return '';
  const direct = item.country_name ?? item.countryName;
  if (typeof direct === 'string' && direct.trim()) return direct.trim();
  const code = String(item.country || '').trim().toUpperCase();
  if (!code) return '';
  return COUNTRY_VI[code] || code;
}

function goldMoveText(move) {
  const n = Number(move);
  if (!isFinite(n)) return '';
  return `<span class="an-move ${n > 0 ? 'pos' : n < 0 ? 'neg' : ''}">Vàng ${fmtSigned(n)} USD trong nến chứa tin</span>`;
}

export async function render(root, params = {}) {
  const settings = load('analysis-settings', {}) || {};
  const st = {
    timeframe: TIMEFRAMES.some((t) => t.value === settings.timeframe) ? settings.timeframe : 'H1',
    at: null,
    range: null,
    bars: [],
    analysis: null,
    busy: false,
    toggles: normalizeToggles(load('analysis-toggles', null)),
    fundamentals: { ...neutralFund(), ...(load('analysis-fundamentals', null) || {}) },
    userSet: {},
    autoNotes: [],
  };
  /* Đến từ #/su-kien: #/phan-tich?at=<epoch> */
  const atParam = toEpoch(params && params.at);
  if (atParam !== null) {
    st.at = atParam;
    st.userSet = { real_yield: true, dxy: true, fed: true, geopolitics: true, cb_buying: true };
  }
  let chart = null;

  root.innerHTML = `
    <div class="stack">
      <section class="panel an-guide">
        <h2>Bắt đầu thế nào?</h2>
        <ul>
          <li><strong>Giá thật XAU/USD</strong> — toàn bộ phân tích chạy trên nến thật đã đóng; khoảng ngày khả dụng được ghi ở đầu báo cáo.</li>
          <li><strong>Thời điểm</strong> — để trống là phân tích mới nhất; nhập một ngày giờ trong quá khứ (giờ Việt Nam UTC+7) để nhìn lại thị trường lúc đó, kèm mục “Nhìn lại: điều gì đã xảy ra sau đó”.</li>
          <li><strong>Diều hâu / Bồ câu</strong> — Fed “diều hâu” thắt chặt tiền tệ (thường gây áp lực giảm giá vàng), “bồ câu” nới lỏng (thường hỗ trợ giá vàng). Checklist được tự điền từ số liệu vĩ mô thật, bạn vẫn sửa được.</li>
          <li><strong>MACD hist</strong> — histogram dương nghĩa là động lượng tăng đang mạnh lên, âm nghĩa là động lượng giảm chiếm ưu thế.</li>
          <li><strong>Vô hiệu hóa</strong> — mức giá làm kịch bản sai: kịch bản tăng bị vô hiệu khi giá đóng dưới mức đó, kịch bản giảm bị vô hiệu khi giá lấy lại mức đó.</li>
        </ul>
      </section>

      <section class="panel an-controls">
        <div class="an-control">
          <label for="an-tf">Khung thời gian</label>
          <select id="an-tf">
            ${TIMEFRAMES.map((t) => `<option value="${t.value}">${t.label}</option>`).join('')}
          </select>
        </div>
        <div class="an-control an-control-at">
          <label for="an-at">Thời điểm phân tích (giờ Việt Nam)</label>
          <div class="an-at-row">
            <input id="an-at" type="datetime-local" step="60">
            <button id="an-latest" class="btn small" type="button">Về mới nhất</button>
          </div>
        </div>
        <div class="an-control an-control-btn">
          <button id="an-run" class="btn gold" type="button">Chạy phân tích</button>
        </div>
        <p class="an-status muted small" id="an-status" role="status" aria-live="polite"></p>
        <p class="muted small an-range-note" id="an-range-note">Đang nạp khoảng dữ liệu…</p>
      </section>

      <section class="panel an-chart-card">
        <div class="an-chart-head">
          <h2>Biểu đồ nến</h2>
          <span class="badge green" id="an-data-badge">Giá thật XAU/USD</span>
          <span class="muted small" id="an-period"></span>
        </div>
        <div class="an-toggles" id="an-toggles"></div>
        <div class="chart-wrap an-chart-wrap">
          <canvas id="an-chart" role="img" aria-label="Biểu đồ nến giá vàng với các lớp chỉ báo"></canvas>
        </div>
        <p class="chart-note">Di chuột (hoặc chạm) trên biểu đồ để xem chi tiết từng nến. Bật/tắt các lớp chỉ báo phía trên biểu đồ.</p>
      </section>

      <section class="panel">
        <div class="section-head">
          <h2>Checklist cơ bản</h2>
          <span class="muted">Tự điền từ số liệu vĩ mô thật — bạn đổi được rồi bấm Áp dụng</span>
        </div>
        <div class="an-form-grid" id="an-fund-form"></div>
        <ul class="an-auto-note" id="an-auto-note"></ul>
        <div class="an-form-actions">
          <button id="an-apply" class="btn primary" type="button">Áp dụng vào kết luận</button>
          <button id="an-reset-fund" class="btn" type="button">Dùng lại số liệu tự điền</button>
        </div>
        <p class="an-note">Gợi ý: lãi suất thực giảm, DXY giảm, Fed bồ câu, rủi ro địa chính trị cao và NHTW mua mạnh thường hỗ trợ giá vàng.</p>
      </section>

      <div id="an-report">
        <section class="panel an-empty">
          <h2>Chưa có báo cáo</h2>
          <p class="muted">Bấm “Chạy phân tích” để tải dữ liệu thật và tạo báo cáo.</p>
        </section>
      </div>
    </div>`;

  const el = {
    tf: root.querySelector('#an-tf'),
    at: root.querySelector('#an-at'),
    latest: root.querySelector('#an-latest'),
    run: root.querySelector('#an-run'),
    status: root.querySelector('#an-status'),
    rangeNote: root.querySelector('#an-range-note'),
    period: root.querySelector('#an-period'),
    toggles: root.querySelector('#an-toggles'),
    canvas: root.querySelector('#an-chart'),
    fundForm: root.querySelector('#an-fund-form'),
    autoNote: root.querySelector('#an-auto-note'),
    apply: root.querySelector('#an-apply'),
    resetFund: root.querySelector('#an-reset-fund'),
    report: root.querySelector('#an-report'),
  };

  el.tf.value = st.timeframe;
  if (st.at !== null) el.at.value = epochToLocalInput(st.at);
  el.toggles.innerHTML = TOGGLES.map(
    (t) => `
      <label class="an-toggle">
        <input type="checkbox" data-toggle="${t.key}" ${st.toggles[t.key] ? 'checked' : ''}>
        <span class="chip">${t.label}</span>
      </label>`
  ).join('');

  function renderFundForm() {
    el.fundForm.innerHTML = FUND_FIELDS.map(
      (f) => `
        <div class="field">
          <label for="an-fund-${f.key}">${f.label}</label>
          <select id="an-fund-${f.key}" data-fund="${f.key}">
            ${f.options
              .map(
                ([value, label]) =>
                  `<option value="${value}" ${st.fundamentals[f.key] === value ? 'selected' : ''}>${label}</option>`
              )
              .join('')}
          </select>
        </div>`
    ).join('');
    el.autoNote.innerHTML = st.autoNotes.map((n) => `<li>${n}</li>`).join('');
  }

  function saveSettings() {
    save('analysis-settings', { timeframe: st.timeframe });
  }

  function setStatus(msg) {
    el.status.textContent = msg || '';
  }

  function periodText() {
    const bars = st.bars;
    if (!bars.length) return '';
    const first = vnDate(bars[0].t);
    const last = vnDate(bars[bars.length - 1].t);
    return `Khoảng dữ liệu: ${first} → ${last} (giờ Việt Nam)`;
  }

  async function loadStatus() {
    el.rangeNote.textContent = 'Đang nạp khoảng dữ liệu…';
    try {
      if (typeof api.getStatus !== 'function') throw new Error('Chưa có api.getStatus');
      const status = await api.getStatus();
      const meta = (status && status.meta) || {};
      const ranges = (status && status.ranges) || {};
      st.range = ranges[st.timeframe] || null;
      const parts = ['Dữ liệu giá thật XAU/USD'];
      /* ranges[tf].from/to là chuỗi ISO, meta.macro_to là "YYYY-MM-DD" —
         formatVNDate/formatVNDateTime đọc được cả ISO lẫn epoch giây. */
      if (st.range && st.range.from && st.range.to) {
        parts.push(`khung ${st.timeframe}: từ ${formatVNDate(st.range.from)} tới ${formatVNDate(st.range.to)}`);
        el.at.min = epochToLocalInput(st.range.from);
        el.at.max = epochToLocalInput(st.range.to);
      }
      if (meta.price_to) parts.push(`giá tới ${formatVNDateTime(meta.price_to)}`);
      if (meta.calendar_actual_to) parts.push(`lịch kinh tế tới ${formatVNDate(meta.calendar_actual_to)}`);
      if (meta.macro_to) parts.push(`vĩ mô tới ${formatVNDate(meta.macro_to)}`);
      el.rangeNote.textContent = `${parts.join(' · ')}. Nhập giờ Việt Nam (UTC+7).`;
    } catch (err) {
      console.error(err);
      el.rangeNote.textContent = 'Chưa đọc được khoảng dữ liệu từ máy chủ (api.getStatus chưa sẵn sàng). Bạn vẫn chạy phân tích được.';
    }
  }

  function renderEmpty(msg) {
    el.report.innerHTML = `
      <section class="panel an-empty">
        <h2>Chưa có dữ liệu để phân tích</h2>
        <p class="muted">${escapeHtml(msg || 'Bấm “Chạy phân tích” để tải dữ liệu và tạo báo cáo.')}</p>
        <button class="btn gold" type="button" id="an-empty-run">Chạy phân tích</button>
      </section>`;
    el.report.querySelector('#an-empty-run').addEventListener('click', runAll);
  }

  function renderError(msg) {
    el.report.innerHTML = `
      <section class="panel error-panel an-error">
        <h2>Không chạy được phân tích</h2>
        <p class="muted">${escapeHtml(msg)}</p>
        <button class="btn" type="button" id="an-retry">Thử lại</button>
      </section>`;
    el.report.querySelector('#an-retry').addEventListener('click', runAll);
  }

  function readFundamentals() {
    const out = {};
    for (const f of FUND_FIELDS) {
      const select = el.fundForm.querySelector(`select[data-fund="${f.key}"]`);
      out[f.key] = select ? select.value : st.fundamentals[f.key];
    }
    return out;
  }

  async function postAnalysis(fundamentals) {
    return api.postAnalysis(
      buildAnalysisPayload({ timeframe: st.timeframe, at: st.at, fundamentals })
    );
  }

  /** Lấy nến thật cho biểu đồ xem trước; biểu đồ cuối cùng lấy từ `bars` của /api/analysis. */
  async function loadBars() {
    const latest = await api.getHistory({ timeframe: st.timeframe, bars: FETCH_BARS });
    let bars = Array.isArray(latest.bars) ? latest.bars : [];
    if (st.at !== null) {
      const upTo = bars.filter((b) => Number(b.t) <= st.at);
      if (upTo.length >= MIN_BARS) {
        bars = upTo.slice(-BAR_COUNT);
      } else {
        let yearBars = [];
        const year = Number(new Date((st.at + 7 * 3600) * 1000).getUTCFullYear());
        try {
          const byYear = await api.getHistory({ timeframe: st.timeframe, bars: FETCH_BARS, year });
          yearBars = (Array.isArray(byYear.bars) ? byYear.bars : []).filter((b) => Number(b.t) <= st.at);
        } catch (err) {
          yearBars = [];
        }
        bars = yearBars.length >= MIN_BARS ? yearBars.slice(-BAR_COUNT) : bars.slice(-BAR_COUNT);
      }
    } else {
      bars = bars.slice(-BAR_COUNT);
    }
    st.bars = bars;
    el.period.textContent = periodText();
  }

  async function runAnalysisInner(fundamentals) {
    const analysis = await postAnalysis(fundamentals);
    /* /api/analysis trả `bars`: nến thật tính tới thời điểm phân tích (khi chọn
       thời điểm quá khứ thì đây là đúng khung dữ liệu tại đó). Vẽ biểu đồ từ đây. */
    if (Array.isArray(analysis.bars) && analysis.bars.length) {
      st.bars = analysis.bars;
      if (!chart) chart = new CandleChart(el.canvas);
      chart.setBars(st.bars);
      el.period.textContent = periodText();
    }
    st.analysis = analysis;
    renderReport(analysis);
    return analysis;
  }

  async function runAll() {
    if (st.busy) return;
    st.busy = true;
    el.run.disabled = true;
    el.apply.disabled = true;
    try {
      const rawAt = localInputToEpoch(el.at.value);
      if (el.at.value && rawAt === null) {
        renderError('Giá trị thời điểm không đọc được. Hãy chọn lại theo định dạng ngày giờ.');
        return;
      }
      st.at = rawAt;
      if (st.at !== null && st.range && st.range.from && st.range.to) {
        const from = toEpoch(st.range.from);
        const to = toEpoch(st.range.to);
        if ((from !== null && st.at < from) || (to !== null && st.at > to)) {
          renderError(
            `Thời điểm phải nằm trong khoảng dữ liệu ${vnDateTime(from)} → ${vnDateTime(to)} (giờ Việt Nam).`
          );
          return;
        }
      }
      setStatus('Đang tải dữ liệu giá thật…');
      el.report.innerHTML = '<section class="panel"><p class="an-status">Đang tải dữ liệu giá thật…</p></section>';
      await loadBars();
      if (!st.bars.length) {
        setStatus('');
        renderEmpty('Máy chủ chưa có nến thật cho khung này.');
        return;
      }
      if (!chart) chart = new CandleChart(el.canvas);
      chart.setBars(st.bars);
      refreshChart();
      setStatus('Đã tải dữ liệu. Đang tạo báo cáo phân tích…');
      let fundamentals = readFundamentals();
      const analysis = await runAnalysisInner(fundamentals);
      /* Tự điền checklist từ macro_auto (ưu tiên change_points nếu máy chủ trả);
         nếu khác với số đã gửi thì chạy lại một lần. */
      if (analysis && analysis.macro_auto) {
        const before = JSON.stringify(fundamentals);
        const macroAuto = mergeChangePoints(analysis.macro_auto, analysis.change_points);
        const applied = applyMacroAuto(st.fundamentals, macroAuto, st.userSet);
        st.fundamentals = applied.values;
        st.autoNotes = applied.notes;
        renderFundForm();
        const after = JSON.stringify(st.fundamentals);
        if (after !== before) {
          setStatus('Đã tự điền checklist từ số liệu vĩ mô — chạy lại kết luận…');
          await runAnalysisInner(st.fundamentals);
        }
      }
      setStatus('');
    } catch (err) {
      console.error(err);
      setStatus('');
      renderError(errorMessage(err));
    } finally {
      st.busy = false;
      el.run.disabled = false;
      el.apply.disabled = false;
    }
  }

  el.tf.addEventListener('change', () => {
    st.timeframe = el.tf.value;
    saveSettings();
    st.range = null;
    loadStatus();
    runAll();
  });
  el.run.addEventListener('click', runAll);
  el.latest.addEventListener('click', () => {
    el.at.value = '';
    runAll();
  });
  window.addEventListener('resize', applyChartHeight);

  el.toggles.addEventListener('change', (e) => {
    const input = e.target.closest('input[data-toggle]');
    if (!input) return;
    st.toggles[input.dataset.toggle] = input.checked;
    save('analysis-toggles', st.toggles);
    refreshChart();
  });
  el.fundForm.addEventListener('change', (e) => {
    const select = e.target.closest('select[data-fund]');
    if (!select) return;
    st.fundamentals[select.dataset.fund] = select.value;
    st.userSet[select.dataset.fund] = true;
    save('analysis-fundamentals', st.fundamentals);
  });
  el.apply.addEventListener('click', async () => {
    if (st.busy) return;
    st.busy = true;
    el.apply.disabled = true;
    el.run.disabled = true;
    try {
      setStatus('Đang áp dụng checklist vào kết luận…');
      await runAnalysisInner(readFundamentals());
      setStatus('');
    } catch (err) {
      console.error(err);
      setStatus('');
      renderError(errorMessage(err));
    } finally {
      st.busy = false;
      el.run.disabled = false;
      el.apply.disabled = false;
    }
  });
  el.resetFund.addEventListener('click', async () => {
    if (st.busy) return;
    st.userSet = {};
    if (st.analysis && st.analysis.macro_auto) {
      const macroAuto = mergeChangePoints(st.analysis.macro_auto, st.analysis.change_points);
      const applied = applyMacroAuto(neutralFund(), macroAuto, {});
      st.fundamentals = applied.values;
      st.autoNotes = applied.notes;
    } else {
      st.fundamentals = neutralFund();
      st.autoNotes = [];
    }
    renderFundForm();
    save('analysis-fundamentals', st.fundamentals);
    if (st.bars.length >= MIN_BARS) {
      st.busy = true;
      el.apply.disabled = true;
      el.run.disabled = true;
      try {
        setStatus('Đang áp dụng lại checklist…');
        await runAnalysisInner(st.fundamentals);
        setStatus('');
      } catch (err) {
        console.error(err);
        renderError(errorMessage(err));
      } finally {
        st.busy = false;
        el.run.disabled = false;
        el.apply.disabled = false;
      }
    }
  });

  function chartPaneCount() {
    return (st.toggles.rsi ? 1 : 0) + (st.toggles.macd ? 1 : 0) + (st.toggles.atr ? 1 : 0);
  }

  function applyChartHeight() {
    const wrap = root.querySelector('.an-chart-wrap');
    if (!wrap) return;
    const width = window.innerWidth;
    const base = width <= 480 ? 360 : width <= 860 ? 430 : 520;
    const needed = CHART_MAIN_MIN_PX + CHART_CHROME_PX + chartPaneCount() * CHART_PANE_PX;
    wrap.style.height = `${Math.max(base, needed)}px`;
  }

  function refreshChart() {
    if (!chart || !st.bars.length) return;
    applyChartHeight();
    const cls = closes(st.bars);
    const overlays = [];
    if (st.toggles.ma) {
      overlays.push({ values: sma(cls, 20), color: '#346538', name: 'MA20' });
      overlays.push({ values: sma(cls, 50), color: '#7fa383', name: 'MA50' });
    }
    if (st.toggles.ema) {
      overlays.push({ values: ema(cls, 20), color: '#b8860b', name: 'EMA20' });
      overlays.push({ values: ema(cls, 50), color: '#d4a017', name: 'EMA50' });
      overlays.push({ values: ema(cls, 200), color: '#8a6508', name: 'EMA200' });
    }
    if (st.toggles.bb) {
      const bands = bollinger(cls, 20, 2);
      overlays.push({ values: bands.upper, color: 'rgba(52, 101, 56, 0.5)', name: 'BB trên' });
      overlays.push({ values: bands.middle, color: 'rgba(36, 38, 36, 0.35)', name: 'BB giữa' });
      overlays.push({ values: bands.lower, color: 'rgba(52, 101, 56, 0.5)', name: 'BB dưới' });
    }
    chart.setOverlays(overlays);

    const lines = [];
    const a = st.analysis;
    if (st.toggles.fib && a && a.fibonacci && a.fibonacci.levels) {
      for (const key of FIB_KEYS) {
        const price = Number(a.fibonacci.levels[key]);
        if (isFinite(price)) lines.push({ price, label: `Fib ${key}%`, color: '#b8860b' });
      }
    }
    if (st.toggles.pivot && a && a.pivots) {
      const styles = {
        p: { label: 'P', color: '#242624' },
        r1: { label: 'R1', color: '#a8402f' },
        r2: { label: 'R2', color: '#c0654f' },
        s1: { label: 'S1', color: '#346538' },
        s2: { label: 'S2', color: '#6f9673' },
      };
      for (const [key, style] of Object.entries(styles)) {
        const price = Number(a.pivots[key]);
        if (isFinite(price)) lines.push({ price, label: style.label, color: style.color });
      }
    }
    chart.setLines(lines);

    const panes = [];
    if (st.toggles.rsi) {
      panes.push({
        name: 'RSI (14)',
        range: [0, 100],
        series: [{ values: rsi(cls, 14), color: '#346538' }],
      });
    }
    if (st.toggles.macd) {
      const m = macd(cls);
      panes.push({
        name: 'MACD (12, 26, 9)',
        series: [
          { type: 'hist', values: m.hist, color: '#d8c48d' },
          { values: m.macd, color: '#346538' },
          { values: m.signal, color: '#a8402f' },
        ],
      });
    }
    if (st.toggles.atr) {
      panes.push({ name: 'ATR (14)', series: [{ values: atr(st.bars, 14), color: '#b8860b' }] });
    }
    chart.setPanes(panes);
  }

  /* ---- Các khối tin trong báo cáo ---- */

  function calendarItemHtml(item) {
    const t = toEpoch(item.t);
    const bits = [];
    if (item.actual !== null && item.actual !== undefined) bits.push(`Thực tế ${escapeHtml(String(item.actual))}`);
    if (item.previous !== null && item.previous !== undefined) bits.push(`Kỳ trước ${escapeHtml(String(item.previous))}`);
    return `
      <li class="an-news-item">
        <div class="an-news-head">
          ${t !== null ? `<span class="an-news-time">${escapeHtml(vnDateTime(t))}</span>` : ''}
          ${impactBadge(item.impact)}
          ${countryLabel(item) ? `<span class="badge">${escapeHtml(countryLabel(item))}</span>` : ''}
        </div>
        <div class="an-news-title">${escapeHtml(String(item.title || ''))}</div>
        ${bits.length ? `<div class="an-news-nums">${bits.join(' · ')}</div>` : ''}
        ${goldMoveText(item.gold_move)}
      </li>`;
  }

  function newsItemHtml(item) {
    /* Tin đã kiểm nguồn từ build_recent: {kind:'news', t, title, url}.
       Vẫn nhận dạng mở rộng {from, to, sources} nếu backend trả đủ mục gốc. */
    const from = toEpoch(item.t ?? item.from);
    const to = toEpoch(item.to);
    const when =
      from !== null
        ? to !== null && to !== from
          ? `${vnDateTime(from)} → ${vnDateTime(to)}`
          : vnDateTime(from)
        : '';
    const urls = Array.isArray(item.sources) && item.sources.length ? item.sources : [item.url].filter(Boolean);
    const link = typeof urls[0] === 'string' && urls[0] ? urls[0] : null;
    const titleHtml = link
      ? `<a href="${escapeHtml(String(link))}" target="_blank" rel="noopener noreferrer">${escapeHtml(String(item.title || ''))}</a>`
      : escapeHtml(String(item.title || ''));
    return `
      <li class="an-news-item">
        <div class="an-news-head">
          ${when ? `<span class="an-news-time">${escapeHtml(when)}</span>` : ''}
          <span class="badge gold">Tin lớn</span>
        </div>
        <div class="an-news-title">${titleHtml}</div>
        ${item.body ? `<div class="an-news-body">${escapeHtml(String(item.body))}</div>` : ''}
      </li>`;
  }

  function recentHtml(d) {
    const cal = (Array.isArray(d.recent) ? d.recent : []).filter((x) => x && typeof x === 'object');
    if (!cal.length) {
      return '<p class="an-text">Kho tin không có mục nào trong 7 ngày trước thời điểm phân tích.</p>';
    }
    const items = cal
      .map((item) => {
        /* Mục lịch có t + impact; mục tin lớn (events.json) giữ trường gốc from/to. */
        const isNews = (!item.impact && item.from) || item.kind === 'news';
        const t = isNews ? toEpoch(item.from) : toEpoch(item.t);
        return { t: t === null ? 0 : t, html: isNews ? newsItemHtml(item) : calendarItemHtml(item) };
      })
      .sort((a, b) => b.t - a.t);
    return `<ul class="an-news-list">${items.map((x) => x.html).join('')}</ul>`;
  }

  function upcomingHtml(d) {
    const list = Array.isArray(d.upcoming) ? d.upcoming : [];
    if (!list.length) {
      return '<p class="an-text">Không có sự kiện quan trọng nào sắp tới trong 7 ngày (theo kho lịch hiện có).</p>';
    }
    const items = list
      .map((item) => {
        const t = toEpoch(item.t);
        const bits = [];
        if (item.previous !== null && item.previous !== undefined) bits.push(`Kỳ trước ${escapeHtml(String(item.previous))}`);
        return `
          <li class="an-news-item">
            <div class="an-news-head">
              ${t !== null ? `<span class="an-news-time">${escapeHtml(vnDateTime(t))}</span>` : ''}
              ${impactBadge(item.impact ?? 3)}
              ${countryLabel(item) ? `<span class="badge">${escapeHtml(countryLabel(item))}</span>` : ''}
            </div>
            <div class="an-news-title">${escapeHtml(String(item.title || ''))}</div>
            ${bits.length ? `<div class="an-news-nums">${bits.join(' · ')}</div>` : ''}
          </li>`;
      })
      .join('');
    return `<ul class="an-news-list">${items}</ul>`;
  }

  function lookbackHtml(d) {
    const lb = d.lookback;
    let inner = '';
    if (!lb || typeof lb !== 'object') {
      inner =
        '<p class="an-text">Chỉ có khi thời điểm phân tích cách dữ liệu mới nhất ít nhất 24 nến — lúc đó hệ thống đối chiếu xem kịch bản nào kích hoạt trước sau thời điểm đó.</p>';
    } else if (typeof lb.text === 'string' && lb.text.trim()) {
      const side = lb.scenario || lb.side;
      const scenario = side && SCENARIO_LABEL[side] ? `<p class="an-text"><b>${SCENARIO_LABEL[side]}</b></p>` : '';
      inner = `${scenario}<p class="an-text">${escapeHtml(lb.text)}</p>`;
    } else {
      const rows = [];
      for (const [key, value] of Object.entries(lb)) {
        if (value === null || value === undefined || typeof value === 'object') continue;
        const label =
          key === 'scenario' || key === 'side'
            ? SCENARIO_LABEL[value] || value
            : key === 'move' || key === 'price_move'
              ? `${fmtSigned(value)} USD`
              : String(value);
        rows.push(`<li><span>${escapeHtml(key)}</span><b>${escapeHtml(label)}</b></li>`);
      }
      inner = rows.length
        ? `<ul class="an-fib-list">${rows.join('')}</ul><p class="an-text">Đối chiếu trên nến thật trong 24 nến sau thời điểm đã chọn.</p>`
        : '<p class="an-text">Máy chủ chưa trả nội dung nhìn lại cho thời điểm này.</p>';
    }
    return `
      <details class="an-lookback">
        <summary>Nhìn lại: điều gì đã xảy ra sau đó</summary>
        <div class="an-lookback-body">${inner}</div>
      </details>`;
  }

  function fundRecapHtml() {
    return `
      <ul class="an-fund-list">
        ${FUND_FIELDS.map((f) => {
          const selected = f.options.find((o) => o[0] === st.fundamentals[f.key]);
          return `<li><span>${f.label}</span><b>${selected ? selected[1] : '—'}</b></li>`;
        }).join('')}
      </ul>`;
  }

  function renderReport(d) {
    const m = d.momentum || {};
    const v = d.volatility || {};
    const lv = d.levels || {};
    const fib = d.fibonacci || { levels: {} };
    const piv = d.pivots || {};
    const sc = d.scenarios || {};
    const bull = sc.bull || {};
    const bear = sc.bear || {};
    const trend = d.trend || {};
    const trendItems = ['H4', 'H1', 'M15']
      .map((tf) => {
        const value = trend[tf] || 'di_ngang';
        return `
          <div class="an-trend-item">
            <span class="an-tf">${tf}</span>
            <span class="an-dot ${value}">${TREND_LABEL[value] || value}</span>
          </div>`;
      })
      .join('');
    const missingTf = ['H4', 'H1', 'M15'].filter((tf) => trend[tf] === 'khong_co');
    const trendNote = missingTf.length
      ? `<p class="an-text">Khung ${missingTf.join(', ')} nhỏ hơn khung đang phân tích nên không có dữ liệu riêng; được bỏ qua khi kết luận.</p>`
      : '';
    const score = Number(d.fundamental_score);
    const scoreClass = score > 0 ? 'pos' : score < 0 ? 'neg' : '';
    const asOf = toEpoch(d.as_of);
    const asOfTxt =
      asOf !== null
        ? `Tính tại: ${escapeHtml(vnDateTime(asOf))} (giờ Việt Nam)`
        : st.at !== null
          ? 'Tính tại thời điểm bạn chọn'
          : 'Tính tại dữ liệu mới nhất';
    el.report.innerHTML = `
      <div class="stack">
        <div class="section-head">
          <h2>Báo cáo phân tích</h2>
          <span class="${BIAS_CLASS[d.bias] || 'badge'}">${BIAS_LABEL[d.bias] || d.bias}</span>
          <span class="badge green">Giá thật XAU/USD</span>
          <span class="muted small">${asOfTxt}</span>
        </div>
        <div class="an-grid">
          <article class="an-card an-full">
            <h3>Tóm tắt của máy</h3>
            <p class="muted small an-machine-note">Máy tổng hợp theo quy tắc cố định, không phải nhận định của chuyên gia.</p>
            <p class="an-summary">${escapeHtml(d.summary_vi)}</p>
          </article>
          <article class="an-card">
            <h3>Xu hướng đa khung</h3>
            <div class="an-trend-row">${trendItems}</div>
            ${trendNote}
            <p class="an-text">Kết luận tổng hợp kỹ thuật và cơ bản: ${BIAS_LABEL[d.bias] || d.bias}.</p>
          </article>
          <article class="an-card">
            <h3>Động lượng</h3>
            <div class="an-metrics">
              <div><span class="an-kicker">RSI (14)</span><span class="an-value">${fmtNum(m.rsi)}</span></div>
              <div><span class="an-kicker">MACD hist</span><span class="an-value">${fmtSigned(m.macd_hist)}</span></div>
            </div>
            <p class="an-text">${escapeHtml(m.text)}</p>
          </article>
          <article class="an-card">
            <h3>Biến động</h3>
            <div class="an-metrics">
              <div><span class="an-kicker">ATR (14)</span><span class="an-value">${formatPrice(v.atr)}</span></div>
              <div><span class="an-kicker">% mỗi nến</span><span class="an-value">${fmtNum(v.atr_pct)}%</span></div>
            </div>
            <p class="an-text">${escapeHtml(v.text)}</p>
          </article>
          <article class="an-card">
            <h3>Hỗ trợ &amp; kháng cự</h3>
            <span class="an-kicker">Kháng cự (gần nhất trước)</span>
            <div class="an-levels">
              ${(lv.resistance || []).map((p) => `<span class="an-level res">${formatPrice(p)}</span>`).join('')}
            </div>
            <span class="an-kicker">Hỗ trợ (gần nhất trước)</span>
            <div class="an-levels">
              ${(lv.support || []).map((p) => `<span class="an-level sup">${formatPrice(p)}</span>`).join('')}
            </div>
          </article>
          <article class="an-card">
            <h3>Fibonacci</h3>
            <p class="an-text">Sóng ${fib.direction === 'up' ? 'tăng' : 'giảm'}: đỉnh ${formatPrice(fib.high)}, đáy ${formatPrice(fib.low)}.</p>
            <ul class="an-fib-list">
              ${FIB_KEYS.map((k) => `<li><span>${k}%</span><b>${formatPrice(fib.levels[k])}</b></li>`).join('')}
            </ul>
          </article>
          <article class="an-card">
            <h3>Pivot</h3>
            <ul class="an-fib-list">
              ${PIVOT_KEYS.map((k) => `<li><span>${k.toUpperCase()}</span><b>${formatPrice(piv[k])}</b></li>`).join('')}
            </ul>
          </article>
          <article class="an-card">
            <h3>Điểm cơ bản</h3>
            <div class="an-score ${scoreClass}">${score}/10</div>
            <p class="an-scale">Thang điểm từ −10 (rất bất lợi) đến +10 (rất hỗ trợ giá vàng).</p>
            ${fundRecapHtml()}
          </article>
          <article class="an-card an-scenario bull">
            <h3>Kịch bản tăng</h3>
            <dl class="an-scen-rows">
              <div><dt>Kích hoạt</dt><dd>đóng nến trên ${formatPrice(bull.trigger)}</dd></div>
              <div><dt>Mục tiêu</dt><dd>${formatPrice(bull.target)}</dd></div>
              <div><dt>Vô hiệu hóa</dt><dd>đóng nến dưới ${formatPrice(bull.invalidation)}</dd></div>
            </dl>
            <p class="an-text">${escapeHtml(bull.text)}</p>
          </article>
          <article class="an-card an-scenario bear">
            <h3>Kịch bản giảm</h3>
            <dl class="an-scen-rows">
              <div><dt>Kích hoạt</dt><dd>đóng nến dưới ${formatPrice(bear.trigger)}</dd></div>
              <div><dt>Mục tiêu</dt><dd>${formatPrice(bear.target)}</dd></div>
              <div><dt>Vô hiệu hóa</dt><dd>đóng nến trên ${formatPrice(bear.invalidation)}</dd></div>
            </dl>
            <p class="an-text">${escapeHtml(bear.text)}</p>
          </article>
          <article class="an-card an-full">
            <h3>Tin vừa qua (7 ngày trước thời điểm phân tích)</h3>
            ${recentHtml(d)}
          </article>
          <article class="an-card an-full">
            <h3>Sắp tới trong 7 ngày</h3>
            ${upcomingHtml(d)}
          </article>
          <div class="an-full">
            ${lookbackHtml(d)}
          </div>
        </div>
        <p class="an-note">${escapeHtml(d.disclaimer || 'Báo cáo chỉ mang tính giáo dục, không phải khuyến nghị đầu tư.')}</p>
      </div>`;
    refreshChart();
  }

  renderFundForm();
  await loadStatus();
  if (st.at !== null) {
    /* Đến từ trang Sự kiện: nạp ngay tại thời điểm được yêu cầu. */
    await runAll();
  } else {
    await runAll();
  }
  return () => {
    window.removeEventListener('resize', applyChartHeight);
    if (chart) {
      chart.destroy();
      chart = null;
    }
  };
}
