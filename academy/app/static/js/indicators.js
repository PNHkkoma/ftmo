export function closes(bars) {
  return (bars || []).map((b) => Number(b.c));
}

export function sma(values, period = 20) {
  const n = values.length;
  const out = new Array(n).fill(null);
  const p = Math.floor(period);
  if (!(p > 0) || n < p) return out;
  let sum = 0;
  for (let i = 0; i < n; i++) {
    sum += values[i];
    if (i >= p) sum -= values[i - p];
    if (i >= p - 1) out[i] = sum / p;
  }
  return out;
}

export function ema(values, period = 20) {
  const n = values.length;
  const out = new Array(n).fill(null);
  const p = Math.floor(period);
  if (!(p > 0) || n < p) return out;
  const k = 2 / (p + 1);
  let seed = 0;
  for (let i = 0; i < p; i++) seed += values[i];
  seed /= p;
  out[p - 1] = seed;
  let prev = seed;
  for (let i = p; i < n; i++) {
    prev = values[i] * k + prev * (1 - k);
    out[i] = prev;
  }
  return out;
}

export function rsi(values, period = 14) {
  const n = values.length;
  const out = new Array(n).fill(null);
  const p = Math.floor(period);
  if (!(p > 0) || n <= p) return out;
  let gain = 0;
  let loss = 0;
  for (let i = 1; i <= p; i++) {
    const d = values[i] - values[i - 1];
    if (d >= 0) gain += d;
    else loss -= d;
  }
  gain /= p;
  loss /= p;
  out[p] = rsiFrom(gain, loss);
  for (let i = p + 1; i < n; i++) {
    const d = values[i] - values[i - 1];
    const g = d > 0 ? d : 0;
    const l = d < 0 ? -d : 0;
    gain = (gain * (p - 1) + g) / p;
    loss = (loss * (p - 1) + l) / p;
    out[i] = rsiFrom(gain, loss);
  }
  return out;
}

function rsiFrom(gain, loss) {
  if (gain === 0 && loss === 0) return 50;
  if (loss === 0) return 100;
  return 100 - 100 / (1 + gain / loss);
}

export function macd(values, fast = 12, slow = 26, signal = 9) {
  const n = values.length;
  const emaFast = ema(values, fast);
  const emaSlow = ema(values, slow);
  const macdLine = new Array(n).fill(null);
  for (let i = 0; i < n; i++) {
    if (emaFast[i] !== null && emaSlow[i] !== null) macdLine[i] = emaFast[i] - emaSlow[i];
  }
  const valid = macdLine.filter((v) => v !== null);
  const signalValid = ema(valid, signal);
  const offset = n - valid.length;
  const signalLine = new Array(n).fill(null);
  for (let i = 0; i < valid.length; i++) signalLine[offset + i] = signalValid[i];
  const hist = macdLine.map((v, i) =>
    v !== null && signalLine[i] !== null ? v - signalLine[i] : null
  );
  return { macd: macdLine, signal: signalLine, hist };
}

export function bollinger(values, period = 20, mult = 2) {
  const n = values.length;
  const middle = sma(values, period);
  const upper = new Array(n).fill(null);
  const lower = new Array(n).fill(null);
  const p = Math.floor(period);
  if (p <= 0) return { upper, middle, lower };
  for (let i = p - 1; i < n; i++) {
    let s = 0;
    for (let j = i - p + 1; j <= i; j++) {
      const d = values[j] - middle[i];
      s += d * d;
    }
    const sd = Math.sqrt(s / p);
    upper[i] = middle[i] + mult * sd;
    lower[i] = middle[i] - mult * sd;
  }
  return { upper, middle, lower };
}

export function trueRanges(bars) {
  return (bars || []).map((b, i) => {
    if (i === 0) return b.h - b.l;
    const pc = bars[i - 1].c;
    return Math.max(b.h - b.l, Math.abs(b.h - pc), Math.abs(b.l - pc));
  });
}

export function atr(bars, period = 14) {
  const n = bars.length;
  const out = new Array(n).fill(null);
  const p = Math.floor(period);
  if (!(p > 0) || n <= p) return out;
  const tr = trueRanges(bars);
  let sum = 0;
  for (let i = 1; i <= p; i++) sum += tr[i];
  let prev = sum / p;
  out[p] = prev;
  for (let i = p + 1; i < n; i++) {
    prev = (prev * (p - 1) + tr[i]) / p;
    out[i] = prev;
  }
  return out;
}
