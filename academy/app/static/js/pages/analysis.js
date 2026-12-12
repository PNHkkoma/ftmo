import { api, errorMessage, formatDateTime, formatPrice } from '../api.js';
import { load, save } from '../storage.js';
import { CandleChart } from '../chart.js';
import { atr, bollinger, closes, ema, macd, rsi, sma } from '../indicators.js';

const BAR_COUNT = 400;
const MIN_BARS = 40;
const MAX_SEED = 2147483647;
const CHART_MAIN_MIN_PX = 220;
const CHART_CHROME_PX = 32;
const CHART_PANE_PX = 82;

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

const SOURCE_OPTIONS = [
  { value: 'sim', label: 'Mô phỏng' },
  { value: 'real', label: 'Giá thật XAU/USD (MT5)' },
];

async function fetchMarketSources() {
  try {
    const res = await fetch('/api/market/sources');
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    return null;
  }
}

function periodLabel(period) {
  if (!period || !period.from || !period.to) return '';
  return `Khoảng dữ liệu: ${formatDateTime(period.from)} → ${formatDateTime(period.to)}`;
}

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
  if (n < 0) return `-${abs}`;
  return abs;
}

function normalizeToggles(raw) {
  const base = { ma: true, ema: true, bb: false, fib: false, pivot: false, rsi: true, macd: false, atr: false };
  if (!raw || typeof raw !== 'object') return base;
  for (const t of TOGGLES) {
    if (typeof raw[t.key] === 'boolean') base[t.key] = raw[t.key];
  }
  return base;
}

function normalizeFund(raw) {
  const base = { real_yield: 'flat', dxy: 'flat', fed: 'neutral', geopolitics: 'normal', cb_buying: 'normal' };
  if (!raw || typeof raw !== 'object') return base;
  for (const field of FUND_FIELDS) {
    const allowed = field.options.map((o) => o[0]);
    if (allowed.includes(raw[field.key])) base[field.key] = raw[field.key];
  }
  return base;
}

export function buildAnalysisPayload({
  timeframe,
  seed,
  source,
  fundamentals,
  bars = null,
  fromServer = false,
}) {
  const payload = { timeframe, seed, source, fundamentals };
  if (!fromServer && Array.isArray(bars) && bars.length > 0) {
    payload.bars = bars;
  }
  return payload;
}

export async function render(root) {
  const settings = load('analysis-settings', {}) || {};
  const st = {
    timeframe: TIMEFRAMES.some((t) => t.value === settings.timeframe) ? settings.timeframe : 'H1',
    seed:
      Number.isInteger(settings.seed) && settings.seed >= 0 && settings.seed <= MAX_SEED
        ? settings.seed
        : 7,
    source: SOURCE_OPTIONS.some((o) => o.value === settings.source) ? settings.source : 'sim',
    bars: [],
    simulated: true,
    sourceLabel: '',
    notice: '',
    period: null,
    analysis: null,
    busy: false,
    toggles: normalizeToggles(load('analysis-toggles', null)),
    fundamentals: normalizeFund(load('analysis-fundamentals', null)),
  };
  let chart = null;

  root.innerHTML = `
    <div class="stack">
      <section class="panel an-guide">
        <h2>Bắt đầu thế nào?</h2>
        <ul>
          <li><strong>Khung thời gian</strong> — khung bạn chọn là trọng tâm; hệ thống tổng hợp thêm H4, H1, M15 để nhìn đa khung.</li>
          <li><strong>Seed dữ liệu mô phỏng</strong> — số khởi tạo của dữ liệu giả lập: cùng seed cho cùng biểu đồ, đổi seed để tập tình huống mới.</li>
          <li><strong>Diều hâu / Bồ câu</strong> — Fed “diều hâu” thắt chặt tiền tệ (thường gây áp lực giảm giá vàng), “bồ câu” nới lỏng (thường hỗ trợ giá vàng).</li>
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
        <div class="an-control">
          <label for="an-source-select">Dữ liệu</label>
          <select id="an-source-select">
            ${SOURCE_OPTIONS.map(
              (o) => `<option value="${o.value}"${o.value === st.source ? ' selected' : ''}>${o.label}</option>`
            ).join('')}
          </select>
        </div>
        <div class="an-control">
          <label for="an-seed">Seed dữ liệu mô phỏng</label>
          <div class="an-seed-row">
            <input id="an-seed" type="number" min="0" max="2147483647" step="1" inputmode="numeric">
            <button id="an-random" class="btn small" type="button">Ngẫu nhiên</button>
          </div>
        </div>
        <div class="an-control an-control-btn">
          <button id="an-run" class="btn gold" type="button">Chạy phân tích</button>
        </div>
        <p class="an-status muted small" id="an-status" role="status" aria-live="polite"></p>
      </section>

      <section class="panel an-chart-card">
        <div class="an-chart-head">
          <h2>Biểu đồ nến</h2>
          <span class="badge gold" id="an-sim-badge">Dữ liệu mô phỏng</span>
          <span class="muted small" id="an-source"></span>
          <span class="muted small" id="an-period"></span>
          <span class="muted small" id="an-notice" hidden></span>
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
          <span class="muted">Bạn chọn bối cảnh vĩ mô, hệ thống tính vào kết luận</span>
        </div>
        <div class="an-form-grid" id="an-fund-form"></div>
        <div class="an-form-actions">
          <button id="an-apply" class="btn primary" type="button">Áp dụng vào kết luận</button>
          <button id="an-reset-fund" class="btn" type="button">Đặt lại trung lập</button>
        </div>
        <p class="an-note">Gợi ý: lãi suất thực giảm, DXY giảm, Fed bồ câu, rủi ro địa chính trị cao và NHTW mua mạnh thường hỗ trợ giá vàng.</p>
      </section>

      <div id="an-report">
        <section class="panel an-empty">
          <h2>Chưa có báo cáo</h2>
          <p class="muted">Bấm “Chạy phân tích” để tải dữ liệu và tạo báo cáo phân tích.</p>
        </section>
      </div>
    </div>`;

  const el = {
    tf: root.querySelector('#an-tf'),
    source: root.querySelector('#an-source-select'),
    seed: root.querySelector('#an-seed'),
    random: root.querySelector('#an-random'),
    run: root.querySelector('#an-run'),
    status: root.querySelector('#an-status'),
    simBadge: root.querySelector('#an-sim-badge'),
    sourceText: root.querySelector('#an-source'),
    period: root.querySelector('#an-period'),
    notice: root.querySelector('#an-notice'),
    toggles: root.querySelector('#an-toggles'),
    canvas: root.querySelector('#an-chart'),
    fundForm: root.querySelector('#an-fund-form'),
    apply: root.querySelector('#an-apply'),
    resetFund: root.querySelector('#an-reset-fund'),
    report: root.querySelector('#an-report'),
  };

  el.tf.value = st.timeframe;
  el.source.value = st.source;
  el.seed.value = String(st.seed);
  el.toggles.innerHTML = TOGGLES.map(
    (t) => `
      <label class="an-toggle">
        <input type="checkbox" data-toggle="${t.key}" ${st.toggles[t.key] ? 'checked' : ''}>
        <span class="chip">${t.label}</span>
      </label>`
  ).join('');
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

  function saveSettings() {
    save('analysis-settings', { timeframe: st.timeframe, seed: st.seed, source: st.source });
  }

  function setStatus(msg) {
    el.status.textContent = msg || '';
  }

  function updateDataBadge() {
    if (st.simulated) {
      el.simBadge.className = 'badge gold';
      el.simBadge.textContent = 'Dữ liệu mô phỏng';
    } else {
      el.simBadge.className = 'badge green';
      el.simBadge.textContent = 'Giá thật XAU/USD (MT5)';
    }
    el.sourceText.textContent = st.sourceLabel ? `Nguồn: ${st.sourceLabel}` : '';
    if (st.notice) {
      el.notice.hidden = false;
      el.notice.textContent = st.notice;
    } else {
      el.notice.hidden = true;
      el.notice.textContent = '';
    }
    el.period.textContent = st.simulated ? '' : periodLabel(st.period);
  }

  function renderEmpty() {
    el.report.innerHTML = `
      <section class="panel an-empty">
        <h2>Chưa có dữ liệu để phân tích</h2>
        <p class="muted">Chọn khung thời gian và seed rồi bấm “Chạy phân tích”.</p>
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

  async function runAnalysis() {
    if (st.busy || !st.bars.length) {
      if (!st.bars.length) renderEmpty();
      return;
    }
    if (st.bars.length < MIN_BARS) {
      renderError(
        `Dữ liệu hiện có ${st.bars.length} nến, cần ít nhất ${MIN_BARS} nến. Hãy thử seed hoặc khung thời gian khác.`
      );
      return;
    }
    st.busy = true;
    el.apply.disabled = true;
    el.run.disabled = true;
    setStatus('Đang tính toán báo cáo phân tích…');
    el.report.innerHTML = `
      <section class="panel">
        <p class="an-status">Đang tính toán báo cáo phân tích…</p>
      </section>`;
    try {
      st.analysis = await api.postAnalysis(
        buildAnalysisPayload({
          timeframe: st.timeframe,
          seed: st.seed,
          source: st.source,
          fundamentals: st.fundamentals,
          bars: st.bars,
          fromServer: true,
        })
      );
      setStatus('');
      renderReport(st.analysis);
    } catch (err) {
      console.error(err);
      renderError(errorMessage(err));
    } finally {
      st.busy = false;
      el.apply.disabled = false;
      el.run.disabled = false;
    }
  }

  async function runAll() {
    if (st.busy) return;
    st.busy = true;
    el.run.disabled = true;
    el.apply.disabled = true;
    try {
      setStatus('Đang tải dữ liệu biểu đồ…');
      const history = await api.getHistory({
        timeframe: st.timeframe,
        bars: BAR_COUNT,
        seed: st.seed,
        source: st.source,
        window: st.source === 'real' ? 'latest' : undefined,
      });
      st.bars = Array.isArray(history.bars) ? history.bars : [];
      st.simulated = Boolean(history.simulated);
      st.sourceLabel = history.source || '';
      st.notice = history.notice || '';
      st.period = history.period || null;
      st.analysis = null;
      updateDataBadge();
      if (!st.bars.length) {
        setStatus('');
        renderEmpty();
        return;
      }
      if (!chart) chart = new CandleChart(el.canvas);
      chart.setBars(st.bars);
      refreshChart();
      setStatus('Đã tải dữ liệu. Đang tạo báo cáo phân tích…');
      await runAnalysisInner();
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

  async function runAnalysisInner() {
    if (st.bars.length < MIN_BARS) {
      renderError(
        `Dữ liệu hiện có ${st.bars.length} nến, cần ít nhất ${MIN_BARS} nến. Hãy thử seed hoặc khung thời gian khác.`
      );
      return;
    }
    st.analysis = await api.postAnalysis(
      buildAnalysisPayload({
        timeframe: st.timeframe,
        seed: st.seed,
        source: st.source,
        fundamentals: st.fundamentals,
        bars: st.bars,
        fromServer: true,
      })
    );
    renderReport(st.analysis);
  }

  el.tf.addEventListener('change', () => {
    st.timeframe = el.tf.value;
    saveSettings();
    runAll();
  });
  el.source.addEventListener('change', () => {
    st.source = el.source.value;
    saveSettings();
    runAll();
  });
  el.seed.addEventListener('change', () => {
    let value = Math.floor(Number(el.seed.value));
    if (!isFinite(value) || value < 0) value = 0;
    if (value > MAX_SEED) value = MAX_SEED;
    el.seed.value = String(value);
    st.seed = value;
    saveSettings();
  });
  el.random.addEventListener('click', () => {
    st.seed = Math.floor(Math.random() * (MAX_SEED + 1));
    el.seed.value = String(st.seed);
    saveSettings();
    runAll();
  });
  el.run.addEventListener('click', runAll);
  window.addEventListener('resize', applyChartHeight);

  fetchMarketSources().then((sources) => {
    const available = sources && sources.real_available ? sources.real_available : null;
    if (available && Object.values(available).some(Boolean)) return;
    const realOption = el.source.querySelector('option[value="real"]');
    if (realOption) realOption.remove();
    if (el.source.value === 'real') {
      el.source.value = 'sim';
      st.source = 'sim';
      saveSettings();
    }
  });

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
    save('analysis-fundamentals', st.fundamentals);
  });
  el.apply.addEventListener('click', runAnalysis);
  el.resetFund.addEventListener('click', () => {
    st.fundamentals = normalizeFund(null);
    el.fundForm.querySelectorAll('select[data-fund]').forEach((select) => {
      select.value = st.fundamentals[select.dataset.fund];
    });
    save('analysis-fundamentals', st.fundamentals);
    runAnalysis();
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
      ? `<p class="an-text">Khung ${missingTf.join(', ')} nhỏ hơn khung đang phân tích nên chỉ có dữ liệu riêng khi dùng “Giá thật XAU/USD (MT5)”; với dữ liệu mô phỏng hiển thị “Không có dữ liệu” và bị bỏ qua khi kết luận.</p>`
      : '';
    const score = Number(d.fundamental_score);
    const scoreClass = score > 0 ? 'pos' : score < 0 ? 'neg' : '';
    el.report.innerHTML = `
      <div class="stack">
        <div class="section-head">
          <h2>Báo cáo phân tích</h2>
          <span class="${BIAS_CLASS[d.bias] || 'badge'}">${BIAS_LABEL[d.bias] || d.bias}</span>
          <span class="badge ${st.simulated ? 'gold' : 'green'}">${st.simulated ? 'Dữ liệu mô phỏng' : 'Giá thật XAU/USD (MT5)'}</span>
        </div>
        <div class="an-grid">
          <article class="an-card an-full">
            <h3>Tóm tắt chuyên gia</h3>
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
        </div>
        <p class="an-note">${escapeHtml(d.disclaimer)}</p>
      </div>`;
    refreshChart();
  }

  await runAll();
  return () => {
    window.removeEventListener('resize', applyChartHeight);
    if (chart) {
      chart.destroy();
      chart = null;
    }
  };
}
