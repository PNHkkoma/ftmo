import { api, errorMessage, formatDateTime } from '../api.js';
import { load, save } from '../storage.js';
import { CandleChart } from '../chart.js';
import { atr, sma } from '../indicators.js';
import { PaperAccount } from '../sim-engine.js';

const moneyFmt = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const intFmt = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 });
const priceFmt = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function fmtMoney(v) {
  const n = Number(v);
  if (!isFinite(n)) return '—';
  const sign = n > 0 ? '+' : n < 0 ? '−' : '';
  return sign + moneyFmt.format(Math.abs(n));
}

export function fmtPrice(v) {
  const n = Number(v);
  if (!isFinite(n)) return '—';
  return priceFmt.format(n);
}

export function fmtInt(v) {
  const n = Number(v);
  if (!isFinite(n)) return '—';
  return intFmt.format(n);
}

export function pnlClass(v) {
  const n = Number(v);
  return n > 0 ? 'pos' : n < 0 ? 'neg' : '';
}

export const TIMEFRAMES = [
  { v: 'M15', label: 'M15 · 15 phút' },
  { v: 'H1', label: 'H1 · 1 giờ' },
  { v: 'H4', label: 'H4 · 4 giờ' },
  { v: 'D1', label: 'D1 · 1 ngày' },
];

export const SPEED_OPTIONS = [
  { v: 1400, label: 'Tốc độ chậm' },
  { v: 800, label: 'Tốc độ thường' },
  { v: 400, label: 'Tốc độ nhanh' },
  { v: 150, label: 'Tốc độ rất nhanh' },
];

const REASON_LABELS = {
  sl: 'Chạm SL',
  sl_gap: 'SL (nhảy giá)',
  tp: 'Chạm TP',
  manual: 'Đóng tay',
  stop_out: 'Stop out',
  ket_thuc: 'Kết thúc phiên',
};

function reasonLabel(r) {
  return REASON_LABELS[r] || r;
}

function shortEventText(text) {
  const t = String(text);
  return t.length > 26 ? t.slice(0, 25) + '…' : t;
}

function tradeSideLabel(side) {
  return side === 'buy' ? 'Mua' : 'Bán';
}

export function expectedFill(side, closePrice, spread = 0, slippage = 0) {
  const c = Number(closePrice);
  if (!isFinite(c) || c <= 0) return null;
  const half = Math.max(0, Number(spread) || 0) / 2;
  const slip = Math.max(0, Number(slippage) || 0);
  return side === 'buy' ? c + half + slip : c - half - slip;
}

/**
 * Tạo một "bàn giao dịch" phát lại từng nến, dùng chung cho Demo và Giả lập.
 * config: { bars, spread, slippage, revealFrom, startBalance, timeframe,
 *           events, onFinish, speedMs }
 * Trả về { el, destroy, endSession }.
 */
export function createReplaySession(container, config) {
  const bars = Array.isArray(config.bars) ? config.bars : [];
  const spreadArr = Array.isArray(config.spread) ? config.spread : [];
  const slippageArr = Array.isArray(config.slippage) ? config.slippage : [];
  const events = Array.isArray(config.events) ? config.events : [];
  const revealFrom = Math.max(1, Math.min(Number(config.revealFrom) || 1, bars.length));
  const timeframe = config.timeframe || 'H1';
  const speedMs = Number(config.speedMs) || 800;
  const periodText = config.periodText || '';

  let account = new PaperAccount({ balance: config.startBalance || 10000 });
  let idx = revealFrom - 1;
  let playing = false;
  let ended = false;
  let timer = 0;
  let speed = speedMs;
  let showMA = false;
  let nextTimer = 0;

  container.innerHTML = `
    <div class="desk">
      <div class="desk-main">
        <section class="panel desk-chart-panel">
          <div class="desk-toolbar">
            <span class="badge gold">XAU/USD · ${escapeHtml(timeframe)}</span>
            ${periodText ? `<span class="muted small desk-period">${escapeHtml(periodText)}</span>` : ''}
            <span class="desk-progress small muted">Nến 0/0</span>
            <div class="desk-progressbar" aria-hidden="true"><div class="desk-progressbar-fill"></div></div>
          </div>
          <div class="desk-controls">
            <button type="button" class="btn small js-next">Tới 1 nến</button>
            <button type="button" class="btn small primary js-play">Tự chạy</button>
            <button type="button" class="btn small js-pause" disabled>Tạm dừng</button>
            <button type="button" class="btn small js-restart">Chạy lại</button>
            <button type="button" class="btn small danger js-end">Kết thúc phiên</button>
            <select class="js-speed" aria-label="Tốc độ phát lại">
              ${SPEED_OPTIONS.map(
                (o) => `<option value="${o.v}"${o.v === speed ? ' selected' : ''}>${o.label}</option>`
              ).join('')}
            </select>
            <label class="desk-ma small"><input type="checkbox" class="js-ma"> MA(20)</label>
          </div>
          <div class="chart-wrap desk-chart"><canvas></canvas></div>
        </section>
        ${
          events.length
            ? `
        <section class="panel desk-events-panel">
          <h2>Sự kiện thị trường</h2>
          <p class="muted small">Sự kiện sẽ hiện ra khi phát lại tới đúng nến tương ứng.</p>
          <ul class="event-feed js-feed"></ul>
        </section>`
            : ''
        }
        <section class="panel desk-summary-panel js-summary hidden"></section>
      </div>
      <aside class="desk-side">
        <section class="panel desk-account">
          <h2>Tài khoản ảo</h2>
          <div class="stat-grid">
            <div class="stat-cell"><span>Số dư</span><b class="js-balance">—</b></div>
            <div class="stat-cell"><span>Equity</span><b class="js-equity">—</b></div>
            <div class="stat-cell"><span>Lãi/lỗ thả nổi</span><b class="js-floating">—</b></div>
            <div class="stat-cell"><span>Margin dùng</span><b class="js-margin">—</b></div>
            <div class="stat-cell"><span>Margin khả dụng</span><b class="js-free">—</b></div>
            <div class="stat-cell"><span>Margin level</span><b class="js-level">—</b></div>
          </div>
          <p class="muted small desk-note">
            <strong>Equity</strong> = Số dư + lãi/lỗ thả nổi của các lệnh đang mở.
            <strong>Margin dùng</strong> = tiền bị chặn cho lệnh đang mở (giá × 100 oz × lot ÷ đòn bẩy 1:100).
            <strong>Margin khả dụng</strong> = phần Equity còn lại để mở lệnh mới.
            <strong>Margin level</strong> = Equity ÷ Margin dùng × 100% — tụt dưới <strong>50%</strong>
            hệ thống sẽ tự đóng lệnh lỗ nhất (stop out).
          </p>
        </section>
        <section class="panel desk-order js-order-panel">
          <h2>Đặt lệnh</h2>
          <div class="side-toggle" role="group" aria-label="Phía lệnh">
            <button type="button" class="side-btn buy active js-side-buy">Mua (Long)</button>
            <button type="button" class="side-btn sell js-side-sell">Bán (Short)</button>
          </div>
          <div class="order-grid">
            <div class="field">
              <label for="ord-lots">Khối lượng (lot)</label>
              <input id="ord-lots" class="js-lots" type="number" min="0.01" max="10" step="0.01" value="0.1">
            </div>
            <div class="field">
              <label for="ord-risk">Rủi ro mỗi lệnh</label>
              <select id="ord-risk" class="js-risk">
                <option value="0.5">0,5% số dư</option>
                <option value="1" selected>1% số dư</option>
                <option value="2">2% số dư</option>
              </select>
            </div>
            <div class="field">
              <label for="ord-sl">Cắt lỗ (SL)</label>
              <input id="ord-sl" class="js-sl" type="number" step="0.01" placeholder="Tùy chọn">
            </div>
            <div class="field">
              <label for="ord-tp">Chốt lời (TP)</label>
              <input id="ord-tp" class="js-tp" type="number" step="0.01" placeholder="Tùy chọn">
            </div>
          </div>
          <div class="order-actions">
            <button type="button" class="btn small js-suggest">SL/TP theo ATR</button>
            <button type="button" class="btn small js-sizebyrisk">Lot theo rủi ro</button>
          </div>
          <p class="risk-hint js-riskhint small"></p>
          <p class="form-error js-order-error" hidden></p>
          <button type="button" class="btn primary js-submit">Đặt lệnh Mua</button>
          <p class="desk-price muted small js-price"></p>
        </section>
        <section class="panel desk-trades">
          <h2>Lệnh đang mở</h2>
          <div class="mini-table js-positions"></div>
          <h3 class="desk-subhead">Lệnh đã đóng</h3>
          <div class="mini-table js-closed"></div>
        </section>
      </aside>
    </div>`;

  const canvas = container.querySelector('.desk-chart canvas');
  const chart = new CandleChart(canvas);
  const els = {
    progress: container.querySelector('.desk-progress'),
    progressFill: container.querySelector('.desk-progressbar-fill'),
    feed: container.querySelector('.js-feed'),
    summary: container.querySelector('.js-summary'),
    balance: container.querySelector('.js-balance'),
    equity: container.querySelector('.js-equity'),
    floating: container.querySelector('.js-floating'),
    margin: container.querySelector('.js-margin'),
    free: container.querySelector('.js-free'),
    level: container.querySelector('.js-level'),
    orderPanel: container.querySelector('.js-order-panel'),
    lots: container.querySelector('.js-lots'),
    risk: container.querySelector('.js-risk'),
    sl: container.querySelector('.js-sl'),
    tp: container.querySelector('.js-tp'),
    riskHint: container.querySelector('.js-riskhint'),
    orderError: container.querySelector('.js-order-error'),
    submit: container.querySelector('.js-submit'),
    price: container.querySelector('.js-price'),
    positions: container.querySelector('.js-positions'),
    closed: container.querySelector('.js-closed'),
    play: container.querySelector('.js-play'),
    pause: container.querySelector('.js-pause'),
    next: container.querySelector('.js-next'),
    restart: container.querySelector('.js-restart'),
    end: container.querySelector('.js-end'),
    speed: container.querySelector('.js-speed'),
    ma: container.querySelector('.js-ma'),
  };

  let side = 'buy';
  const shownEvents = new Set();
  const entryMarkers = new Map();

  function spreadAt(i) {
    return Number(spreadArr[i]) || 0;
  }

  function slippageAt(i) {
    return Number(slippageArr[i]) || 0;
  }

  function currentBar() {
    return bars[idx] || null;
  }

  function buildLines() {
    const lines = [];
    for (const p of account.positions) {
      lines.push({ price: p.openPrice, color: '#b8860b', label: `#${p.id} ${tradeSideLabel(p.side)}` });
      if (p.sl !== null) lines.push({ price: p.sl, color: '#a8402f', label: 'SL' });
      if (p.tp !== null) lines.push({ price: p.tp, color: '#346538', label: 'TP' });
    }
    return lines;
  }

  function buildMarkers() {
    const markers = [];
    for (const p of account.positions) {
      const m = entryMarkers.get(p.id);
      if (m) markers.push(m);
    }
    for (const ev of events) {
      if (ev.bar <= idx && bars[ev.bar]) {
        markers.push({
          index: ev.bar,
          price: bars[ev.bar].h,
          text: shortEventText(ev.text),
          color: '#b8860b',
        });
      }
    }
    return markers;
  }

  function renderChart() {
    const visible = bars.slice(0, idx + 1);
    chart.setBars(visible);
    if (showMA) {
      chart.setOverlays([{ values: sma(visible.map((b) => b.c), 20), color: '#5f635c' }]);
    } else {
      chart.setOverlays([]);
    }
    chart.setLines(buildLines());
    chart.setMarkers(buildMarkers());
  }

  function renderAccount() {
    const st = account.stats;
    els.balance.textContent = `${moneyFmt.format(account.balance)} USD`;
    els.equity.textContent = `${moneyFmt.format(account.equity)} USD`;
    els.floating.textContent = `${fmtMoney(account.floatingPnlTotal)} USD`;
    els.floating.className = `js-floating ${pnlClass(account.floatingPnlTotal)}`;
    els.margin.textContent = `${moneyFmt.format(account.marginUsed)} USD`;
    els.free.textContent = `${moneyFmt.format(account.freeMargin)} USD`;
    const ml = account.marginLevel;
    els.level.textContent = ml === null ? '—' : `${moneyFmt.format(ml)}%`;
    els.level.className = `js-level ${ml !== null && ml < 100 ? 'neg' : ''}`;
    return st;
  }

  function renderProgress() {
    els.progress.textContent = `Nến ${idx + 1}/${bars.length}`;
    const pctDone = ((idx + 1) / bars.length) * 100;
    els.progressFill.style.width = `${pctDone}%`;
  }

  function renderPositions() {
    const positions = account.positions;
    if (!positions.length) {
      els.positions.innerHTML = '<p class="muted small">Chưa có lệnh nào đang mở.</p>';
    } else {
      els.positions.innerHTML = `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>#</th><th>Phía</th><th class="num">Lot</th><th class="num">Giá mở</th><th class="num">Lãi/lỗ</th><th></th></tr></thead>
            <tbody>
              ${positions
                .map(
                  (p) => `
              <tr>
                <td>#${p.id}</td>
                <td>${tradeSideLabel(p.side)}</td>
                <td class="num">${fmtPrice(p.lots)}</td>
                <td class="num">${fmtPrice(p.openPrice)}</td>
                <td class="num ${pnlClass(account.floatingPnl(p))}">${fmtMoney(account.floatingPnl(p))}</td>
                <td><button type="button" class="btn small danger js-close" data-id="${p.id}">Đóng</button></td>
              </tr>`
                )
                .join('')}
            </tbody>
          </table>
        </div>`;
    }
    const closed = account.closedTrades.slice(-10).reverse();
    if (!closed.length) {
      els.closed.innerHTML = '<p class="muted small">Chưa có lệnh nào được đóng.</p>';
    } else {
      els.closed.innerHTML = `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>#</th><th>Phía</th><th class="num">Lot</th><th class="num">Mở</th><th class="num">Đóng</th><th class="num">Lãi/lỗ</th><th>Lý do</th></tr></thead>
            <tbody>
              ${closed
                .map(
                  (t) => `
              <tr>
                <td>#${t.id}</td>
                <td>${tradeSideLabel(t.side)}</td>
                <td class="num">${fmtPrice(t.lots)}</td>
                <td class="num">${fmtPrice(t.openPrice)}</td>
                <td class="num">${fmtPrice(t.closePrice)}</td>
                <td class="num ${pnlClass(t.pnl)}">${fmtMoney(t.pnl)}</td>
                <td class="small">${reasonLabel(t.reason)}</td>
              </tr>`
                )
                .join('')}
            </tbody>
          </table>
        </div>
        ${account.closedTrades.length > 10 ? '<p class="muted small">Hiển thị 10 lệnh gần nhất.</p>' : ''}`;
    }
  }

  function renderOrderPanel() {
    const bar = currentBar();
    if (!bar) return;
    els.price.textContent =
      `Giá hiện tại (close): ${fmtPrice(bar.c)} USD · spread ${fmtPrice(spreadAt(idx))} USD` +
      (slippageAt(idx) > 0 ? ` · trượt giá ${fmtPrice(slippageAt(idx))} USD` : '');
    els.submit.textContent = `Đặt lệnh ${tradeSideLabel(side)}`;
    els.submit.classList.toggle('sell-active', side === 'sell');
    const fill = expectedFill(side, bar.c, spreadAt(idx), slippageAt(idx));
    const slVal = Number(els.sl.value);
    const lotsVal = Number(els.lots.value);
    if (fill !== null && els.sl.value !== '' && isFinite(slVal) && slVal > 0 && isFinite(lotsVal) && lotsVal > 0) {
      const risk = Math.abs(fill - slVal) * 100 * lotsVal;
      const pctRisk = (risk / account.balance) * 100;
      const over = risk > 0.02 * account.balance;
      els.riskHint.innerHTML = `Nếu SL khớp: mất ≈ <strong class="${over ? 'neg' : 'pos'}">${fmtPrice(
        risk
      )} USD</strong> (${fmtPrice(pctRisk)}% số dư)${over ? ' — vượt mức 2%/lệnh!' : ''}`;
    } else {
      els.riskHint.innerHTML =
        'Chưa có SL: lệnh sẽ bị tính là <strong class="neg">lỗi kỷ luật (không đặt SL)</strong>.';
    }
  }

  function revealEvents(force) {
    if (!els.feed) return;
    for (const ev of events) {
      if (shownEvents.has(ev.bar)) continue;
      if (force || ev.bar <= idx) {
        shownEvents.add(ev.bar);
        const li = document.createElement('li');
        li.className = 'event-item' + (ev.bar === idx && !force ? ' new' : '');
        li.innerHTML = `<span class="ev-bar">Nến ${ev.bar + 1}</span><span>${escapeHtml(ev.text)}</span>`;
        els.feed.appendChild(li);
        els.feed.scrollTop = els.feed.scrollHeight;
      }
    }
  }

  function renderAll() {
    renderChart();
    renderAccount();
    renderProgress();
    renderPositions();
    renderOrderPanel();
  }

  function setPlayingUI() {
    els.play.disabled = playing || ended;
    els.pause.disabled = !playing || ended;
    els.next.disabled = ended;
    els.end.disabled = ended;
  }

  function step() {
    if (ended || idx >= bars.length - 1) {
      pause();
      if (!ended) endSession();
      return;
    }
    idx += 1;
    const bar = bars[idx];
    account.onBar(bar, { spread: spreadAt(idx), slippage: slippageAt(idx) });
    revealEvents(false);
    renderAll();
    if (idx >= bars.length - 1) {
      pause();
      endSession();
    }
  }

  function play() {
    if (playing || ended) return;
    playing = true;
    setPlayingUI();
    scheduleNext();
  }

  function scheduleNext() {
    clearTimeout(nextTimer);
    nextTimer = setTimeout(() => {
      if (!playing || ended) return;
      step();
      if (playing) scheduleNext();
    }, speed);
  }

  function pause() {
    playing = false;
    clearTimeout(nextTimer);
    setPlayingUI();
  }

  function fillOrderError(msg) {
    els.orderError.hidden = false;
    els.orderError.textContent = msg;
  }

  function clearOrderError() {
    els.orderError.hidden = true;
    els.orderError.textContent = '';
  }

  function placeOrder() {
    if (ended) return;
    clearOrderError();
    const bar = currentBar();
    if (!bar) return;
    const lots = Number(els.lots.value);
    const slRaw = els.sl.value === '' ? null : Number(els.sl.value);
    const tpRaw = els.tp.value === '' ? null : Number(els.tp.value);
    if (!isFinite(lots) || lots <= 0) {
      fillOrderError('Khối lượng phải là số dương (tối thiểu 0,01 lot).');
      return;
    }
    const fill = expectedFill(side, bar.c, spreadAt(idx), slippageAt(idx));
    if (fill === null) {
      fillOrderError('Giá hiện tại không hợp lệ, không thể đặt lệnh.');
      return;
    }
    if (slRaw !== null) {
      if (!isFinite(slRaw) || slRaw <= 0) {
        fillOrderError('Giá cắt lỗ (SL) không hợp lệ.');
        return;
      }
      if (side === 'buy' && slRaw >= fill) {
        fillOrderError(`Lệnh mua: SL phải thấp hơn giá khớp dự kiến (${fmtPrice(fill)} USD).`);
        return;
      }
      if (side === 'sell' && slRaw <= fill) {
        fillOrderError(`Lệnh bán: SL phải cao hơn giá khớp dự kiến (${fmtPrice(fill)} USD).`);
        return;
      }
    }
    if (tpRaw !== null) {
      if (!isFinite(tpRaw) || tpRaw <= 0) {
        fillOrderError('Giá chốt lời (TP) không hợp lệ.');
        return;
      }
      if (side === 'buy' && tpRaw <= fill) {
        fillOrderError(`Lệnh mua: TP phải cao hơn giá khớp dự kiến (${fmtPrice(fill)} USD).`);
        return;
      }
      if (side === 'sell' && tpRaw >= fill) {
        fillOrderError(`Lệnh bán: TP phải thấp hơn giá khớp dự kiến (${fmtPrice(fill)} USD).`);
        return;
      }
    }
    try {
      const pos = account.open({
        side,
        lots,
        price: bar.c,
        spread: spreadAt(idx),
        slippage: slippageAt(idx),
        sl: slRaw,
        tp: tpRaw,
        time: bar.t,
      });
      entryMarkers.set(pos.id, {
        index: idx,
        price: pos.openPrice,
        color: side === 'buy' ? '#346538' : '#a8402f',
        text: `#${pos.id} ${tradeSideLabel(side)}`,
      });
      renderAll();
    } catch (err) {
      fillOrderError(errorMessage(err));
    }
  }

  function closePosition(id) {
    if (ended) return;
    const bar = currentBar();
    if (!bar) return;
    try {
      account.close(Number(id), bar.c, {
        spread: spreadAt(idx),
        slippage: slippageAt(idx),
        time: bar.t,
        reason: 'manual',
      });
      renderAll();
    } catch (err) {
      fillOrderError(errorMessage(err));
    }
  }

  function suggestLevels() {
    const bar = currentBar();
    if (!bar) return;
    const visible = bars.slice(0, idx + 1);
    const atrSeries = atr(visible, 14);
    let atrVal = null;
    for (let i = atrSeries.length - 1; i >= 0; i--) {
      if (atrSeries[i] !== null && isFinite(atrSeries[i])) {
        atrVal = atrSeries[i];
        break;
      }
    }
    if (!atrVal || atrVal <= 0) atrVal = bar.c * 0.005;
    const slDist = 1.5 * atrVal;
    const tpDist = 3 * atrVal;
    els.sl.value = (side === 'buy' ? bar.c - slDist : bar.c + slDist).toFixed(2);
    els.tp.value = (side === 'buy' ? bar.c + tpDist : bar.c - tpDist).toFixed(2);
    clearOrderError();
    renderOrderPanel();
  }

  function sizeByRisk() {
    const bar = currentBar();
    if (!bar) return;
    const pctRisk = Number(els.risk.value);
    const slRaw = Number(els.sl.value);
    if (els.sl.value === '' || !isFinite(slRaw) || slRaw <= 0) {
      fillOrderError('Hãy nhập SL trước, rồi tính lot theo rủi ro.');
      return;
    }
    const fill = expectedFill(side, bar.c, spreadAt(idx), slippageAt(idx));
    if (fill === null) {
      fillOrderError('Giá hiện tại không hợp lệ, không tính được khối lượng.');
      return;
    }
    const dist = Math.abs(fill - slRaw);
    if (dist <= 0) {
      fillOrderError('SL quá gần giá khớp dự kiến, không tính được khối lượng.');
      return;
    }
    const lots = Math.max(0.01, Math.floor(((pctRisk / 100) * account.balance) / (dist * 100) * 100) / 100);
    els.lots.value = lots.toFixed(2);
    clearOrderError();
    renderOrderPanel();
  }

  function renderSummary() {
    const st = account.stats;
    const err = st.errors;
    const errItems = [];
    if (err.noSl) errItems.push(`Không đặt SL: <strong>${err.noSl}</strong> lệnh`);
    if (err.riskOver2) errItems.push(`Rủi ro vượt 2% số dư: <strong>${err.riskOver2}</strong> lệnh`);
    if (err.revenge) errItems.push(`Nhồi lệnh ngược hướng khi đang lỗ: <strong>${err.revenge}</strong> lệnh`);
    els.summary.innerHTML = `
      <h2>Tổng kết phiên</h2>
      <div class="stat-grid">
        <div class="stat-cell"><span>Số lệnh đã đóng</span><b>${fmtInt(st.trades)}</b></div>
        <div class="stat-cell"><span>Tỷ lệ thắng</span><b>${fmtPrice(st.winRate)}%</b></div>
        <div class="stat-cell"><span>Lãi/lỗ</span><b class="${pnlClass(st.pnl)}">${fmtMoney(st.pnl)} USD</b></div>
        <div class="stat-cell"><span>Drawdown lớn nhất</span><b>${moneyFmt.format(st.maxDrawdown)} USD (${fmtPrice(
          st.maxDrawdownPct
        )}%)</b></div>
        <div class="stat-cell"><span>Số dư cuối</span><b>${moneyFmt.format(st.balance)} USD</b></div>
      </div>
      <h3 class="desk-subhead">Lỗi kỷ luật</h3>
      ${
        errItems.length
          ? `<ul class="summary-errors">${errItems.map((t) => `<li>${t}</li>`).join('')}</ul>`
          : '<p class="badge green">Không có lỗi kỷ luật nào trong phiên này.</p>'
      }
      <p class="disclaimer">Số liệu mô phỏng phục vụ học tập, mang tính giáo dục, không phải khuyến nghị đầu tư.</p>`;
    els.summary.classList.remove('hidden');
    if (typeof config.onFinish === 'function') {
      config.onFinish(st, account, els.summary);
    }
  }

  function endSession() {
    if (ended) return;
    ended = true;
    pause();
    const bar = currentBar();
    if (bar) {
      for (const p of account.positions.slice()) {
        try {
          account.close(p.id, bar.c, {
            spread: spreadAt(idx),
            slippage: slippageAt(idx),
            time: bar.t,
            reason: 'ket_thuc',
          });
        } catch (err) {
          console.error(err);
        }
      }
    }
    setPlayingUI();
    els.orderPanel.classList.add('disabled');
    renderAll();
    renderSummary();
    if (els.summary.scrollIntoView) els.summary.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function restart() {
    pause();
    account = new PaperAccount({ balance: config.startBalance || 10000 });
    idx = revealFrom - 1;
    ended = false;
    shownEvents.clear();
    entryMarkers.clear();
    if (els.feed) els.feed.innerHTML = '';
    els.summary.classList.add('hidden');
    els.orderPanel.classList.remove('disabled');
    account.mark(bars[idx].c, spreadAt(idx));
    revealEvents(false);
    setPlayingUI();
    renderAll();
  }

  els.next.addEventListener('click', () => {
    pause();
    step();
  });
  els.play.addEventListener('click', play);
  els.pause.addEventListener('click', pause);
  els.restart.addEventListener('click', restart);
  els.end.addEventListener('click', endSession);
  els.speed.addEventListener('change', () => {
    speed = Number(els.speed.value) || speedMs;
    if (playing) scheduleNext();
  });
  els.ma.addEventListener('change', () => {
    showMA = els.ma.checked;
    renderChart();
  });
  container.querySelector('.js-side-buy').addEventListener('click', () => {
    side = 'buy';
    container.querySelector('.js-side-buy').classList.add('active');
    container.querySelector('.js-side-sell').classList.remove('active');
    renderOrderPanel();
  });
  container.querySelector('.js-side-sell').addEventListener('click', () => {
    side = 'sell';
    container.querySelector('.js-side-sell').classList.add('active');
    container.querySelector('.js-side-buy').classList.remove('active');
    renderOrderPanel();
  });
  els.submit.addEventListener('click', placeOrder);
  container.querySelector('.js-suggest').addEventListener('click', suggestLevels);
  container.querySelector('.js-sizebyrisk').addEventListener('click', sizeByRisk);
  for (const input of [els.lots, els.sl, els.tp]) {
    input.addEventListener('input', renderOrderPanel);
  }
  els.positions.addEventListener('click', (e) => {
    const btn = e.target.closest('.js-close');
    if (btn) closePosition(btn.dataset.id);
  });

  account.mark(bars[idx].c, spreadAt(idx));
  revealEvents(false);
  setPlayingUI();
  renderAll();

  return {
    el: container,
    endSession,
    destroy() {
      pause();
      chart.destroy();
      container.innerHTML = '';
    },
  };
}

const REGIME_OPTIONS = [
  { v: 'auto', label: 'Tự động (ngẫu nhiên)' },
  { v: 'trend_up', label: 'Xu hướng tăng' },
  { v: 'trend_down', label: 'Xu hướng giảm' },
  { v: 'range', label: 'Đi ngang' },
  { v: 'volatile', label: 'Biến động mạnh' },
];

const LENGTH_OPTIONS = [
  { v: 80, label: '80 nến · phiên ngắn' },
  { v: 140, label: '140 nến · phiên vừa' },
  { v: 200, label: '200 nến · phiên dài' },
];

const SOURCE_OPTIONS = [
  { v: 'sim', label: 'Mô phỏng' },
  { v: 'real', label: 'Giá thật XAU/USD (MT5)' },
];

const SIM_BADGE_TEXT = 'Dữ liệu mô phỏng — mang tính giáo dục, không phải khuyến nghị đầu tư';
const REAL_BADGE_TEXT = 'Giá thật XAU/USD (MT5) — mang tính giáo dục, không phải khuyến nghị đầu tư';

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
  return `${formatDateTime(period.from)} → ${formatDateTime(period.to)} (MT5)`;
}

const SETTINGS_KEY = 'demo.cauhinh';

export async function render(root) {
  const saved = load(SETTINGS_KEY, {}) || {};
  const tf = TIMEFRAMES.some((o) => o.v === saved.timeframe) ? saved.timeframe : 'H1';
  const regime = REGIME_OPTIONS.some((o) => o.v === saved.regime) ? saved.regime : 'auto';
  const barsCount = LENGTH_OPTIONS.some((o) => o.v === saved.bars) ? saved.bars : 140;
  const seedVal = Number.isFinite(Number(saved.seed)) ? Number(saved.seed) : Math.floor(Math.random() * 2147483648);
  const sourceVal = SOURCE_OPTIONS.some((o) => o.v === saved.source) ? saved.source : 'sim';

  root.innerHTML = `
    <div class="stack">
      <div>
        <h1 class="page-title">Demo huấn luyện</h1>
        <p class="muted">Giao dịch giấy trên biểu đồ phát lại từng nến: đặt lệnh với SL/TP,
        và xem tổng kết kỷ luật sau mỗi phiên. 1 lot XAU/USD = 100 oz, đòn bẩy 1:100.</p>
        <p><span class="badge gold js-data-badge">${SIM_BADGE_TEXT}</span></p>
      </div>

      <section class="panel ds-guide">
        <h2>Bắt đầu thế nào?</h2>
        <ol>
          <li>Chọn <strong>khung thời gian</strong>, <strong>chế độ thị trường</strong> và độ dài phiên, rồi bấm <strong>Bắt đầu phiên demo</strong>.</li>
          <li>Phát lại giá bằng <strong>Tới 1 nến</strong> hoặc <strong>Tự chạy</strong>; đặt lệnh Mua/Bán kèm khối lượng, SL, TP (nút <strong>SL/TP theo ATR</strong> gợi ý sẵn).</li>
          <li>Theo dõi <strong>Tài khoản ảo</strong> ở cột phải; đóng lệnh tay hoặc để SL/TP tự khớp theo biên nến (gap qua SL thì khớp ở giá mở cửa).</li>
          <li>Bấm <strong>Kết thúc phiên</strong> để xem tổng kết lãi/lỗ, drawdown và lỗi kỷ luật.</li>
        </ol>
      </section>

      <section class="panel desk-setup">
        <h2>Thiết lập phiên</h2>
        <div class="form-row">
          <div class="field">
            <label for="demo-tf">Khung thời gian</label>
            <select id="demo-tf" class="js-tf">
              ${TIMEFRAMES.map((o) => `<option value="${o.v}"${o.v === tf ? ' selected' : ''}>${o.label}</option>`).join('')}
            </select>
          </div>
          <div class="field">
            <label for="demo-regime">Chế độ thị trường</label>
            <select id="demo-regime" class="js-regime">
              ${REGIME_OPTIONS.map((o) => `<option value="${o.v}"${o.v === regime ? ' selected' : ''}>${o.label}</option>`).join('')}
            </select>
          </div>
          <div class="field">
            <label for="demo-source">Dữ liệu</label>
            <select id="demo-source" class="js-source">
              ${SOURCE_OPTIONS.map((o) => `<option value="${o.v}"${o.v === sourceVal ? ' selected' : ''}>${o.label}</option>`).join('')}
            </select>
          </div>
          <div class="field">
            <label for="demo-bars">Độ dài phiên</label>
            <select id="demo-bars" class="js-bars">
              ${LENGTH_OPTIONS.map((o) => `<option value="${o.v}"${o.v === barsCount ? ' selected' : ''}>${o.label}</option>`).join('')}
            </select>
          </div>
          <div class="field">
            <label for="demo-seed">Seed (lặp lại cùng diễn biến)</label>
            <input id="demo-seed" class="js-seed" type="number" min="0" max="2147483647" step="1" value="${seedVal}">
          </div>
        </div>
        <div class="order-actions">
          <button type="button" class="btn js-random">Ngẫu nhiên seed</button>
          <button type="button" class="btn gold js-start">Bắt đầu phiên demo</button>
        </div>
        <p class="muted small js-source-notice" hidden></p>
        <p class="form-error js-setup-error" hidden></p>
      </section>

      <div class="js-workspace"></div>
    </div>`;

  const workspace = root.querySelector('.js-workspace');
  const seedInput = root.querySelector('.js-seed');
  const setupError = root.querySelector('.js-setup-error');
  const startBtn = root.querySelector('.js-start');
  const regimeSelect = root.querySelector('.js-regime');
  let session = null;

  function syncRegimeField() {
    const isReal = root.querySelector('.js-source').value === 'real';
    regimeSelect.disabled = isReal;
    regimeSelect.classList.toggle('disabled', isReal);
  }

  updateDataBadge(sourceVal !== 'real');
  syncRegimeField();

  function randomSeed() {
    seedInput.value = Math.floor(Math.random() * 2147483648);
    clearSetupError();
  }

  function showSetupError(msg) {
    setupError.hidden = false;
    setupError.textContent = msg;
  }

  function clearSetupError() {
    setupError.hidden = true;
    setupError.textContent = '';
  }

  function updateDataBadge(simulated) {
    const badge = root.querySelector('.js-data-badge');
    if (!badge) return;
    badge.className = simulated ? 'badge gold js-data-badge' : 'badge green js-data-badge';
    badge.textContent = simulated ? SIM_BADGE_TEXT : REAL_BADGE_TEXT;
  }

  function showSourceNotice(notice) {
    const el = root.querySelector('.js-source-notice');
    if (!el) return;
    if (notice) {
      el.hidden = false;
      el.textContent = notice;
    } else {
      el.hidden = true;
      el.textContent = '';
    }
  }

  function persistSettings() {
    save(SETTINGS_KEY, {
      timeframe: root.querySelector('.js-tf').value,
      regime: root.querySelector('.js-regime').value,
      source: root.querySelector('.js-source').value,
      bars: Number(root.querySelector('.js-bars').value),
      seed: Number(seedInput.value) || 0,
    });
  }

  async function startSession() {
    clearSetupError();
    let seed = Math.floor(Number(seedInput.value));
    if (!Number.isFinite(seed) || seed < 0) {
      showSetupError('Seed phải là số nguyên từ 0 tới 2147483647.');
      return;
    }
    if (seed > 2147483647) seed = 2147483647;
    seedInput.value = seed;
    const source = root.querySelector('.js-source').value;
    const params = {
      timeframe: root.querySelector('.js-tf').value,
      regime: root.querySelector('.js-regime').value,
      bars: Number(root.querySelector('.js-bars').value),
      seed,
      source,
      window: source === 'real' ? 'random' : undefined,
    };
    persistSettings();
    startBtn.disabled = true;
    startBtn.textContent = 'Đang tải dữ liệu…';
    if (session) {
      session.destroy();
      session = null;
    }
    workspace.innerHTML = '<div class="page-loading">Đang tải dữ liệu nến…</div>';
    try {
      const data = await api.getHistory(params);
      const bars = Array.isArray(data && data.bars) ? data.bars : [];
      if (!bars.length) {
        workspace.innerHTML = `
          <section class="panel center">
            <h2>Chưa có dữ liệu</h2>
            <p class="muted">Máy chủ không trả về nến nào cho thiết lập này. Hãy thử seed hoặc khung khác.</p>
          </section>`;
        return;
      }
      updateDataBadge(Boolean(data.simulated));
      showSourceNotice(data.simulated && source === 'real' ? data.notice || '' : '');
      const periodText = data.simulated ? '' : periodLabel(data.period);
      const n = bars.length;
      const sourceText = data.simulated
        ? REGIME_OPTIONS.find((o) => o.v === params.regime)?.label || params.regime
        : 'Giá thật XAU/USD (MT5)';
      workspace.innerHTML = '';
      session = createReplaySession(workspace, {
        bars,
        spread: new Array(n).fill(0.35),
        slippage: new Array(n).fill(0.05),
        revealFrom: Math.min(24, n),
        startBalance: 10000,
        timeframe: params.timeframe,
        events: [],
        speedMs: 800,
        periodText,
        onFinish(st, account, summaryEl) {
          const box = document.createElement('div');
          box.className = 'order-actions';
          box.style.marginTop = '10px';
          box.innerHTML = `
            <p class="muted small" style="margin:0 12px 0 0">Phiên: ${escapeHtml(params.timeframe)} · ${escapeHtml(
              sourceText
            )} · seed ${params.seed} · ${n} nến</p>
            <button type="button" class="btn js-again">Chạy phiên khác</button>`;
          summaryEl.appendChild(box);
          box.querySelector('.js-again').addEventListener('click', () => {
            root.querySelector('.desk-setup').scrollIntoView({ behavior: 'smooth', block: 'start' });
            startBtn.focus();
          });
        },
      });
    } catch (err) {
      console.error(err);
      workspace.innerHTML = `
        <section class="panel error-panel">
          <h2>Không tải được dữ liệu</h2>
          <p class="muted">${escapeHtml(errorMessage(err))}</p>
          <button type="button" class="btn js-retry">Thử lại</button>
        </section>`;
      workspace.querySelector('.js-retry').addEventListener('click', startSession);
    } finally {
      startBtn.disabled = false;
      startBtn.textContent = 'Bắt đầu phiên demo';
    }
  }

  root.querySelector('.js-random').addEventListener('click', randomSeed);
  root.querySelector('.js-source').addEventListener('change', syncRegimeField);
  startBtn.addEventListener('click', startSession);

  fetchMarketSources().then((sources) => {
    const available = sources && sources.real_available ? sources.real_available : null;
    if (available && Object.values(available).some(Boolean)) return;
    const select = root.querySelector('.js-source');
    const realOption = select.querySelector('option[value="real"]');
    if (realOption) realOption.remove();
    if (select.value === 'real') {
      select.value = 'sim';
      persistSettings();
      syncRegimeField();
      updateDataBadge(true);
    }
  });

  return function cleanup() {
    if (session) {
      session.destroy();
      session = null;
    }
  };
}

