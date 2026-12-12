import { test } from 'node:test';
import assert from 'node:assert/strict';

globalThis.requestAnimationFrame = (cb) => 0;
globalThis.cancelAnimationFrame = () => {};
if (typeof globalThis.window === 'undefined') {
  globalThis.window = { addEventListener() {}, removeEventListener() {}, devicePixelRatio: 1 };
}

const { CandleChart } = await import('../../app/static/js/chart.js');

function makeChart() {
  const ctxStub = {
    setTransform() {},
    save() {},
    restore() {},
    beginPath() {},
    closePath() {},
    rect() {},
    clip() {},
    clearRect() {},
    fillRect() {},
    strokeRect() {},
    moveTo() {},
    lineTo() {},
    stroke() {},
    fill() {},
    fillText() {},
    strokeText() {},
    arc() {},
    setLineDash() {},
    measureText: () => ({ width: 10 }),
  };
  const canvas = {
    clientWidth: 0,
    clientHeight: 0,
    width: 0,
    height: 0,
    parentElement: null,
    addEventListener() {},
    removeEventListener() {},
    getContext: () => ctxStub,
  };
  return new CandleChart(canvas);
}

const BARS = [{ t: 1, o: 2600, h: 2610, l: 2590, c: 2605 }];

test('A01: overlay có null/undefined không kéo trục giá về 0', () => {
  const chart = makeChart();
  chart.bars = BARS;
  chart.overlays = [{ values: [null, 2607, undefined, 2603], color: '#5f635c' }];
  const range = chart._mainRange();
  assert.ok(range, 'phải tính được vùng giá');
  assert.ok(range.min > 2500, `min trục giá không được bị kéo về 0 (thực tế ${range.min})`);
  assert.ok(range.max < 2700, `max trục giá phải nằm quanh vùng nến (thực tế ${range.max})`);
});

test('A01: đường SL/TP và marker có giá null/undefined không kéo trục giá về 0', () => {
  const chart = makeChart();
  chart.bars = BARS;
  chart.lines = [
    { price: null, color: '#a8402f', label: 'SL' },
    { price: 2595, color: '#346538', label: 'TP' },
  ];
  chart.markers = [{ index: 0, price: undefined, text: 'x' }];
  const range = chart._mainRange();
  assert.ok(range.min > 2500, `min trục giá không được bị kéo về 0 (thực tế ${range.min})`);
  assert.ok(range.max < 2700);
});

test('A01: khung phụ RSI/MACD có null không bị kéo về 0', () => {
  const chart = makeChart();
  const pane = { name: 'RSI (14)', series: [{ values: [null, 55, undefined, 62], color: '#5f635c' }] };
  const range = chart._paneRange(pane);
  assert.ok(range, 'khung phụ phải tính được vùng giá');
  assert.ok(range.min > 40, `min khung phụ không được là 0 (thực tế ${range.min})`);
  assert.ok(range.max <= 70, `max khung phụ phải quanh 55–62 (thực tế ${range.max})`);
});

test('A01: MACD hist có null vẫn tính vùng giá hợp lệ (baseline 0 cố ý cho cột)', () => {
  const chart = makeChart();
  const pane = {
    name: 'MACD (12/26/9)',
    series: [{ type: 'hist', values: [null, 1.5, undefined, 2.5], color: '#346538' }],
  };
  const range = chart._paneRange(pane);
  assert.ok(range, 'khung phụ phải tính được vùng giá');
  assert.ok(range.min >= -1, `baseline 0 của hist, chỉ lệch do padding (thực tế ${range.min})`);
  assert.ok(range.max >= 2.5 && range.max <= 3.5, `max phải quanh 2,5 (thực tế ${range.max})`);
});
