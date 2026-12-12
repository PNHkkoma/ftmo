const OZ_PER_LOT = 100;

export class PaperAccount {
  constructor({ balance = 10000, leverage = 100 } = {}) {
    const b = Number(balance);
    this.startBalance = isFinite(b) && b > 0 ? b : 10000;
    const l = Number(leverage);
    this.leverage = isFinite(l) && l > 0 ? l : 100;
    this._reset();
  }

  _reset() {
    this._balance = this.startBalance;
    this._positions = [];
    this._closed = [];
    this._nextId = 1;
    this._lastPrice = null;
    this._lastSpread = 0;
    this._lastTime = null;
    this._peak = this.startBalance;
    this._maxDD = 0;
    this._maxDDPct = 0;
    this._errors = { noSl: 0, riskOver2: 0, revenge: 0 };
  }

  reset() {
    this._reset();
  }

  get balance() {
    return this._balance;
  }

  get positions() {
    return this._positions.slice();
  }

  get closedTrades() {
    return this._closed.slice();
  }

  get marginUsed() {
    let m = 0;
    for (const p of this._positions) {
      m += (p.openPrice * OZ_PER_LOT * p.lots) / this.leverage;
    }
    return m;
  }

  _exitPrice(side) {
    if (this._lastPrice === null) return null;
    const half = (this._lastSpread || 0) / 2;
    return side === 'buy' ? this._lastPrice - half : this._lastPrice + half;
  }

  floatingPnl(pos) {
    const px = this._exitPrice(pos.side);
    if (px === null || !isFinite(px)) return 0;
    const dir = pos.side === 'buy' ? 1 : -1;
    return (px - pos.openPrice) * OZ_PER_LOT * pos.lots * dir;
  }

  get floatingPnlTotal() {
    let s = 0;
    for (const p of this._positions) s += this.floatingPnl(p);
    return s;
  }

  get equity() {
    return this._balance + this.floatingPnlTotal;
  }

  get marginLevel() {
    const m = this.marginUsed;
    if (m <= 0) return null;
    return (this.equity / m) * 100;
  }

  get freeMargin() {
    return Math.max(0, this.equity - this.marginUsed);
  }

  open({ side, lots, price, spread = 0, slippage = 0, sl = null, tp = null, time = null }) {
    if (side !== 'buy' && side !== 'sell') {
      throw new Error('Phía lệnh phải là "buy" hoặc "sell".');
    }
    const lotsNum = Number(lots);
    if (!isFinite(lotsNum) || lotsNum <= 0) {
      throw new Error('Khối lượng (lots) phải là số dương.');
    }
    const priceNum = Number(price);
    if (!isFinite(priceNum) || priceNum <= 0) {
      throw new Error('Giá tham chiếu không hợp lệ.');
    }
    const spreadNum = Math.max(0, Number(spread) || 0);
    const slippageNum = Math.max(0, Number(slippage) || 0);
    const half = spreadNum / 2;
    const fill = side === 'buy' ? priceNum + half + slippageNum : priceNum - half - slippageNum;

    const margin = (fill * OZ_PER_LOT * lotsNum) / this.leverage;
    if (margin > this.freeMargin + 1e-9) {
      throw new Error(
        `Không đủ margin: cần ${margin.toFixed(2)} USD, chỉ còn ${this.freeMargin.toFixed(2)} USD khả dụng.`
      );
    }

    if (sl === null || sl === undefined || !isFinite(Number(sl)) || Number(sl) <= 0) {
      this._errors.noSl += 1;
    } else {
      const risk = Math.abs(fill - Number(sl)) * OZ_PER_LOT * lotsNum;
      if (risk > 0.02 * this._balance) {
        this._errors.riskOver2 += 1;
      }
    }

    for (const p of this._positions) {
      if (p.side !== side && this.floatingPnl(p) < 0) {
        this._errors.revenge += 1;
        break;
      }
    }

    this._lastPrice = priceNum;
    this._lastSpread = spreadNum;
    if (time !== null && time !== undefined) this._lastTime = time;

    const pos = {
      id: this._nextId++,
      side,
      lots: lotsNum,
      openPrice: fill,
      openTime: time === undefined ? null : time,
      sl: sl === null || sl === undefined || !isFinite(Number(sl)) ? null : Number(sl),
      tp: tp === null || tp === undefined || !isFinite(Number(tp)) || Number(tp) <= 0 ? null : Number(tp),
      margin,
    };
    this._positions.push(pos);
    this._sample();
    return pos;
  }

  close(id, price, { spread = 0, slippage = 0, time = null, reason = 'manual' } = {}) {
    const pos = this._positions.find((p) => p.id === id);
    if (!pos) {
      throw new Error(`Không tìm thấy lệnh #${id}.`);
    }
    const priceNum = Number(price);
    if (!isFinite(priceNum) || priceNum <= 0) {
      throw new Error('Giá đóng lệnh không hợp lệ.');
    }
    this._lastPrice = priceNum;
    this._lastSpread = Math.max(0, Number(spread) || 0);
    const half = this._lastSpread / 2;
    const slip = Math.max(0, Number(slippage) || 0);
    const exit = pos.side === 'buy' ? priceNum - half - slip : priceNum + half + slip;
    return this._settle(pos, exit, { time, reason });
  }

  closeAll(price, opts = {}) {
    const results = [];
    for (const p of this._positions.slice()) {
      results.push(this.close(p.id, price, opts));
    }
    return results;
  }

  onBar(bar, { spread = 0, slippage = 0 } = {}) {
    if (!bar || !isFinite(Number(bar.c)) || Number(bar.c) <= 0) {
      throw new Error('Nến không hợp lệ: cần c (giá đóng) lớn hơn 0.');
    }
    const high = Number(bar.h);
    const low = Number(bar.l);
    const open = Number(bar.o);
    const gapOpen = isFinite(open) && open > 0 ? open : null;
    const gapSlip = Math.max(0, Number(slippage) || 0);
    this._lastPrice = Number(bar.c);
    this._lastSpread = Math.max(0, Number(spread) || 0);
    const gapHalf = this._lastSpread / 2;
    if (bar.t !== null && bar.t !== undefined) this._lastTime = bar.t;

    for (const pos of this._positions.slice()) {
      if (pos.side === 'buy') {
        if (pos.sl !== null && gapOpen !== null && gapOpen < pos.sl) {
          // Gap nhảy qua SL: khớp ở giá mở nến, reason vẫn là "sl" theo hợp đồng.
          this._settle(pos, gapOpen - gapHalf - gapSlip, { time: bar.t, reason: 'sl' });
        } else if (pos.sl !== null && isFinite(low) && low <= pos.sl) {
          this._settle(pos, pos.sl, { time: bar.t, reason: 'sl' });
        } else if (pos.tp !== null && isFinite(high) && high >= pos.tp) {
          this._settle(pos, pos.tp, { time: bar.t, reason: 'tp' });
        }
      } else {
        if (pos.sl !== null && gapOpen !== null && gapOpen > pos.sl) {
          this._settle(pos, gapOpen + gapHalf + gapSlip, { time: bar.t, reason: 'sl' });
        } else if (pos.sl !== null && isFinite(high) && high >= pos.sl) {
          this._settle(pos, pos.sl, { time: bar.t, reason: 'sl' });
        } else if (pos.tp !== null && isFinite(low) && low <= pos.tp) {
          this._settle(pos, pos.tp, { time: bar.t, reason: 'tp' });
        }
      }
    }
    this._sample();
    this._enforceStopOut();
  }

  mark(price, spread = 0) {
    const priceNum = Number(price);
    if (!isFinite(priceNum) || priceNum <= 0) {
      throw new Error('Giá đánh dấu không hợp lệ.');
    }
    this._lastPrice = priceNum;
    this._lastSpread = Math.max(0, Number(spread) || 0);
    this._sample();
    this._enforceStopOut();
  }

  _enforceStopOut() {
    let guard = 1000;
    while (guard-- > 0) {
      if (this._positions.length === 0) return;
      const level = this.marginLevel;
      if (level === null || level >= 50) return;
      let worst = null;
      let worstPnl = Infinity;
      for (const p of this._positions) {
        const pnl = this.floatingPnl(p);
        if (pnl < worstPnl) {
          worstPnl = pnl;
          worst = p;
        }
      }
      if (!worst) return;
      const exit = this._exitPrice(worst.side);
      if (exit === null || !isFinite(exit) || exit <= 0) return;
      this._settle(worst, exit, { time: this._lastTime, reason: 'stopout' });
    }
  }

  _settle(pos, exitPrice, { time, reason }) {
    const dir = pos.side === 'buy' ? 1 : -1;
    const pnl = (exitPrice - pos.openPrice) * OZ_PER_LOT * pos.lots * dir;
    this._balance += pnl;
    this._positions = this._positions.filter((p) => p.id !== pos.id);
    // reason theo hợp đồng /api/explain: "sl" | "tp" | "manual" | "stopout" | "end".
    // entry_time/exit_time là epoch giờ MỞ nến vào/ra (giây).
    this._closed.push({
      ...pos,
      closePrice: exitPrice,
      openTime: pos.openTime ?? null,
      closeTime: time === undefined ? null : time,
      entry_time: pos.openTime ?? null,
      exit_time: time === undefined ? null : time,
      pnl,
      reason: reason || 'manual',
    });
    if (time !== null && time !== undefined) this._lastTime = time;
    this._sample();
    return pnl;
  }

  _sample() {
    const eq = this.equity;
    if (eq > this._peak) this._peak = eq;
    const dd = this._peak - eq;
    if (dd > this._maxDD) {
      this._maxDD = dd;
    }
    const ddPct = this._peak > 0 ? (dd / this._peak) * 100 : 0;
    if (ddPct > this._maxDDPct) {
      this._maxDDPct = ddPct;
    }
  }

  get stats() {
    const trades = this._closed.length;
    let wins = 0;
    let losses = 0;
    let breakeven = 0;
    let pnlSum = 0;
    for (const t of this._closed) {
      if (t.pnl > 0) wins += 1;
      else if (t.pnl < 0) losses += 1;
      else breakeven += 1;
      pnlSum += t.pnl;
    }
    return {
      trades,
      wins,
      losses,
      breakeven,
      winRate: trades ? (wins / trades) * 100 : 0,
      pnl: pnlSum,
      balance: this._balance,
      maxDrawdown: this._maxDD,
      maxDrawdownPct: this._maxDDPct,
      errors: { ...this._errors },
      openCount: this._positions.length,
    };
  }
}
