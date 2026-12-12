import { api, errorMessage, formatVNDateTime, formatVNDateTimeFull } from '../api.js';
import { load, save } from '../storage.js';
import { CandleChart } from '../chart.js';
import { atr, sma } from '../indicators.js';
import { PaperAccount } from '../sim-engine.js';
import { createEventFeed, toFeedItems } from '../event-feed.js';
import { renderExplain } from '../explain-panel.js';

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

export const TF_SECONDS = { M15: 900, H1: 3600, H4: 14400, D1: 86400 };

export const SPEED_OPTIONS = [
  { v: 1400, label: 'Tốc độ chậm' },
  { v: 800, label: 'Tốc độ thường' },
  { v: 400, label: 'Tốc độ nhanh' },
  { v: 150, label: 'Tốc độ rất nhanh' },
];

const REASON_LABELS = {
  sl: 'Chạm SL',
  tp: 'Chạm TP',
  manual: 'Đóng tay',
  stopout: 'Stop out',
  end: 'Kết thúc phiên',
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
 * Trả về { el, destroy, endSession, verdicts }.
 */
export function createReplaySession(container, config) {
  const bars = Array.isArray(config.bars) ? config.bars : [];
  const spreadArr = Array.isArray(config.spread) ? config.spread : [];
  const slippageArr = Array.isArray(config.slippage) ? config.slippage : [];
  const feedItems = toFeedItems(config.events, bars);
  const revealFrom = Math.max(1, Math.min(Number(config.revealFrom) || 1, bars.length));
  const timeframe = config.timeframe || 'H1';
  const tfSeconds = TF_SECONDS[timeframe] || 3600;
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
  let focusMarker = null;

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
        <section class="panel desk-events-panel">
          <h2>Dòng sự kiện</h2>
          <p class="muted small">Lịch kinh tế hiện trước 24 nến kèm kỳ trước; số thực tế chỉ hiện khi nến chứa tin đã
          đóng. Trang không có mức dự báo đồng thuận của thị trường nên chỉ ghi số thực tế và kỳ trước.
          Tin bất ngờ chỉ hiện khi phát lại tới nến của nó. Giờ theo giờ Việt Nam (UTC+7).</p>
          <div class="js-feed"></div>
        </section>
        <section class="panel desk-explain-panel js-explain-panel hidden">
          <h2>Vì sao lệnh này như vậy?</h2>
          <p class="muted small">Sau mỗi lệnh đóng, máy đọc lại nến thật và kho tin quanh lệnh của bạn rồi giải thích.
          Tài khoản vẫn là tài khoản ảo.</p>
          <div class="js-explain-body"></div>
        </section>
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
    explainPanel: container.querySelector('.js-explain-panel'),
    explainBody: container.querySelector('.js-explain-body'),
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

  const feed = createEventFeed(els.feed);
  feed.setEvents(feedItems);

  let side = 'buy';
  const entryMarkers = new Map();
  const verdicts = new Map();
  let lastExplainedId = null;
  let viewingTrade = null;
  let explainSeq = 0;

  function spreadAt(i) {
    const fromConfig = Math.max(0, Number(spreadArr[i]) || 0);
    if (fromConfig > 0 || !bars[i] || !isFinite(Number(bars[i].s))) return fromConfig;
    return Math.max(0, Number(bars[i].s));
  }

  function slippageAt(i) {
    return Math.max(0, Number(slippageArr[i]) || 0);
  }

  function currentBar() {
    return bars[idx] || null;
  }

  function eventBarIndex(t) {
    const v = Number(t);
    if (!bars.length || !isFinite(v)) return -1;
    const i = Math.round((v - Number(bars[0].t)) / tfSeconds);
    return i >= 0 && i < bars.length ? i : -1;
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
    for (const ev of feedItems) {
      const i = eventBarIndex(ev.t);
      if (i >= 0 && i <= idx && bars[i]) {
        markers.push({
          index: i,
          price: bars[i].h,
          text: shortEventText(ev.title),
          color: ev.kind === 'calendar' ? '#b8860b' : '#a8402f',
        });
      }
    }
    if (focusMarker) markers.push(focusMarker);
    for (const p of account.positions) {
      const m = entryMarkers.get(p.id);
      if (m) markers.push(m);
    }
    return markers.slice(-60);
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

  function focusKeyBar(barT) {
    const i = eventBarIndex(barT);
    if (i < 0 || !bars[i]) return;
    focusMarker = { index: i, price: bars[i].h, text: 'Nến then chốt', color: '#a8402f' };
    renderChart();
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
            <thead><tr><th>#</th><th>Phía</th><th class="num">Lot</th><th class="num">Mở</th><th class="num">Đóng</th><th class="num">Lãi/lỗ</th><th>Lý do</th><th></th></tr></thead>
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
                <td><button type="button" class="btn small js-why" data-id="${t.id}">Vì sao?</button></td>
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
    feed.advance(bar.t, tfSeconds);
    renderAll();
    handleNewClosures();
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
      handleNewClosures();
    } catch (err) {
      fillOrderError(errorMessage(err));
    }
  }

  // ---- Ô giải thích lệnh ----

  /* now cho /api/explain: epoch giây của nến hiện tại khi phiên còn chạy —
     máy chủ sẽ giấu diễn biến giá của tin chưa kết thúc; phiên đã kết thúc thì
     bỏ trống để hiện đầy đủ. */
  function explainNow() {
    if (ended) return null;
    const bar = currentBar();
    const t = Number(bar && bar.t);
    return Number.isFinite(t) ? t : null;
  }

  async function explainTrade(trade, auto) {
    if (!trade) return;
    const seq = ++explainSeq;
    viewingTrade = trade;
    els.explainPanel.classList.remove('hidden');
    const data = await renderExplain(els.explainBody, trade, timeframe, {
      onShowBar: focusKeyBar,
      isCancelled: () => seq !== explainSeq,
      now: explainNow(),
    });
    if (seq !== explainSeq || !data) return;
    if (data && data.verdict && data.verdict.code) {
      verdicts.set(trade.id, data.verdict.code);
      updateVerdictCounts();
    }
    if (auto && els.explainPanel.scrollIntoView) {
      els.explainPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  /* Trả về true nếu vừa tự động giải thích một lệnh mới đóng. */
  function handleNewClosures() {
    const closed = account.closedTrades;
    if (!closed.length) return false;
    const last = closed[closed.length - 1];
    if (last.id !== lastExplainedId) {
      lastExplainedId = last.id;
      explainTrade(last, true);
      return true;
    }
    return false;
  }

  function verdictCountBlock() {
    const losses = account.closedTrades.filter((t) => t.pnl < 0);
    const counts = { avoidable: 0, market: 0, normal: 0 };
    let known = 0;
    for (const t of losses) {
      const code = verdicts.get(t.id);
      if (code === 'avoidable' || code === 'market' || code === 'normal') {
        counts[code] += 1;
        known += 1;
      }
    }
    if (!losses.length) return '<p class="muted small">Không có lệnh thua nào trong phiên này.</p>';
    const items = [
      `Có thể tránh: <strong>${counts.avoidable}</strong>`,
      `Do thị trường: <strong>${counts.market}</strong>`,
      `Bình thường: <strong>${counts.normal}</strong>`,
    ];
    const pending = losses.length - known;
    const pendingNote =
      pending > 0
        ? `<span class="muted small">— còn ${pending} lệnh thua chưa xem giải thích (bấm “Vì sao?” ở dòng lệnh).</span>`
        : '';
    return `<p class="small">Trong <strong>${losses.length}</strong> lệnh thua: ${items.join(' · ')} ${pendingNote}</p>`;
  }

  function updateVerdictCounts() {
    const block = els.summary.querySelector('.js-verdict-counts');
    if (block) block.innerHTML = verdictCountBlock();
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
      <h3 class="desk-subhead">Lệnh thua thuộc loại nào</h3>
      <div class="js-verdict-counts">${verdictCountBlock()}</div>
      <h3 class="desk-subhead">Lỗi kỷ luật</h3>
      ${
        errItems.length
          ? `<ul class="summary-errors">${errItems.map((t) => `<li>${t}</li>`).join('')}</ul>`
          : '<p class="badge green">Không có lỗi kỷ luật nào trong phiên này.</p>'
      }
      <p class="disclaimer">Giá là dữ liệu thật XAU/USD phát lại từng nến; tài khoản và lệnh đều là tài khoản ảo,
      phục vụ học tập — không phải khuyến nghị đầu tư.</p>`;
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
            reason: 'end',
          });
        } catch (err) {
          console.error(err);
        }
      }
    }
    setPlayingUI();
    els.orderPanel.classList.add('disabled');
    renderAll();
    const justExplained = handleNewClosures();
    /* Phiên vừa kết thúc: vẽ lại ô giải thích của lệnh đang xem mà không có
       `now` để mở phần diễn biến và ý kiến chuyên gia của tin. */
    if (!justExplained && viewingTrade) explainTrade(viewingTrade, false);
    renderSummary();
    if (els.summary.scrollIntoView) els.summary.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function restart() {
    pause();
    account = new PaperAccount({ balance: config.startBalance || 10000 });
    idx = revealFrom - 1;
    ended = false;
    entryMarkers.clear();
    verdicts.clear();
    lastExplainedId = null;
    viewingTrade = null;
    explainSeq += 1;
    focusMarker = null;
    els.explainPanel.classList.add('hidden');
    els.explainBody.innerHTML = '';
    els.summary.classList.add('hidden');
    els.orderPanel.classList.remove('disabled');
    account.mark(bars[idx].c, spreadAt(idx));
    feed.advance(bars[idx].t, tfSeconds);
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
  els.closed.addEventListener('click', (e) => {
    const btn = e.target.closest('.js-why');
    if (!btn) return;
    const trade = account.closedTrades.find((t) => String(t.id) === String(btn.dataset.id));
    if (trade) explainTrade(trade, true);
  });

  account.mark(bars[idx].c, spreadAt(idx));
  feed.advance(bars[idx].t, tfSeconds);
  setPlayingUI();
  renderAll();

  return {
    el: container,
    endSession,
    verdicts,
    destroy() {
      pause();
      chart.destroy();
      container.innerHTML = '';
    },
  };
}

const LENGTH_OPTIONS = [
  { v: 80, label: '80 nến · phiên ngắn' },
  { v: 140, label: '140 nến · phiên vừa' },
  { v: 200, label: '200 nến · phiên dài' },
];

const FIRST_YEAR = 2013;
const LAST_YEAR = 2026;
const M15_FIRST_YEAR = 2022;

function yearOptions(timeframe) {
  const first = timeframe === 'M15' ? M15_FIRST_YEAR : FIRST_YEAR;
  const years = [];
  for (let y = LAST_YEAR; y >= first; y--) years.push(y);
  return years;
}

function periodLabel(period) {
  if (!period || !period.from || !period.to) return '';
  return `${formatVNDateTime(period.from)} → ${formatVNDateTime(period.to)} (giờ Việt Nam)`;
}

const SETTINGS_KEY = 'demo.cauhinh';

export async function render(root) {
  const saved = load(SETTINGS_KEY, {}) || {};
  const tf = TIMEFRAMES.some((o) => o.v === saved.timeframe) ? saved.timeframe : 'H1';
  const barsCount = LENGTH_OPTIONS.some((o) => o.v === saved.bars) ? saved.bars : 140;
  const seedVal = Number.isFinite(Number(saved.seed)) ? Number(saved.seed) : Math.floor(Math.random() * 2147483648);
  const savedYear = Number(saved.year);
  const years = yearOptions(tf);
  const yearVal = years.includes(savedYear) ? String(savedYear) : '';

  root.innerHTML = `
    <div class="stack">
      <div>
        <h1 class="page-title">Demo huấn luyện</h1>
        <p class="muted">Giao dịch giấy trên biểu đồ phát lại từng nến giá thật XAU/USD: đặt lệnh với SL/TP,
        và xem tổng kết kỷ luật sau mỗi phiên. 1 lot XAU/USD = 100 oz, đòn bẩy 1:100.</p>
        <p><span class="badge green">Giá thật XAU/USD</span>
        <span class="muted small js-status-line">Đang tải khoảng dữ liệu…</span></p>
      </div>

      <section class="panel ds-guide">
        <h2>Bắt đầu thế nào?</h2>
        <ol>
          <li>Chọn <strong>khung thời gian</strong>, <strong>năm dữ liệu</strong> (hoặc ngẫu nhiên) và độ dài phiên, rồi bấm <strong>Bắt đầu phiên demo</strong>.</li>
          <li>Phát lại giá bằng <strong>Tới 1 nến</strong> hoặc <strong>Tự chạy</strong>; đặt lệnh Mua/Bán kèm khối lượng, SL, TP (nút <strong>SL/TP theo ATR</strong> gợi ý sẵn).</li>
          <li>Theo dõi <strong>Tài khoản ảo</strong> ở cột phải; dòng sự kiện hiện lịch kinh tế trước 24 nến kèm kỳ trước.</li>
          <li>Mỗi lệnh đóng sẽ có ô <strong>Vì sao lệnh này như vậy?</strong> dựa trên nến và tin thật; đóng tay hoặc để SL/TP tự khớp (gap qua SL thì khớp ở giá mở nến).</li>
          <li>Bấm <strong>Kết thúc phiên</strong> để xem tổng kết lãi/lỗ, drawdown, lỗi kỷ luật và phân loại lệnh thua.</li>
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
            <label for="demo-year">Năm dữ liệu</label>
            <select id="demo-year" class="js-year">
              <option value=""${yearVal === '' ? ' selected' : ''}>Ngẫu nhiên</option>
              ${years.map((y) => `<option value="${y}"${String(y) === yearVal ? ' selected' : ''}>${y}</option>`).join('')}
            </select>
          </div>
          <div class="field">
            <label for="demo-bars">Độ dài phiên</label>
            <select id="demo-bars" class="js-bars">
              ${LENGTH_OPTIONS.map((o) => `<option value="${o.v}"${o.v === barsCount ? ' selected' : ''}>${o.label}</option>`).join('')}
            </select>
          </div>
          <div class="field">
            <label for="demo-seed">Seed (lặp lại cùng đoạn giá)</label>
            <input id="demo-seed" class="js-seed" type="number" min="0" max="2147483647" step="1" value="${seedVal}">
          </div>
        </div>
        <div class="order-actions">
          <button type="button" class="btn js-random">Ngẫu nhiên seed</button>
          <button type="button" class="btn gold js-start">Bắt đầu phiên demo</button>
        </div>
        <p class="form-error js-setup-error" hidden></p>
      </section>

      <div class="js-workspace"></div>
    </div>`;

  const workspace = root.querySelector('.js-workspace');
  const seedInput = root.querySelector('.js-seed');
  const setupError = root.querySelector('.js-setup-error');
  const startBtn = root.querySelector('.js-start');
  const tfSelect = root.querySelector('.js-tf');
  const yearSelect = root.querySelector('.js-year');
  const statusLine = root.querySelector('.js-status-line');
  let session = null;
  let statusData = null;

  function updateStatusLine() {
    if (!statusLine) return;
    if (!statusData) {
      statusLine.textContent = 'Đang tải khoảng dữ liệu…';
      return;
    }
    const range = statusData.ranges && statusData.ranges[tfSelect.value];
    const meta = statusData.meta || {};
    const bits = [];
    if (range && range.from && range.to) {
      bits.push(`${formatVNDateTime(range.from)} → ${formatVNDateTime(range.to)}`);
    }
    if (Number.isFinite(Number(meta.price_to))) {
      bits.push(`cập nhật tới ${formatVNDateTimeFull(Number(meta.price_to))}`);
    }
    statusLine.textContent = bits.length
      ? `Khung ${tfSelect.value}: ${bits.join(' · ')}`
      : 'Máy chủ chưa có dữ liệu giá thật cho khung này.';
  }

  api
    .getStatus()
    .then((data) => {
      statusData = data && typeof data === 'object' ? data : {};
      updateStatusLine();
    })
    .catch((err) => {
      console.error(err);
      statusData = {};
      updateStatusLine();
    });

  function syncYearOptions() {
    const years2 = yearOptions(tfSelect.value);
    const current = yearSelect.value;
    yearSelect.innerHTML =
      `<option value="">Ngẫu nhiên</option>` +
      years2.map((y) => `<option value="${y}">${y}</option>`).join('');
    if (years2.includes(Number(current))) yearSelect.value = current;
  }

  tfSelect.addEventListener('change', () => {
    syncYearOptions();
    updateStatusLine();
  });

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

  function persistSettings() {
    save(SETTINGS_KEY, {
      timeframe: tfSelect.value,
      year: yearSelect.value === '' ? null : Number(yearSelect.value),
      bars: Number(root.querySelector('.js-bars').value),
      seed: Number(seedInput.value) || 0,
    });
  }

  async function fetchEvents(timeframe, bars) {
    const tfSec = TF_SECONDS[timeframe] || 3600;
    const lastT = Number(bars[bars.length - 1].t);
    const firstT = Number(bars[0].t);
    const maxSpan = 60 * 86400;
    let from = firstT;
    let to = lastT + tfSec - 1;
    if (to - from > maxSpan) from = to - maxSpan;
    try {
      const ctx = await api.getContext({ timeframe, from, to });
      const events = [];
      for (const cal of Array.isArray(ctx && ctx.calendar) ? ctx.calendar : []) {
        events.push({ ...cal, kind: 'calendar' });
      }
      for (const n of Array.isArray(ctx && ctx.news) ? ctx.news : []) {
        const t = Number(n.t) || Math.round(new Date(n.from).getTime() / 1000);
        // reveal (ISO lúc tin ra) và flash (câu trung tính) để event-feed hiện
        // tin từ nến đầu tiên có giờ mở >= reveal và không lộ diễn biến giá.
        events.push({
          t,
          kind: 'news',
          reveal: n.reveal,
          flash: n.flash,
          title: n.title,
          url: Array.isArray(n.sources) ? n.sources[0] : null,
        });
      }
      return events;
    } catch (err) {
      console.error('Không tải được bối cảnh sự kiện', err);
      return [];
    }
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
    const timeframe = tfSelect.value;
    const yearNum = Number(yearSelect.value);
    const params = {
      timeframe,
      bars: Number(root.querySelector('.js-bars').value),
      seed,
      window: 'random',
      year: Number.isFinite(yearNum) && yearSelect.value !== '' ? yearNum : undefined,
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
            <p class="muted">Máy chủ không trả về nến nào cho thiết lập này. Hãy thử năm hoặc khung khác.</p>
          </section>`;
        return;
      }
      const events = await fetchEvents(timeframe, bars);
      const n = bars.length;
      const periodText = periodLabel(data.period);
      workspace.innerHTML = '';
      session = createReplaySession(workspace, {
        bars,
        revealFrom: Math.min(24, n),
        startBalance: 10000,
        timeframe,
        events,
        speedMs: 800,
        periodText,
        onFinish(st, account, summaryEl) {
          const box = document.createElement('div');
          box.className = 'order-actions';
          box.style.marginTop = '10px';
          box.innerHTML = `
            <p class="muted small" style="margin:0 12px 0 0">Phiên: ${escapeHtml(timeframe)} · Giá thật XAU/USD · ${
              periodText ? escapeHtml(periodText) : ''
            } · seed ${params.seed} · ${n} nến</p>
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
  startBtn.addEventListener('click', startSession);
  updateStatusLine();

  return function cleanup() {
    if (session) {
      session.destroy();
      session = null;
    }
  };
}
