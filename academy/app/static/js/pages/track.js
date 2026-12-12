import { api, errorMessage, formatPrice, formatInt, formatDateTime } from '../api.js';
import { load, save } from '../storage.js';

export const GRAMS_PER_OZ = 31.1035;
export const GRAMS_PER_LUONG = 37.5;
export const GRAMS_PER_CHI = 3.75;

export const UNITS = {
  oz: { label: 'Ounce (oz)', grams: GRAMS_PER_OZ },
  luong: { label: 'Lượng', grams: GRAMS_PER_LUONG },
  chi: { label: 'Chỉ', grams: GRAMS_PER_CHI },
  gram: { label: 'Gram (g)', grams: 1 },
};

export function toGrams(qty, unit) {
  const u = UNITS[unit];
  if (!u) return NaN;
  const n = Number(qty);
  if (!isFinite(n)) return NaN;
  return n * u.grams;
}

export function toOz(qty, unit) {
  return toGrams(qty, unit) / GRAMS_PER_OZ;
}

export function convertGold(qty, unit) {
  const g = toGrams(qty, unit);
  if (!isFinite(g)) return null;
  return {
    gram: g,
    oz: g / GRAMS_PER_OZ,
    luong: g / GRAMS_PER_LUONG,
    chi: g / GRAMS_PER_CHI,
  };
}

export function usdOzToVndPerLuong(priceUsdOz, fxVndPerUsd) {
  const p = Number(priceUsdOz);
  const fx = Number(fxVndPerUsd);
  if (!isFinite(p) || p <= 0 || !isFinite(fx) || fx <= 0) return NaN;
  return (p / GRAMS_PER_OZ) * GRAMS_PER_LUONG * fx;
}

export function vndPerLuongToUsdOz(priceVndPerLuong, fxVndPerUsd) {
  const p = Number(priceVndPerLuong);
  const fx = Number(fxVndPerUsd);
  if (!isFinite(p) || p <= 0 || !isFinite(fx) || fx <= 0) return NaN;
  return (p / GRAMS_PER_LUONG / fx) * GRAMS_PER_OZ;
}

export function holdingBasisUsdOz(holding) {
  if (!holding) return NaN;
  const price = Number(holding.buyPrice);
  if (holding.buyUnit === 'usd_oz') return price;
  if (holding.buyUnit === 'vnd_luong') return vndPerLuongToUsdOz(price, holding.fx);
  return NaN;
}

export function holdingPnl(holding, priceUsdOz, fxNow) {
  const qtyOz = toOz(holding && holding.qty, holding && holding.unit);
  const basis = holdingBasisUsdOz(holding);
  const price = Number(priceUsdOz);
  if (!isFinite(qtyOz) || !isFinite(basis) || !isFinite(price) || price <= 0) return null;
  const pnlUsd = (price - basis) * qtyOz;
  const fx = Number(fxNow);
  return {
    qtyOz,
    basisUsdOz: basis,
    pnlUsd,
    pnlVnd: isFinite(fx) && fx > 0 ? pnlUsd * fx : null,
  };
}

export function tradeResult(trade) {
  if (!trade) return null;
  const entry = Number(trade.entry);
  const exit = Number(trade.exit);
  const lots = Number(trade.lots);
  if (!isFinite(entry) || !isFinite(exit) || !isFinite(lots) || lots <= 0 || entry <= 0 || exit <= 0) {
    return null;
  }
  const dir = trade.side === 'sell' ? -1 : 1;
  const pnl = (exit - entry) * 100 * lots * dir;
  const slRaw = trade.sl === null || trade.sl === undefined || trade.sl === '' ? null : Number(trade.sl);
  const risk = slRaw !== null && isFinite(slRaw) && slRaw !== entry ? Math.abs(entry - slRaw) * 100 * lots : null;
  const r = risk && risk > 0 ? pnl / risk : null;
  return { pnl, risk, r, win: pnl > 0 };
}

export function journalStats(trades) {
  const list = (Array.isArray(trades) ? trades : [])
    .slice()
    .sort((a, b) => String(a && a.date ? a.date : '').localeCompare(String(b && b.date ? b.date : '')));
  const rows = list.map((t) => ({ trade: t, ...(tradeResult(t) || { pnl: 0, risk: null, r: null, win: false }) }));
  const count = rows.length;
  const wins = rows.filter((r) => r.pnl > 0).length;
  const losses = rows.filter((r) => r.pnl < 0).length;
  const breakeven = count - wins - losses;
  const totalPnl = rows.reduce((s, r) => s + r.pnl, 0);
  const rValues = rows.map((r) => r.r).filter((v) => v !== null && isFinite(v));
  const avgR = rValues.length ? rValues.reduce((s, v) => s + v, 0) / rValues.length : null;
  const equity = [{ i: 0, date: null, equity: 0, pnl: 0 }];
  let acc = 0;
  rows.forEach((r, i) => {
    acc += r.pnl;
    equity.push({
      i: i + 1,
      date: r.trade && r.trade.date ? r.trade.date : null,
      equity: acc,
      pnl: r.pnl,
    });
  });
  let peak = 0;
  let maxDrawdown = 0;
  for (const pt of equity) {
    if (pt.equity > peak) peak = pt.equity;
    const dd = peak - pt.equity;
    if (dd > maxDrawdown) maxDrawdown = dd;
  }
  return {
    count,
    wins,
    losses,
    breakeven,
    winRate: count ? (wins / count) * 100 : 0,
    avgR,
    expectancy: count ? totalPnl / count : 0,
    totalPnl,
    maxDrawdown,
    equity,
  };
}

function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

const fmt1 = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const fmt2Fmt = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function isBlank(v) {
  return v === null || v === undefined || v === '';
}

export function fmt2(v) {
  if (isBlank(v)) return '—';
  const n = Number(v);
  return isFinite(n) ? fmt2Fmt.format(n) : '—';
}

export function fmtPct(v) {
  if (isBlank(v)) return '—';
  const n = Number(v);
  return isFinite(n) ? `${fmt1.format(n)}%` : '—';
}

export function fmtR(v) {
  if (isBlank(v)) return '—';
  const n = Number(v);
  if (!isFinite(n)) return '—';
  return `${n >= 0 ? '+' : ''}${fmt2(n)}`;
}

export function fmtVnd(v) {
  if (isBlank(v)) return '—';
  const n = Number(v);
  return isFinite(n) ? `${formatInt(n)} VND` : '—';
}

export function fmtSignedUsd(v) {
  if (isBlank(v)) return '—';
  const n = Number(v);
  if (!isFinite(n)) return '—';
  return `${n > 0 ? '+' : ''}${formatPrice(n)} USD`;
}

export function holdingsSumText({ totalOz, pnlUsd, pnlVnd }) {
  const oz = Number(totalOz);
  const safeOz = isFinite(oz) ? oz : 0;
  const totalLuong = (safeOz * GRAMS_PER_OZ) / GRAMS_PER_LUONG;
  let txt = `Tổng: ${fmt2(safeOz)} oz ≈ ${fmt2(totalLuong)} lượng`;
  const usd = Number(pnlUsd);
  if (pnlUsd !== null && pnlUsd !== undefined && isFinite(usd)) {
    txt += ` · Lãi/lỗ: ${fmtSignedUsd(usd)}`;
    const vnd = Number(pnlVnd);
    if (pnlVnd !== null && pnlVnd !== undefined && isFinite(vnd)) {
      txt += ` (≈ ${fmtVnd(vnd)})`;
    }
  }
  return txt;
}

function fmtDate(iso) {
  const s = String(iso || '');
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return s || '—';
  return `${m[3]}/${m[2]}/${m[1]}`;
}

function uid() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID();
  return `id-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

function loadList(key) {
  const v = load(key, []);
  return Array.isArray(v) ? v : [];
}

const loadHoldings = () => loadList('holdings');
const loadJournal = () => loadList('journal');
const loadAlerts = () => loadList('alerts');

function currentFx() {
  const v = Number(load('fx', 26000));
  return isFinite(v) && v > 0 ? v : null;
}

let currentPrice = null;
let currentPriceMeta = null;
let disposed = false;
let priceSeq = 0;
let editingHoldingId = null;
let editingJournalId = null;

const CHART_COLORS = {
  grid: '#e5e1d8',
  axis: '#8a8d86',
  green: '#346538',
  greenSoft: 'rgba(52, 101, 56, 0.1)',
  red: '#a8402f',
  ink: '#242624',
};

export async function render(root) {
  disposed = false;
  currentPrice = null;
  currentPriceMeta = null;
  editingHoldingId = null;
  editingJournalId = null;
  const cleanups = [];
  const cleanup = () => {
    disposed = true;
    for (const fn of cleanups) {
      try {
        fn();
      } catch (err) {
        console.error(err);
      }
    }
  };

  root.innerHTML = `
    <div class="stack track-page">
      <div id="alert-zone" class="alert-zone" aria-live="polite"></div>
      <h1 class="page-title">Theo dõi</h1>
      <section class="panel track-guide" aria-labelledby="track-guide-title">
        <h2 id="track-guide-title">Bắt đầu thế nào?</h2>
        <ol>
          <li><strong>Xem giá vàng</strong> — khung "Giá vàng thế giới" lấy giá XAU/USD thật từ máy chủ; nhập tỷ giá VND/USD của bạn để quy đổi ra VND/lượng.</li>
          <li><strong>Ghi danh mục</strong> — thêm vàng bạn đang giữ (lượng, chỉ, oz hay gram) để thấy lãi/lỗ theo giá hiện tại.</li>
          <li><strong>Ghi nhật ký lệnh</strong> — mỗi lệnh sẽ ra thống kê: <strong>R</strong> là lãi/lỗ chia rủi ro lúc vào lệnh (R = 2 nghĩa là lãi gấp đôi số tiền chấp nhận mất); <strong>kỳ vọng</strong> là lãi/lỗ trung bình mỗi lệnh, dương là cách chơi có lãi về lâu dài; <strong>drawdown</strong> là mức giảm sâu nhất từ đỉnh tài khoản, cho biết cú chữa lỗ khó nhất bạn đã gánh.</li>
          <li><strong>Đặt cảnh báo giá</strong> — chọn mức trên/dưới, trang sẽ nhắc ngay khi giá chạm.</li>
        </ol>
      </section>
      <div class="track-grid">
        <section class="panel" aria-labelledby="h-price">
          <div class="section-head">
            <h2 id="h-price">Giá vàng thế giới</h2>
            <span class="badge" id="price-state">Đang tải…</span>
          </div>
          <div id="price-body" class="price-loading">Đang tải giá từ máy chủ…</div>
          <div class="field fx-field">
            <label for="fx-input">Tỷ giá quy đổi của bạn (VND/USD)</label>
            <input id="fx-input" type="number" min="0" step="any" inputmode="decimal">
          </div>
          <p class="small muted">Giá và thời điểm do máy chủ cung cấp; quy đổi VND/lượng dùng tỷ giá bạn nhập ở trên, chỉ để tham khảo học tập.</p>
        </section>
        <section class="panel" aria-labelledby="h-convert">
          <div class="section-head">
            <h2 id="h-convert">Quy đổi nhanh</h2>
            <span class="muted">oz ↔ lượng ↔ chỉ ↔ gram</span>
          </div>
          <div class="form-row">
            <div class="field">
              <label for="cv-value">Số lượng</label>
              <input id="cv-value" type="number" step="any" min="0" value="1" inputmode="decimal">
            </div>
            <div class="field">
              <label for="cv-unit">Đơn vị</label>
              <select id="cv-unit">
                ${Object.entries(UNITS).map(([k, u]) => `<option value="${k}">${u.label}</option>`).join('')}
              </select>
            </div>
          </div>
          <div id="cv-result" class="cv-result" aria-live="polite"></div>
          <p class="small muted">Quy ước: 1 lượng = 10 chỉ = 37,5 g · 1 ounce troy = 31,1035 g.</p>
        </section>
      </div>

      <section class="panel" aria-labelledby="h-holdings">
        <div class="section-head">
          <h2 id="h-holdings">Danh mục vàng nắm giữ</h2>
          <span class="muted" id="holdings-sum"></span>
        </div>
        <p class="small muted" id="holdings-note"></p>
        <div id="holdings-body"></div>
        <h3 class="form-sub" id="holdings-form-title">Thêm vàng vào danh mục</h3>
        <form id="holding-form" novalidate>
          <div class="form-row">
            <div class="field">
              <label for="h-name">Tên (tùy chọn)</label>
              <input id="h-name" type="text" maxlength="60" placeholder="VD: Nhẫn trơn 24K">
            </div>
            <div class="field">
              <label for="h-unit">Đơn vị</label>
              <select id="h-unit">
                ${Object.entries(UNITS).map(([k, u]) => `<option value="${k}">${u.label}</option>`).join('')}
              </select>
            </div>
            <div class="field">
              <label for="h-qty">Số lượng</label>
              <input id="h-qty" type="number" step="any" min="0" inputmode="decimal">
            </div>
          </div>
          <div class="form-row">
            <div class="field">
              <label for="h-buy-unit">Giá mua theo</label>
              <select id="h-buy-unit">
                <option value="vnd_luong">VND/lượng</option>
                <option value="usd_oz">USD/oz</option>
              </select>
            </div>
            <div class="field">
              <label for="h-buy-price">Giá mua</label>
              <input id="h-buy-price" type="number" step="any" min="0" inputmode="decimal">
            </div>
            <div class="field" id="h-fx-field">
              <label for="h-fx">Tỷ giá lúc mua (VND/USD)</label>
              <input id="h-fx" type="number" step="any" min="0" inputmode="decimal">
            </div>
          </div>
          <p class="form-error" id="h-error" hidden></p>
          <div class="form-actions">
            <button type="submit" id="h-submit" class="btn primary">Thêm vào danh mục</button>
            <button type="button" id="h-cancel" class="btn" hidden>Hủy sửa</button>
          </div>
        </form>
      </section>

      <section class="panel" aria-labelledby="h-journal">
        <div class="section-head">
          <h2 id="h-journal">Nhật ký giao dịch</h2>
          <span class="muted">Ghi nhận lệnh để rèn kỷ luật và đọc lại thống kê của chính mình</span>
        </div>
        <div class="stat-grid" id="journal-stats"></div>
        <h3 class="form-sub">Đường equity (lãi/lỗ tích lũy)</h3>
        <div class="eq-chart-wrap">
          <canvas id="eq-chart" role="img" aria-label="Biểu đồ đường equity tích lũy theo từng lệnh trong nhật ký"></canvas>
        </div>
        <div id="journal-body"></div>
        <h3 class="form-sub" id="journal-form-title">Thêm lệnh</h3>
        <form id="journal-form" novalidate>
          <div class="form-row">
            <div class="field">
              <label for="j-date">Ngày</label>
              <input id="j-date" type="date">
            </div>
            <div class="field">
              <label for="j-side">Phía lệnh</label>
              <select id="j-side">
                <option value="buy">Mua (Long)</option>
                <option value="sell">Bán (Short)</option>
              </select>
            </div>
            <div class="field">
              <label for="j-lots">Số lot</label>
              <input id="j-lots" type="number" step="0.01" min="0.01" inputmode="decimal">
            </div>
          </div>
          <div class="form-row">
            <div class="field">
              <label for="j-entry">Giá vào (USD)</label>
              <input id="j-entry" type="number" step="any" min="0" inputmode="decimal">
            </div>
            <div class="field">
              <label for="j-exit">Giá ra (USD)</label>
              <input id="j-exit" type="number" step="any" min="0" inputmode="decimal">
            </div>
            <div class="field">
              <label for="j-sl">Giá cắt lỗ (USD, tùy chọn)</label>
              <input id="j-sl" type="number" step="any" min="0" inputmode="decimal">
            </div>
            <div class="field">
              <label for="j-note">Ghi chú (tùy chọn)</label>
              <input id="j-note" type="text" maxlength="120" placeholder="VD: bớt hàng khi RSI quá mua">
            </div>
          </div>
          <p class="small muted">Quy ước XAU/USD: 1 lot = 100 oz. R = lãi/lỗ ÷ khoảng cách giá vào–cắt lỗ (chỉ tính khi có cắt lỗ).</p>
          <p class="form-error" id="j-error" hidden></p>
          <div class="form-actions">
            <button type="submit" id="j-submit" class="btn primary">Thêm lệnh</button>
            <button type="button" id="j-cancel" class="btn" hidden>Hủy sửa</button>
          </div>
        </form>
      </section>

      <section class="panel" aria-labelledby="h-alerts">
        <div class="section-head">
          <h2 id="h-alerts">Cảnh báo giá</h2>
          <span class="muted">Khi giá chạm mức bạn đặt, thông báo sẽ hiện ngay trong trang này</span>
        </div>
        <div id="alerts-body"></div>
        <form id="alert-form" novalidate>
          <div class="form-row">
            <div class="field">
              <label for="a-direction">Loại cảnh báo</label>
              <select id="a-direction">
                <option value="above">Giá trên mức</option>
                <option value="below">Giá dưới mức</option>
              </select>
            </div>
            <div class="field">
              <label for="a-price">Mức giá (USD/oz)</label>
              <input id="a-price" type="number" step="any" min="0" inputmode="decimal">
            </div>
            <div class="field">
              <label for="a-note">Ghi chú (tùy chọn)</label>
              <input id="a-note" type="text" maxlength="120" placeholder="VD: vùng mua tích lũy">
            </div>
          </div>
          <p class="form-error" id="a-error" hidden></p>
          <div class="form-actions">
            <button type="submit" class="btn primary">Đặt cảnh báo</button>
          </div>
        </form>
      </section>

      <p class="disclaimer">Dữ liệu giá và mọi số liệu trên trang này mang tính giáo dục, không phải khuyến nghị đầu tư.</p>
    </div>`;

  const fxInput = document.getElementById('fx-input');
  fxInput.value = currentFx() ?? '';
  fxInput.addEventListener('input', () => {
    const raw = fxInput.value.trim();
    const v = Number(raw);
    if (raw === '' || !isFinite(v) || v <= 0) {
      // Ô bị xóa trắng hoặc tỷ giá không hợp lệ: bỏ giá trị đã lưu thay vì ngầm dùng số cũ.
      save('fx', null);
    } else {
      save('fx', v);
    }
    updateFxDependent();
  });

  initConverter();
  initHoldingsForm();
  initJournalForm();
  initAlertForm();

  const timer = setInterval(refreshPrice, 60000);
  cleanups.push(() => clearInterval(timer));
  const onResize = () => drawEquityFromState();
  window.addEventListener('resize', onResize);
  cleanups.push(() => window.removeEventListener('resize', onResize));

  renderHoldings();
  renderJournal();
  renderAlerts();
  updateFxDependent();
  await refreshPrice();

  return cleanup;
}

async function refreshPrice() {
  const seq = ++priceSeq;
  setPriceState('Đang tải…');
  const body = document.getElementById('price-body');
  if (body) body.innerHTML = '<div class="price-loading">Đang tải giá từ máy chủ…</div>';
  try {
    const data = await api.getPrice();
    if (disposed || seq !== priceSeq) return;
    applyPrice(data);
  } catch (err) {
    console.error(err);
    if (disposed || seq !== priceSeq) return;
    applyPriceError(errorMessage(err));
  }
}

function setPriceState(text, cls) {
  const el = document.getElementById('price-state');
  if (!el) return;
  el.textContent = text;
  el.className = `badge${cls ? ` ${cls}` : ''}`;
}

function applyPrice(data) {
  const price = data && Number(data.price);
  if (!data || !isFinite(price) || price === null || price <= 0) {
    applyPriceError((data && data.error) || 'Chưa có dữ liệu giá vàng từ nguồn.');
    return;
  }
  currentPrice = price;
  currentPriceMeta = data;
  setPriceState('Đang cập nhật', 'green');
  const body = document.getElementById('price-body');
  if (body) {
    const meta = data.source ? `<strong>${escapeHtml(String(data.source))}</strong>` : 'không rõ nguồn';
    const asOf = data.as_of ? ` · Thời điểm: ${escapeHtml(formatDateTime(data.as_of))}` : '';
    body.innerHTML = `
      <div class="price-current">
        <span class="price-big">${escapeHtml(formatPrice(price))}</span>
        <span class="price-unit">USD/oz</span>
      </div>
      <p class="price-meta small muted">Nguồn: ${meta}${asOf}</p>
      <p class="small" id="price-vnd"></p>`;
  }
  updatePriceVndLine();
  checkAlerts(price);
  renderHoldings();
}

function applyPriceError(message) {
  currentPrice = null;
  currentPriceMeta = null;
  setPriceState('Lỗi nguồn', 'red');
  const body = document.getElementById('price-body');
  if (body) {
    body.innerHTML = `
      <div class="price-error-box">
        <p><strong>Không lấy được giá vàng.</strong></p>
        <p class="small">${escapeHtml(String(message))}</p>
        <button type="button" id="btn-retry-price" class="btn small">Thử lại</button>
      </div>`;
    const retry = document.getElementById('btn-retry-price');
    if (retry) retry.addEventListener('click', refreshPrice);
  }
  renderHoldings();
}

function updatePriceVndLine() {
  const el = document.getElementById('price-vnd');
  if (!el || currentPrice === null) return;
  const fx = currentFx();
  if (!fx) {
    el.innerHTML = 'Nhập tỷ giá VND/USD ở trên để xem quy đổi ra VND/lượng.';
    return;
  }
  const vnd = usdOzToVndPerLuong(currentPrice, fx);
  el.innerHTML = `Quy đổi theo tỷ giá <strong>${escapeHtml(formatInt(fx))}</strong> VND/USD: ≈ <strong>${escapeHtml(fmtVnd(vnd))}</strong>/lượng (≈ ${escapeHtml(fmtVnd(vnd / 10))}/chỉ).`;
}

function updateFxDependent() {
  updatePriceVndLine();
  renderHoldings();
}

function initConverter() {
  const valueEl = document.getElementById('cv-value');
  const unitEl = document.getElementById('cv-unit');
  const resultEl = document.getElementById('cv-result');
  const update = () => {
    const qty = Number(valueEl.value);
    const conv = convertGold(qty, unitEl.value);
    if (!conv || conv.gram < 0) {
      resultEl.innerHTML = '<span class="muted">Nhập số lượng để xem quy đổi.</span>';
      return;
    }
    resultEl.innerHTML = `
      <ul class="cv-list">
        <li><b>${escapeHtml(fmt2(conv.oz))}</b> oz</li>
        <li><b>${escapeHtml(fmt2(conv.luong))}</b> lượng</li>
        <li><b>${escapeHtml(fmt2(conv.chi))}</b> chỉ</li>
        <li><b>${escapeHtml(fmt2(conv.gram))}</b> gram</li>
      </ul>`;
  };
  valueEl.addEventListener('input', update);
  unitEl.addEventListener('change', update);
  update();
}

function describeAlert(alert) {
  const dir = alert.direction === 'below' ? 'Giá dưới' : 'Giá trên';
  const note = alert.note ? ` — ${escapeHtml(String(alert.note))}` : '';
  return `${dir} ${escapeHtml(formatPrice(alert.price))} USD/oz${note}`;
}

function checkAlerts(price) {
  const alerts = loadAlerts();
  const nowIso = new Date().toISOString();
  const triggeredNow = [];
  let changed = false;
  for (const a of alerts) {
    if (!a || !a.active) continue;
    const level = Number(a.price);
    if (!isFinite(level)) continue;
    const hit = a.direction === 'below' ? price <= level : price >= level;
    if (hit) {
      a.active = false;
      a.triggeredAt = nowIso;
      changed = true;
      triggeredNow.push(a);
    }
  }
  if (changed) save('alerts', alerts);
  if (triggeredNow.length) showAlertBanner(triggeredNow, price);
  renderAlerts();
}

function showAlertBanner(alerts, price) {
  const zone = document.getElementById('alert-zone');
  if (!zone) return;
  const items = alerts
    .map((a) => `<li>${describeAlert(a)} — giá hiện tại <strong>${escapeHtml(formatPrice(price))} USD/oz</strong></li>`)
    .join('');
  zone.innerHTML = `
    <div class="alert-banner" role="status">
      <div class="alert-banner-body">
        <strong>Giá đã chạm cảnh báo của bạn</strong>
        <ul>${items}</ul>
      </div>
      <button type="button" id="alert-banner-close" class="btn small">Đã biết</button>
    </div>`;
  const closeBtn = document.getElementById('alert-banner-close');
  if (closeBtn) closeBtn.addEventListener('click', () => (zone.innerHTML = ''));
}

function initHoldingsForm() {
  const form = document.getElementById('holding-form');
  const buyUnit = document.getElementById('h-buy-unit');
  const fxField = document.getElementById('h-fx-field');
  const fxInput = document.getElementById('h-fx');
  const syncFxField = () => {
    const isVnd = buyUnit.value === 'vnd_luong';
    fxField.hidden = !isVnd;
    if (isVnd && !fxInput.value) fxInput.value = currentFx() ?? '';
  };
  buyUnit.addEventListener('change', syncFxField);
  syncFxField();
  form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    submitHolding();
  });
  document.getElementById('h-cancel').addEventListener('click', resetHoldingForm);
  document.getElementById('holdings-body').addEventListener('click', (ev) => {
    const btn = ev.target.closest('button[data-act]');
    if (!btn) return;
    const id = btn.dataset.id;
    if (btn.dataset.act === 'del-holding') {
      if (!window.confirm('Xóa mục này khỏi danh mục vàng?')) return;
      save('holdings', loadHoldings().filter((h) => h.id !== id));
      renderHoldings();
    } else if (btn.dataset.act === 'edit-holding') {
      startEditHolding(id);
    }
  });
}

function setFormError(id, message) {
  const el = document.getElementById(id);
  if (!el) return;
  el.hidden = !message;
  el.textContent = message || '';
}

function submitHolding() {
  const qty = Number(document.getElementById('h-qty').value);
  const buyPrice = Number(document.getElementById('h-buy-price').value);
  const buyUnit = document.getElementById('h-buy-unit').value;
  const fx = Number(document.getElementById('h-fx').value);
  const name = document.getElementById('h-name').value.trim();
  const unit = document.getElementById('h-unit').value;
  if (!isFinite(qty) || qty <= 0) {
    setFormError('h-error', 'Số lượng phải là số lớn hơn 0.');
    return;
  }
  if (!isFinite(buyPrice) || buyPrice <= 0) {
    setFormError('h-error', 'Giá mua phải là số lớn hơn 0.');
    return;
  }
  if (buyUnit === 'vnd_luong' && (!isFinite(fx) || fx <= 0)) {
    setFormError('h-error', 'Khi nhập giá mua theo VND/lượng, hãy nhập tỷ giá VND/USD (số lớn hơn 0).');
    return;
  }
  const item = {
    id: editingHoldingId || uid(),
    name,
    unit,
    qty,
    buyUnit,
    buyPrice,
    fx: buyUnit === 'vnd_luong' ? fx : null,
    createdAt: new Date().toISOString(),
  };
  const list = loadHoldings();
  if (editingHoldingId) {
    const idx = list.findIndex((h) => h.id === editingHoldingId);
    if (idx >= 0) list[idx] = item;
    else list.push(item);
  } else {
    list.push(item);
  }
  save('holdings', list);
  resetHoldingForm();
  renderHoldings();
}

function startEditHolding(id) {
  const h = loadHoldings().find((x) => x.id === id);
  if (!h) return;
  editingHoldingId = id;
  document.getElementById('h-name').value = h.name || '';
  document.getElementById('h-unit').value = h.unit;
  document.getElementById('h-qty').value = h.qty;
  document.getElementById('h-buy-unit').value = h.buyUnit;
  document.getElementById('h-fx').value = h.fx ?? '';
  document.getElementById('h-buy-unit').dispatchEvent(new Event('change'));
  document.getElementById('h-buy-price').value = h.buyPrice;
  document.getElementById('holdings-form-title').textContent = 'Sửa mục trong danh mục';
  const submit = document.getElementById('h-submit');
  submit.textContent = 'Cập nhật';
  document.getElementById('h-cancel').hidden = false;
  setFormError('h-error', '');
  document.getElementById('holdings-form-title').scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function resetHoldingForm() {
  editingHoldingId = null;
  document.getElementById('h-name').value = '';
  document.getElementById('h-qty').value = '';
  document.getElementById('h-buy-price').value = '';
  document.getElementById('h-fx').value = '';
  document.getElementById('h-buy-unit').value = 'vnd_luong';
  document.getElementById('h-buy-unit').dispatchEvent(new Event('change'));
  document.getElementById('holdings-form-title').textContent = 'Thêm vàng vào danh mục';
  const submit = document.getElementById('h-submit');
  submit.textContent = 'Thêm vào danh mục';
  document.getElementById('h-cancel').hidden = true;
  setFormError('h-error', '');
}

function renderHoldings() {
  const body = document.getElementById('holdings-body');
  const sumEl = document.getElementById('holdings-sum');
  const noteEl = document.getElementById('holdings-note');
  if (!body) return;
  const list = loadHoldings();
  const fx = currentFx();
  noteEl.textContent = fx
    ? `Lãi/lỗ quy VND theo tỷ giá bạn nhập ở khung Giá vàng: ${formatInt(fx)} VND/USD.`
    : 'Nhập tỷ giá VND/USD ở khung Giá vàng để xem lãi/lỗ quy VND.';
  if (!list.length) {
    if (sumEl) sumEl.textContent = '';
    body.innerHTML =
      '<div class="empty-state">Chưa có vàng nào trong danh mục. Thêm mục đầu tiên bên dưới — ví dụ: 1 lượng nhẫn trơn, giá mua 112.500.000 VND/lượng, tỷ giá 26.000.</div>';
    return;
  }
  let totalOz = 0;
  let pnlUsdSum = 0;
  let pnlVndSum = 0;
  let hasPnl = false;
  let hasPnlVnd = false;
  const rows = list
    .map((h) => {
      const unitLabel = UNITS[h.unit] ? UNITS[h.unit].label : h.unit;
      const grams = toGrams(h.qty, h.unit);
      const oz = grams / GRAMS_PER_OZ;
      totalOz += isFinite(oz) ? oz : 0;
      const basis = holdingBasisUsdOz(h);
      const pnl = currentPrice !== null ? holdingPnl(h, currentPrice, fx) : null;
      if (pnl) {
        hasPnl = true;
        pnlUsdSum += pnl.pnlUsd;
        if (pnl.pnlVnd !== null) {
          hasPnlVnd = true;
          pnlVndSum += pnl.pnlVnd;
        }
      }
      const title = h.name ? escapeHtml(h.name) : `Vàng (${escapeHtml(unitLabel)})`;
      const buyLine =
        h.buyUnit === 'usd_oz'
          ? `${escapeHtml(formatPrice(h.buyPrice))} USD/oz`
          : `${escapeHtml(formatInt(h.buyPrice))} VND/lượng`;
      const basisSub = isFinite(basis) ? `<div class="cell-sub">≈ ${escapeHtml(formatPrice(basis))} USD/oz</div>` : '';
      const curLine =
        currentPrice !== null
          ? `${escapeHtml(formatPrice(currentPrice))} USD/oz`
          : '<span class="muted">—</span>';
      const curSub =
        currentPrice !== null && fx
          ? `<div class="cell-sub">≈ ${escapeHtml(fmtVnd(usdOzToVndPerLuong(currentPrice, fx)))}/lượng</div>`
          : '';
      const cls = !pnl ? '' : pnl.pnlUsd >= 0 ? 'pos' : 'neg';
      return `
      <tr>
        <td>
          <div class="cell-title">${title}</div>
          <div class="cell-sub">${escapeHtml(formatPrice(h.qty))} ${escapeHtml(unitLabel)} ≈ ${escapeHtml(fmt2(grams))} g · ${escapeHtml(fmt2(oz))} oz</div>
        </td>
        <td><div>${buyLine}</div>${basisSub}</td>
        <td><div>${curLine}</div>${curSub}</td>
        <td class="num ${cls}">${pnl ? escapeHtml(fmtSignedUsd(pnl.pnlUsd)) : '—'}</td>
        <td class="num ${cls}">${pnl && pnl.pnlVnd !== null ? escapeHtml(fmtVnd(pnl.pnlVnd)) : '—'}</td>
        <td class="row-actions">
          <button type="button" class="btn small" data-act="edit-holding" data-id="${escapeHtml(h.id)}">Sửa</button>
          <button type="button" class="btn small danger" data-act="del-holding" data-id="${escapeHtml(h.id)}">Xóa</button>
        </td>
      </tr>`;
    })
    .join('');
  body.innerHTML = `
    <div class="table-wrap">
      <table class="table">
        <thead>
          <tr>
            <th>Mục</th><th>Giá mua</th><th>Giá hiện tại</th>
            <th class="num">Lãi/lỗ (USD)</th><th class="num">Lãi/lỗ (VND)</th><th>Hành động</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
  if (sumEl) {
    sumEl.textContent = holdingsSumText({
      totalOz,
      pnlUsd: hasPnl && currentPrice !== null ? pnlUsdSum : null,
      pnlVnd: hasPnlVnd ? pnlVndSum : null,
    });
  }
}

function initJournalForm() {
  const form = document.getElementById('journal-form');
  const dateEl = document.getElementById('j-date');
  if (!dateEl.value) {
    const d = new Date();
    dateEl.value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }
  form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    submitJournal();
  });
  document.getElementById('j-cancel').addEventListener('click', resetJournalForm);
  document.getElementById('journal-body').addEventListener('click', (ev) => {
    const btn = ev.target.closest('button[data-act]');
    if (!btn) return;
    const id = btn.dataset.id;
    if (btn.dataset.act === 'del-journal') {
      if (!window.confirm('Xóa lệnh này khỏi nhật ký?')) return;
      save('journal', loadJournal().filter((t) => t.id !== id));
      renderJournal();
    } else if (btn.dataset.act === 'edit-journal') {
      startEditJournal(id);
    }
  });
}

function submitJournal() {
  const date = document.getElementById('j-date').value;
  const side = document.getElementById('j-side').value;
  const lots = Number(document.getElementById('j-lots').value);
  const entry = Number(document.getElementById('j-entry').value);
  const exit = Number(document.getElementById('j-exit').value);
  const slRaw = document.getElementById('j-sl').value;
  const sl = slRaw === '' ? null : Number(slRaw);
  const note = document.getElementById('j-note').value.trim();
  if (!date) {
    setFormError('j-error', 'Hãy chọn ngày giao dịch.');
    return;
  }
  if (!isFinite(lots) || lots <= 0) {
    setFormError('j-error', 'Số lot phải là số lớn hơn 0.');
    return;
  }
  if (!isFinite(entry) || entry <= 0 || !isFinite(exit) || exit <= 0) {
    setFormError('j-error', 'Giá vào và giá ra phải là số lớn hơn 0.');
    return;
  }
  if (sl !== null && isFinite(sl)) {
    if (sl <= 0) {
      setFormError('j-error', 'Giá cắt lỗ phải là số lớn hơn 0.');
      return;
    }
    if (side === 'buy' && sl >= entry) {
      setFormError('j-error', 'Với lệnh Mua, giá cắt lỗ phải thấp hơn giá vào.');
      return;
    }
    if (side === 'sell' && sl <= entry) {
      setFormError('j-error', 'Với lệnh Bán, giá cắt lỗ phải cao hơn giá vào.');
      return;
    }
  }
  const item = {
    id: editingJournalId || uid(),
    date,
    side,
    lots,
    entry,
    exit,
    sl: sl !== null && isFinite(sl) ? sl : null,
    note,
    createdAt: new Date().toISOString(),
  };
  const list = loadJournal();
  if (editingJournalId) {
    const idx = list.findIndex((t) => t.id === editingJournalId);
    if (idx >= 0) list[idx] = item;
    else list.push(item);
  } else {
    list.push(item);
  }
  save('journal', list);
  resetJournalForm();
  renderJournal();
}

function startEditJournal(id) {
  const t = loadJournal().find((x) => x.id === id);
  if (!t) return;
  editingJournalId = id;
  document.getElementById('j-date').value = t.date || '';
  document.getElementById('j-side').value = t.side;
  document.getElementById('j-lots').value = t.lots;
  document.getElementById('j-entry').value = t.entry;
  document.getElementById('j-exit').value = t.exit;
  document.getElementById('j-sl').value = t.sl ?? '';
  document.getElementById('j-note').value = t.note || '';
  document.getElementById('journal-form-title').textContent = 'Sửa lệnh';
  document.getElementById('j-submit').textContent = 'Cập nhật';
  document.getElementById('j-cancel').hidden = false;
  setFormError('j-error', '');
  document.getElementById('journal-form-title').scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function resetJournalForm() {
  editingJournalId = null;
  document.getElementById('j-lots').value = '';
  document.getElementById('j-entry').value = '';
  document.getElementById('j-exit').value = '';
  document.getElementById('j-sl').value = '';
  document.getElementById('j-note').value = '';
  const d = new Date();
  document.getElementById('j-date').value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  document.getElementById('journal-form-title').textContent = 'Thêm lệnh';
  document.getElementById('j-submit').textContent = 'Thêm lệnh';
  document.getElementById('j-cancel').hidden = true;
  setFormError('j-error', '');
}

let lastEquity = [];

function renderJournal() {
  const statsEl = document.getElementById('journal-stats');
  const bodyEl = document.getElementById('journal-body');
  if (!statsEl || !bodyEl) return;
  const list = loadJournal();
  const stats = journalStats(list);
  lastEquity = stats.equity;
  statsEl.innerHTML = `
    <div class="stat-card"><span class="stat-label">Số lệnh</span><b class="stat-value">${formatInt(stats.count)}</b><span class="stat-sub">${stats.wins} thắng · ${stats.losses} lỗ · ${stats.breakeven} hòa</span></div>
    <div class="stat-card"><span class="stat-label">Tỷ lệ thắng</span><b class="stat-value">${escapeHtml(fmtPct(stats.winRate))}</b><span class="stat-sub">trên ${formatInt(stats.count)} lệnh đã ghi</span></div>
    <div class="stat-card"><span class="stat-label">R trung bình</span><b class="stat-value">${escapeHtml(fmtR(stats.avgR))}</b><span class="stat-sub">lãi/lỗ ÷ rủi ro (khoảng vào–SL)</span></div>
    <div class="stat-card"><span class="stat-label">Kỳ vọng / lệnh</span><b class="stat-value">${escapeHtml(fmtSignedUsd(stats.expectancy))}</b><span class="stat-sub">trung bình mỗi lệnh</span></div>
    <div class="stat-card"><span class="stat-label">Tổng lãi/lỗ</span><b class="stat-value">${escapeHtml(fmtSignedUsd(stats.totalPnl))}</b><span class="stat-sub">quy ước 1 lot = 100 oz</span></div>
    <div class="stat-card"><span class="stat-label">Drawdown lớn nhất</span><b class="stat-value">${escapeHtml(formatPrice(stats.maxDrawdown))} USD</b><span class="stat-sub">mức giảm sâu nhất từ đỉnh</span></div>`;
  drawEquityFromState();
  if (!list.length) {
    bodyEl.innerHTML =
      '<div class="empty-state">Chưa có lệnh nào trong nhật ký. Thêm lệnh đầu tiên bên dưới để xem thống kê tỷ lệ thắng, R trung bình, kỳ vọng và đường equity.</div>';
    return;
  }
  const sorted = list
    .slice()
    .sort((a, b) => String(b.date || '').localeCompare(String(a.date || '')));
  const rows = sorted
    .map((t) => {
      const res = tradeResult(t) || { pnl: null, r: null };
      const pnlCls = res.pnl === null ? '' : res.pnl >= 0 ? 'pos' : 'neg';
      const sideCls = t.side === 'sell' ? 'red' : 'green';
      const sideTxt = t.side === 'sell' ? 'Bán' : 'Mua';
      return `
      <tr>
        <td>${escapeHtml(fmtDate(t.date))}</td>
        <td><span class="badge ${sideCls}">${sideTxt}</span></td>
        <td class="num">${escapeHtml(fmt2(t.lots))}</td>
        <td class="num">${escapeHtml(formatPrice(t.entry))}</td>
        <td class="num">${escapeHtml(formatPrice(t.exit))}</td>
        <td class="num">${t.sl !== null && t.sl !== undefined ? escapeHtml(formatPrice(t.sl)) : '—'}</td>
        <td class="num ${pnlCls}">${res.pnl === null ? '—' : escapeHtml(fmtSignedUsd(res.pnl))}</td>
        <td class="num">${escapeHtml(fmtR(res.r))}</td>
        <td class="journal-note" title="${escapeHtml(t.note || '')}">${escapeHtml(t.note || '—')}</td>
        <td class="row-actions">
          <button type="button" class="btn small" data-act="edit-journal" data-id="${escapeHtml(t.id)}">Sửa</button>
          <button type="button" class="btn small danger" data-act="del-journal" data-id="${escapeHtml(t.id)}">Xóa</button>
        </td>
      </tr>`;
    })
    .join('');
  bodyEl.innerHTML = `
    <div class="table-wrap">
      <table class="table">
        <thead>
          <tr>
            <th>Ngày</th><th>Phía</th><th class="num">Lot</th><th class="num">Giá vào</th><th class="num">Giá ra</th>
            <th class="num">SL</th><th class="num">Kết quả</th><th class="num">R</th><th>Ghi chú</th><th>Hành động</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
}

function drawEquityFromState() {
  const canvas = document.getElementById('eq-chart');
  if (!canvas) return;
  drawEquity(canvas, lastEquity);
}

function drawEquity(canvas, points) {
  const wrap = canvas.parentElement;
  if (!wrap) return;
  const w = wrap.clientWidth;
  const h = wrap.clientHeight;
  if (!w || !h) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, w, h);
  const vals = (points || []).map((p) => Number(p.equity)).filter((v) => isFinite(v));
  if (vals.length < 2) {
    ctx.fillStyle = CHART_COLORS.axis;
    ctx.font = '13px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('Chưa có dữ liệu — hãy thêm lệnh vào nhật ký', w / 2, h / 2);
    ctx.textAlign = 'start';
    ctx.textBaseline = 'alphabetic';
    return;
  }
  let min = Math.min(0, ...vals);
  let max = Math.max(0, ...vals);
  if (max === min) {
    max += 1;
    min -= 1;
  }
  const pad = (max - min) * 0.12;
  min -= pad;
  max += pad;
  const padL = 10;
  const padR = 74;
  const padT = 12;
  const padB = 24;
  const x0 = padL;
  const x1 = Math.max(x0 + 30, w - padR);
  const y0 = padT;
  const y1 = h - padB;
  const n = vals.length;
  const xAt = (i) => (n <= 1 ? x0 : x0 + (i / (n - 1)) * (x1 - x0));
  const yAt = (v) => y1 - ((v - min) / (max - min)) * (y1 - y0);
  ctx.strokeStyle = CHART_COLORS.grid;
  ctx.lineWidth = 1;
  ctx.fillStyle = CHART_COLORS.axis;
  ctx.font = '10.5px sans-serif';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  const tickCount = 4;
  for (let k = 0; k <= tickCount; k++) {
    const v = min + ((max - min) * k) / tickCount;
    const y = Math.round(yAt(v)) + 0.5;
    ctx.beginPath();
    ctx.moveTo(x0, y);
    ctx.lineTo(x1, y);
    ctx.stroke();
    ctx.fillText(formatInt(Math.round(v)), x1 + 6, y);
  }
  if (min < 0 && max > 0) {
    ctx.strokeStyle = CHART_COLORS.red;
    ctx.setLineDash([5, 4]);
    const zy = Math.round(yAt(0)) + 0.5;
    ctx.beginPath();
    ctx.moveTo(x0, zy);
    ctx.lineTo(x1, zy);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  const firstDate = points[1] && points[1].date ? fmtDate(points[1].date) : '';
  const lastPt = points[points.length - 1];
  const lastDate = lastPt && lastPt.date ? fmtDate(lastPt.date) : '';
  ctx.textBaseline = 'alphabetic';
  ctx.textAlign = 'left';
  if (firstDate) ctx.fillText(firstDate, x0, h - 8);
  if (lastDate && lastDate !== firstDate) {
    ctx.textAlign = 'right';
    ctx.fillText(lastDate, x1, h - 8);
    ctx.textAlign = 'left';
  }
  ctx.save();
  ctx.beginPath();
  ctx.rect(x0, y0, x1 - x0, y1 - y0);
  ctx.clip();
  ctx.beginPath();
  ctx.moveTo(xAt(0), yAt(vals[0]));
  for (let i = 1; i < n; i++) ctx.lineTo(xAt(i), yAt(vals[i]));
  ctx.strokeStyle = CHART_COLORS.green;
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.lineTo(xAt(n - 1), yAt(Math.max(min, Math.min(0, max))));
  ctx.lineTo(xAt(0), yAt(Math.max(min, Math.min(0, max))));
  ctx.closePath();
  ctx.fillStyle = CHART_COLORS.greenSoft;
  ctx.fill();
  ctx.beginPath();
  ctx.arc(xAt(n - 1), yAt(vals[n - 1]), 3.5, 0, Math.PI * 2);
  ctx.fillStyle = CHART_COLORS.green;
  ctx.fill();
  ctx.restore();
}

function initAlertForm() {
  document.getElementById('alert-form').addEventListener('submit', (ev) => {
    ev.preventDefault();
    const price = Number(document.getElementById('a-price').value);
    const direction = document.getElementById('a-direction').value;
    const note = document.getElementById('a-note').value.trim();
    if (!isFinite(price) || price <= 0) {
      setFormError('a-error', 'Mức giá phải là số lớn hơn 0 (đơn vị USD/oz).');
      return;
    }
    const list = loadAlerts();
    list.push({
      id: uid(),
      direction,
      price,
      note,
      active: true,
      createdAt: new Date().toISOString(),
      triggeredAt: null,
    });
    save('alerts', list);
    document.getElementById('a-price').value = '';
    document.getElementById('a-note').value = '';
    setFormError('a-error', '');
    renderAlerts();
    if (currentPrice !== null) checkAlerts(currentPrice);
  });
  document.getElementById('alerts-body').addEventListener('click', (ev) => {
    const btn = ev.target.closest('button[data-act]');
    if (!btn) return;
    const id = btn.dataset.id;
    if (btn.dataset.act === 'del-alert') {
      if (!window.confirm('Xóa cảnh báo này?')) return;
      save('alerts', loadAlerts().filter((a) => a.id !== id));
      renderAlerts();
    } else if (btn.dataset.act === 'rearm-alert') {
      const list = loadAlerts();
      const a = list.find((x) => x.id === id);
      if (a) {
        a.active = true;
        a.triggeredAt = null;
        save('alerts', list);
      }
      renderAlerts();
      if (currentPrice !== null) checkAlerts(currentPrice);
    }
  });
}

function renderAlerts() {
  const body = document.getElementById('alerts-body');
  if (!body) return;
  const alerts = loadAlerts();
  if (!alerts.length) {
    body.innerHTML =
      '<div class="empty-state">Chưa có cảnh báo nào. Đặt một mức giá để Gold Academy nhắc bạn ngay trong trang này khi giá chạm.</div>';
    return;
  }
  body.innerHTML = alerts
    .map((a) => {
      const status = a.active
        ? '<span class="badge">Đang chờ giá chạm</span>'
        : `<span class="badge gold">Đã chạm${a.triggeredAt ? ` lúc ${escapeHtml(formatDateTime(a.triggeredAt))}` : ''}</span>`;
      return `
      <div class="alert-item${a.active ? '' : ' hit'}">
        <div class="alert-item-main">
          <div class="cell-title">${describeAlert(a)}</div>
          <div class="cell-sub">${status}</div>
        </div>
        <div class="row-actions">
          ${a.active ? '' : `<button type="button" class="btn small" data-act="rearm-alert" data-id="${escapeHtml(a.id)}">Kích hoạt lại</button>`}
          <button type="button" class="btn small danger" data-act="del-alert" data-id="${escapeHtml(a.id)}">Xóa</button>
        </div>
      </div>`;
    })
    .join('');
}
