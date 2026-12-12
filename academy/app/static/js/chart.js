const UP_COLOR = '#346538';
const DOWN_COLOR = '#a8402f';
const GRID_COLOR = 'rgba(36, 38, 36, 0.07)';
const AXIS_COLOR = '#8a8d86';
const INK_COLOR = '#242624';
const CROSS_COLOR = 'rgba(36, 38, 36, 0.45)';
const PAPER_COLOR = '#ffffff';

const PAD_X = 8;
const AXIS_W_DESKTOP = 62;
const AXIS_W_MOBILE = 48;
const TIME_H = 24;
const PANE_H = 72;
const PANE_GAP = 10;

const priceFmt2 = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const priceFmt0 = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 });

function fmtPrice(v) {
  return priceFmt2.format(v);
}

function fmtNum(v, decimals) {
  if (decimals === 0) return priceFmt0.format(v);
  return new Intl.NumberFormat('vi-VN', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(v);
}

function pad2(n) {
  return String(n).padStart(2, '0');
}

function toNum(v) {
  return v === null || v === undefined ? NaN : Number(v);
}

function fmtTime(t) {
  const d = new Date(t * 1000);
  if (isNaN(d.getTime())) return '';
  return `${pad2(d.getDate())}/${pad2(d.getMonth() + 1)} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
}

function niceStep(span, count) {
  const raw = span / Math.max(1, count);
  if (!(raw > 0)) return span || 1;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const norm = raw / mag;
  const mult = norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10;
  return mult * mag;
}

function decimalsFor(span) {
  if (span >= 20) return 0;
  if (span >= 2) return 1;
  return 2;
}

export class CandleChart {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.bars = [];
    this.overlays = [];
    this.panes = [];
    this.lines = [];
    this.markers = [];
    this.hover = null;
    this._raf = 0;
    this._cssW = 0;
    this._cssH = 0;

    this._onMove = (e) => this._pointer(e);
    this._onLeave = () => {
      if (this.hover) {
        this.hover = null;
        this.schedule();
      }
    };
    canvas.addEventListener('mousemove', this._onMove);
    canvas.addEventListener('mouseleave', this._onLeave);
    canvas.addEventListener('touchstart', this._onMove, { passive: true });
    canvas.addEventListener('touchmove', this._onMove, { passive: true });
    canvas.addEventListener('touchend', this._onLeave, { passive: true });
    canvas.addEventListener('touchcancel', this._onLeave, { passive: true });

    this._onWinResize = () => this._resize();
    window.addEventListener('resize', this._onWinResize);
    if (typeof ResizeObserver !== 'undefined') {
      this._ro = new ResizeObserver(() => this._resize());
      this._ro.observe(canvas.parentElement || canvas);
    }
    this._resize();
  }

  setBars(bars) {
    this.bars = Array.isArray(bars) ? bars.slice() : [];
    this.schedule();
  }

  setOverlays(overlays) {
    this.overlays = Array.isArray(overlays) ? overlays.slice() : [];
    this.schedule();
  }

  setPanes(panes) {
    this.panes = Array.isArray(panes) ? panes.slice() : [];
    this.schedule();
  }

  setLines(lines) {
    this.lines = Array.isArray(lines) ? lines.slice() : [];
    this.schedule();
  }

  setMarkers(markers) {
    this.markers = Array.isArray(markers) ? markers.slice() : [];
    this.schedule();
  }

  destroy() {
    if (this._raf) {
      cancelAnimationFrame(this._raf);
      this._raf = 0;
    }
    this.canvas.removeEventListener('mousemove', this._onMove);
    this.canvas.removeEventListener('mouseleave', this._onLeave);
    this.canvas.removeEventListener('touchstart', this._onMove);
    this.canvas.removeEventListener('touchmove', this._onMove);
    this.canvas.removeEventListener('touchend', this._onLeave);
    this.canvas.removeEventListener('touchcancel', this._onLeave);
    window.removeEventListener('resize', this._onWinResize);
    if (this._ro) {
      this._ro.disconnect();
      this._ro = null;
    }
  }

  schedule() {
    if (this._raf) return;
    this._raf = requestAnimationFrame(() => {
      this._raf = 0;
      this.render();
    });
  }

  _resize() {
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    if (w <= 0 || h <= 0) return;
    const dpr = window.devicePixelRatio || 1;
    const bw = Math.round(w * dpr);
    const bh = Math.round(h * dpr);
    if (this.canvas.width !== bw) this.canvas.width = bw;
    if (this.canvas.height !== bh) this.canvas.height = bh;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this._cssW = w;
    this._cssH = h;
    this.schedule();
  }

  _layout() {
    const w = this._cssW;
    const h = this._cssH;
    const axisW = w >= 520 ? AXIS_W_DESKTOP : AXIS_W_MOBILE;
    const plotLeft = PAD_X;
    const plotRight = Math.max(plotLeft + 40, w - axisW);
    const plotW = plotRight - plotLeft;
    const paneCount = this.panes.length;
    const mainTop = 8;
    const mainBottom = Math.max(mainTop + 60, h - TIME_H - paneCount * (PANE_H + PANE_GAP));
    const mainH = mainBottom - mainTop;
    const paneRects = this.panes.map((pane, i) => {
      const top = mainBottom + PANE_GAP + i * (PANE_H + PANE_GAP);
      return { pane, top, bottom: top + PANE_H, height: PANE_H };
    });
    return { w, h, axisW, plotLeft, plotRight, plotW, mainTop, mainBottom, mainH, paneRects, n: this.bars.length };
  }

  _mainRange() {
    let min = Infinity;
    let max = -Infinity;
    for (const b of this.bars) {
      if (b.l < min) min = b.l;
      if (b.h > max) max = b.h;
    }
    for (const ov of this.overlays) {
      const vals = ov && ov.values;
      if (!Array.isArray(vals)) continue;
      for (const v of vals) {
        const x = toNum(v);
        if (isFinite(x)) {
          if (x < min) min = x;
          if (x > max) max = x;
        }
      }
    }
    for (const ln of this.lines) {
      const x = toNum(ln && ln.price);
      if (isFinite(x)) {
        if (x < min) min = x;
        if (x > max) max = x;
      }
    }
    for (const mk of this.markers) {
      const x = toNum(mk && mk.price);
      if (isFinite(x)) {
        if (x < min) min = x;
        if (x > max) max = x;
      }
    }
    if (!isFinite(min) || !isFinite(max)) return null;
    if (max === min) {
      max += 1;
      min -= 1;
    }
    const padY = (max - min) * 0.06;
    return { min: min - padY, max: max + padY };
  }

  _xAt(L, i) {
    return L.plotLeft + (i + 0.5) * (L.plotW / Math.max(1, L.n));
  }

  render() {
    if (!this._cssW || !this._cssH) return;
    const ctx = this.ctx;
    const L = this._layout();
    ctx.clearRect(0, 0, L.w, L.h);
    ctx.fillStyle = PAPER_COLOR;
    ctx.fillRect(0, 0, L.w, L.h);
    if (!this.bars.length) {
      this._drawEmpty(L);
      return;
    }
    const range = this._mainRange();
    if (!range) {
      this._drawEmpty(L);
      return;
    }
    const yMain = (p) => L.mainBottom - ((p - range.min) / (range.max - range.min)) * L.mainH;
    this._drawMainGrid(L, range, yMain);
    this._drawCandles(L, yMain);
    this._drawOverlays(L, yMain);
    this._drawLines(L, yMain);
    this._drawPanes(L);
    this._drawTimeAxis(L);
    this._drawMarkers(L, yMain);
    this._drawCrosshair(L, range, yMain);
  }

  _drawEmpty(L) {
    const ctx = this.ctx;
    ctx.fillStyle = AXIS_COLOR;
    ctx.font = '13px ' + getComputedStyle(document.body).fontFamily;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('Chưa có dữ liệu', L.w / 2, L.h / 2);
    ctx.textAlign = 'start';
    ctx.textBaseline = 'alphabetic';
  }

  _ticksFor(range, height) {
    let count = Math.max(2, Math.min(7, Math.floor(height / 55)));
    let step = niceStep(range.max - range.min, count);
    let k0 = Math.ceil(range.min / step);
    let k1 = Math.floor(range.max / step);
    let guard = 0;
    while (k1 - k0 > 30 && guard++ < 20) {
      step *= 2;
      k0 = Math.ceil(range.min / step);
      k1 = Math.floor(range.max / step);
    }
    const decimals = step >= 1 ? 0 : step >= 0.1 ? 1 : 2;
    const ticks = [];
    for (let k = k0; k <= k1; k++) ticks.push({ v: k * step, label: fmtNum(k * step, decimals) });
    return ticks;
  }

  _drawMainGrid(L, range, yMain) {
    const ctx = this.ctx;
    ctx.save();
    ctx.beginPath();
    ctx.rect(L.plotLeft, L.mainTop, L.plotW, L.mainH);
    ctx.clip();
    ctx.strokeStyle = GRID_COLOR;
    ctx.lineWidth = 1;
    for (const t of this._ticksFor(range, L.mainH)) {
      const y = Math.round(yMain(t.v)) + 0.5;
      ctx.beginPath();
      ctx.moveTo(L.plotLeft, y);
      ctx.lineTo(L.plotRight, y);
      ctx.stroke();
    }
    ctx.restore();
    ctx.fillStyle = AXIS_COLOR;
    ctx.font = '10.5px sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    for (const t of this._ticksFor(range, L.mainH)) {
      ctx.fillText(t.label, L.plotRight + 5, yMain(t.v));
    }
    ctx.textBaseline = 'alphabetic';
    ctx.textAlign = 'start';
  }

  _candleWidth(L) {
    const cw = L.plotW / Math.max(1, L.n);
    return Math.max(1, Math.min(13, cw * 0.7));
  }

  _drawCandles(L, yMain) {
    const ctx = this.ctx;
    const bw = this._candleWidth(L);
    ctx.save();
    ctx.beginPath();
    ctx.rect(L.plotLeft, L.mainTop, L.plotW, L.mainH);
    ctx.clip();
    for (let i = 0; i < L.n; i++) {
      const b = this.bars[i];
      const up = b.c >= b.o;
      const color = up ? UP_COLOR : DOWN_COLOR;
      const x = this._xAt(L, i);
      ctx.strokeStyle = color;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, yMain(b.h));
      ctx.lineTo(x, yMain(b.l));
      ctx.stroke();
      const yO = yMain(b.o);
      const yC = yMain(b.c);
      const top = Math.min(yO, yC);
      const hh = Math.max(1, Math.abs(yC - yO));
      ctx.fillStyle = color;
      ctx.fillRect(x - bw / 2, top, bw, hh);
    }
    ctx.restore();
  }

  _drawOverlays(L, yMain) {
    const ctx = this.ctx;
    ctx.save();
    ctx.beginPath();
    ctx.rect(L.plotLeft, L.mainTop, L.plotW, L.mainH);
    ctx.clip();
    ctx.lineWidth = 1.4;
    for (const ov of this.overlays) {
      if (!ov || !Array.isArray(ov.values)) continue;
      ctx.strokeStyle = ov.color || '#5f635c';
      ctx.beginPath();
      let started = false;
      for (let i = 0; i < ov.values.length && i < L.n; i++) {
        const v = toNum(ov.values[i]);
        if (!isFinite(v)) {
          started = false;
          continue;
        }
        const x = this._xAt(L, i);
        const y = yMain(v);
        if (!started) {
          ctx.moveTo(x, y);
          started = true;
        } else {
          ctx.lineTo(x, y);
        }
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  _drawLines(L, yMain) {
    const ctx = this.ctx;
    ctx.save();
    ctx.beginPath();
    ctx.rect(L.plotLeft, L.mainTop, L.plotW, L.mainH);
    ctx.clip();
    for (const ln of this.lines) {
      if (!ln) continue;
      const price = toNum(ln.price);
      if (!isFinite(price)) continue;
      const y = Math.round(yMain(price)) + 0.5;
      const color = ln.color || '#b8860b';
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.2;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      ctx.moveTo(L.plotLeft, y);
      ctx.lineTo(L.plotRight, y);
      ctx.stroke();
      ctx.setLineDash([]);
      const label = [ln.label, fmtPrice(price)].filter(Boolean).join(' ');
      if (label) {
        ctx.font = '10.5px sans-serif';
        const tw = ctx.measureText(label).width;
        ctx.fillStyle = 'rgba(255, 255, 255, 0.92)';
        ctx.fillRect(L.plotLeft + 4, y - 15, tw + 10, 14);
        ctx.strokeStyle = color;
        ctx.lineWidth = 1;
        ctx.strokeRect(L.plotLeft + 4, y - 15, tw + 10, 14);
        ctx.fillStyle = color;
        ctx.textBaseline = 'middle';
        ctx.fillText(label, L.plotLeft + 9, y - 8);
        ctx.textBaseline = 'alphabetic';
      }
    }
    ctx.restore();
  }

  _paneRange(pane) {
    let min = Infinity;
    let max = -Infinity;
    let hasHist = false;
    if (pane && Array.isArray(pane.series)) {
      for (const s of pane.series) {
        if (!s || !Array.isArray(s.values)) continue;
        if (s.type === 'hist') hasHist = true;
        for (const v of s.values) {
          const x = toNum(v);
          if (isFinite(x)) {
            if (x < min) min = x;
            if (x > max) max = x;
          }
        }
      }
    }
    if (hasHist) {
      if (min > 0) min = 0;
      if (max < 0) max = 0;
    }
    if (pane && pane.range) {
      const r = Array.isArray(pane.range) ? { min: pane.range[0], max: pane.range[1] } : pane.range;
      if (isFinite(Number(r.min)) && isFinite(Number(r.max)) && Number(r.max) > Number(r.min)) {
        return { min: Number(r.min), max: Number(r.max) };
      }
    }
    if (!isFinite(min) || !isFinite(max)) return null;
    if (max === min) {
      max += 1;
      min -= 1;
    }
    const padY = (max - min) * 0.05;
    return { min: min - padY, max: max + padY };
  }

  _drawPanes(L) {
    const ctx = this.ctx;
    const bw = this._candleWidth(L);
    for (const rect of L.paneRects) {
      const pane = rect.pane;
      const range = this._paneRange(pane);
      ctx.strokeStyle = GRID_COLOR;
      ctx.lineWidth = 1;
      ctx.beginPath();
      const sy = Math.round(rect.top) + 0.5;
      ctx.moveTo(PAD_X, sy);
      ctx.lineTo(L.w - 1, sy);
      ctx.stroke();
      if (!range) {
        ctx.fillStyle = AXIS_COLOR;
        ctx.font = '10px sans-serif';
        ctx.fillText(pane && pane.name ? pane.name : '', L.plotLeft + 4, rect.top + 14);
        continue;
      }
      const yPane = (p) => rect.bottom - ((p - range.min) / (range.max - range.min)) * rect.height;
      ctx.save();
      ctx.beginPath();
      ctx.rect(L.plotLeft, rect.top, L.plotW, rect.height);
      ctx.clip();
      if (range.min < 0 && range.max > 0) {
        ctx.strokeStyle = GRID_COLOR;
        ctx.beginPath();
        ctx.moveTo(L.plotLeft, Math.round(yPane(0)) + 0.5);
        ctx.lineTo(L.plotRight, Math.round(yPane(0)) + 0.5);
        ctx.stroke();
      }
      const series = (pane && Array.isArray(pane.series) ? pane.series : []).filter(Boolean);
      for (const s of series) {
        if (!Array.isArray(s.values)) continue;
        const color = s.color || '#5f635c';
        if (s.type === 'hist') {
          ctx.fillStyle = color;
          const y0 = yPane(0);
          for (let i = 0; i < s.values.length && i < L.n; i++) {
            const v = toNum(s.values[i]);
            if (!isFinite(v)) continue;
            const y1 = yPane(v);
            const x = this._xAt(L, i);
            ctx.fillRect(x - bw / 2, Math.min(y0, y1), bw, Math.max(1, Math.abs(y1 - y0)));
          }
        } else {
          ctx.strokeStyle = color;
          ctx.lineWidth = 1.3;
          ctx.beginPath();
          let started = false;
          for (let i = 0; i < s.values.length && i < L.n; i++) {
            const v = toNum(s.values[i]);
            if (!isFinite(v)) {
              started = false;
              continue;
            }
            const x = this._xAt(L, i);
            const y = yPane(v);
            if (!started) {
              ctx.moveTo(x, y);
              started = true;
            } else {
              ctx.lineTo(x, y);
            }
          }
          ctx.stroke();
        }
      }
      ctx.restore();
      if (pane && pane.name) {
        ctx.fillStyle = AXIS_COLOR;
        ctx.font = '10px sans-serif';
        ctx.fillText(pane.name, L.plotLeft + 4, rect.top + 13);
      }
      const span = range.max - range.min;
      const dec = decimalsFor(span);
      ctx.fillStyle = AXIS_COLOR;
      ctx.font = '10px sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(fmtNum(range.max, dec), L.plotRight + 5, rect.top + 7);
      ctx.fillText(fmtNum(range.min, dec), L.plotRight + 5, rect.bottom - 7);
      ctx.textBaseline = 'alphabetic';
    }
  }

  _drawTimeAxis(L) {
    const ctx = this.ctx;
    const labelCount = Math.max(2, Math.min(8, Math.floor(L.plotW / 90)));
    const step = Math.max(1, Math.ceil(L.n / labelCount));
    ctx.fillStyle = AXIS_COLOR;
    ctx.font = '10px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    let prevDay = null;
    for (let i = 0; i < L.n; i += step) {
      const t = Number(this.bars[i].t);
      const d = new Date(t * 1000);
      if (isNaN(d.getTime())) continue;
      const day = d.getDate();
      const label = prevDay === null || day !== prevDay
        ? `${pad2(d.getDate())}/${pad2(d.getMonth() + 1)}`
        : `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
      prevDay = day;
      const x = this._xAt(L, i);
      if (x < L.plotLeft + 14 || x > L.plotRight - 14) continue;
      ctx.fillText(label, x, L.h - TIME_H + 6);
      ctx.strokeStyle = GRID_COLOR;
      ctx.beginPath();
      const lx = Math.round(x) + 0.5;
      ctx.moveTo(lx, L.mainBottom);
      ctx.lineTo(lx, L.h - TIME_H);
      ctx.stroke();
    }
    ctx.textAlign = 'start';
    ctx.textBaseline = 'alphabetic';
  }

  _drawMarkers(L, yMain) {
    const ctx = this.ctx;
    ctx.save();
    ctx.beginPath();
    ctx.rect(L.plotLeft, L.mainTop, L.plotW, L.mainH);
    ctx.clip();
    ctx.font = '10px sans-serif';
    for (const mk of this.markers) {
      if (!mk) continue;
      const price = toNum(mk.price);
      const idx = toNum(mk.index);
      if (!isFinite(price) || !isFinite(idx)) continue;
      const i = Math.max(0, Math.min(L.n - 1, Math.round(idx)));
      const x = this._xAt(L, i);
      const y = yMain(price);
      const color = mk.color || '#b8860b';
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.moveTo(x, y - 5);
      ctx.lineTo(x + 5, y);
      ctx.lineTo(x, y + 5);
      ctx.lineTo(x - 5, y);
      ctx.closePath();
      ctx.fill();
      if (mk.text) {
        const tw = ctx.measureText(mk.text).width;
        const tx = Math.max(L.plotLeft + tw / 2 + 2, Math.min(L.plotRight - tw / 2 - 2, x));
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';
        ctx.lineWidth = 3;
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.9)';
        ctx.strokeText(mk.text, tx, y - 8);
        ctx.fillStyle = color;
        ctx.fillText(mk.text, tx, y - 8);
        ctx.textAlign = 'start';
        ctx.textBaseline = 'alphabetic';
      }
    }
    ctx.restore();
  }

  _axisBubble(L, y, text) {
    const ctx = this.ctx;
    const bw = L.axisW - 3;
    const bh = 18;
    const bx = L.plotRight + 1.5;
    ctx.fillStyle = INK_COLOR;
    ctx.fillRect(bx, y - bh / 2, bw, bh);
    ctx.fillStyle = '#ffffff';
    ctx.font = '10.5px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, bx + bw / 2, y);
    ctx.textAlign = 'start';
    ctx.textBaseline = 'alphabetic';
  }

  _drawReadout(L, idx) {
    const ctx = this.ctx;
    const b = this.bars[idx];
    if (!b) return;
    const up = b.c >= b.o;
    const segs = [
      { t: fmtTime(b.t), c: AXIS_COLOR },
      { t: `O ${fmtPrice(b.o)}`, c: INK_COLOR },
      { t: `H ${fmtPrice(b.h)}`, c: INK_COLOR },
      { t: `L ${fmtPrice(b.l)}`, c: INK_COLOR },
      { t: `C ${fmtPrice(b.c)}`, c: up ? UP_COLOR : DOWN_COLOR },
    ];
    const chg = b.c - b.o;
    const pct = b.o !== 0 ? (chg / b.o) * 100 : 0;
    segs.push({ t: `${chg >= 0 ? '+' : ''}${fmtPrice(chg)} (${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%)`, c: up ? UP_COLOR : DOWN_COLOR });
    if (b.v !== undefined && b.v !== null) {
      segs.push({ t: `KL ${priceFmt0.format(b.v)}`, c: AXIS_COLOR });
    }
    ctx.font = '11px sans-serif';
    ctx.textBaseline = 'middle';
    let total = 6;
    const widths = segs.map((s) => {
      const w = ctx.measureText(s.t).width;
      total += w + 12;
      return w;
    });
    ctx.textBaseline = 'alphabetic';
    const maxW = L.plotW - 12;
    let boxW = 0;
    let count = 0;
    for (let i = 0; i < segs.length; i++) {
      if (boxW + widths[i] + (i > 0 ? 12 : 0) + 12 > maxW) break;
      boxW += widths[i] + (i > 0 ? 12 : 0);
      count++;
    }
    if (count === 0) return;
    ctx.fillStyle = 'rgba(255, 255, 255, 0.92)';
    ctx.fillRect(L.plotLeft + 6, L.mainTop + 6, boxW + 12, 20);
    ctx.strokeStyle = GRID_COLOR;
    ctx.lineWidth = 1;
    ctx.strokeRect(L.plotLeft + 6.5, L.mainTop + 6.5, boxW + 11, 19);
    ctx.textBaseline = 'middle';
    let x = L.plotLeft + 12;
    for (let i = 0; i < count; i++) {
      ctx.fillStyle = segs[i].c;
      ctx.fillText(segs[i].t, x, L.mainTop + 16);
      x += widths[i] + 12;
    }
    ctx.textBaseline = 'alphabetic';
  }

  _drawCrosshair(L, range, yMain) {
    const ctx = this.ctx;
    const n = L.n;
    let idx = n - 1;
    const hov = this.hover;
    if (hov) {
      idx = Math.floor((hov.x - L.plotLeft) / (L.plotW / n));
      idx = Math.max(0, Math.min(n - 1, idx));
    }
    this._drawReadout(L, idx);
    if (!hov) return;
    const cx = Math.round(this._xAt(L, idx)) + 0.5;
    ctx.strokeStyle = CROSS_COLOR;
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(cx, L.mainTop);
    ctx.lineTo(cx, L.h - TIME_H);
    ctx.stroke();
    const inMain = hov.y >= L.mainTop && hov.y <= L.mainBottom;
    let paneRect = null;
    for (const r of L.paneRects) {
      if (hov.y >= r.top && hov.y <= r.bottom) {
        paneRect = r;
        break;
      }
    }
    if (inMain || paneRect) {
      ctx.beginPath();
      ctx.moveTo(L.plotLeft, Math.round(hov.y) + 0.5);
      ctx.lineTo(L.plotRight, Math.round(hov.y) + 0.5);
      ctx.stroke();
    }
    ctx.setLineDash([]);
    if (inMain) {
      const price = range.min + ((L.mainBottom - hov.y) / L.mainH) * (range.max - range.min);
      this._axisBubble(L, hov.y, fmtPrice(price));
    } else if (paneRect) {
      const pr = this._paneRange(paneRect.pane);
      if (pr) {
        const value = pr.min + ((paneRect.bottom - hov.y) / paneRect.height) * (pr.max - pr.min);
        this._axisBubble(L, hov.y, fmtNum(value, decimalsFor(pr.max - pr.min)));
      }
    }
  }

  _pointer(e) {
    if (!this._cssW || !this._cssH || !this.bars.length) return;
    const src = e.touches && e.touches.length ? e.touches[0] : e;
    if (!src) return;
    const rect = this.canvas.getBoundingClientRect();
    this.hover = { x: src.clientX - rect.left, y: src.clientY - rect.top };
    this.schedule();
  }
}
