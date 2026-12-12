import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  evaluateTrade,
  suggestLevels,
  emptyDrillStats,
  applyDrillResult,
  typeAccuracy,
  overallAccuracy,
  buildChartConfig,
  chartTypeFor,
  relAxisStep,
  createRelTimeHooks,
  relLabel,
  fmtInt,
  patternEdge,
  patternLossNote,
} from '../../app/static/js/pages/drill.js';

function approx(actual, expected, eps = 1e-9, msg = '') {
  assert.ok(
    Math.abs(actual - expected) <= eps,
    `${msg} kỳ vọng ${expected}, thực tế ${actual}`
  );
}

test('evaluateTrade: lệnh Mua chạm TP, R = lời / khoảng cách vào–SL', () => {
  const r = evaluateTrade({
    choice: 'buy',
    entry: 2000,
    sl: 1990,
    tp: 2020,
    future: [{ h: 2025, l: 1995, c: 2022 }],
  });
  assert.equal(r.reason, 'tp');
  approx(r.exitPrice, 2020, 1e-9);
  assert.equal(r.exitIndex, 0);
  approx(r.r, 2, 1e-9, 'lời 20 USD, rủi ro 10 USD');
  assert.equal(r.win, true);
});

test('evaluateTrade: lệnh Mua chạm SL, R = −1', () => {
  const r = evaluateTrade({
    choice: 'buy',
    entry: 2000,
    sl: 1990,
    tp: 2020,
    future: [{ h: 2005, l: 1985, c: 1988 }],
  });
  assert.equal(r.reason, 'sl');
  approx(r.exitPrice, 1990, 1e-9);
  approx(r.r, -1, 1e-9);
  assert.equal(r.win, false);
});

test('evaluateTrade: cùng một nến chạm cả SL và TP thì SL chạm trước (quy ước bảo thủ)', () => {
  const buy = evaluateTrade({
    choice: 'buy',
    entry: 2000,
    sl: 1990,
    tp: 2020,
    future: [{ h: 2021, l: 1989, c: 2010 }],
  });
  assert.equal(buy.reason, 'sl');
  approx(buy.r, -1, 1e-9);

  const sell = evaluateTrade({
    choice: 'sell',
    entry: 2000,
    sl: 2010,
    tp: 1980,
    future: [{ h: 2011, l: 1979, c: 1990 }],
  });
  assert.equal(sell.reason, 'sl');
  approx(sell.r, -1, 1e-9);
});

test('evaluateTrade: quét tuần tự từng nến tương lai, thoát ở đúng nến', () => {
  const r = evaluateTrade({
    choice: 'buy',
    entry: 2000,
    sl: 1990,
    tp: 2020,
    future: [
      { h: 2004, l: 1996, c: 2002 },
      { h: 2006, l: 1998, c: 2005 },
      { h: 2012, l: 2004, c: 2011 },
      { h: 2025, l: 2010, c: 2020 },
    ],
  });
  assert.equal(r.reason, 'tp');
  assert.equal(r.exitIndex, 3);
  approx(r.exitPrice, 2020, 1e-9);
  approx(r.r, 2, 1e-9);
});

test('evaluateTrade: lệnh Bán — R theo khoảng cách SL–vào, TP thấp hơn giá vào', () => {
  const tp = evaluateTrade({
    choice: 'sell',
    entry: 2000,
    sl: 2010,
    tp: 1980,
    future: [{ h: 2005, l: 1975, c: 1980 }],
  });
  assert.equal(tp.reason, 'tp');
  approx(tp.r, 2, 1e-9);
  assert.equal(tp.win, true);
});

test('evaluateTrade: không chạm SL/TP thì đóng theo giá close nến cuối (ket_thuc)', () => {
  const r = evaluateTrade({
    choice: 'buy',
    entry: 2000,
    sl: 1990,
    tp: 2050,
    future: [
      { h: 2004, l: 1998, c: 2002 },
      { h: 2006, l: 2000, c: 2005 },
    ],
  });
  assert.equal(r.reason, 'ket_thuc');
  assert.equal(r.exitIndex, 1);
  approx(r.exitPrice, 2005, 1e-9);
  approx(r.r, 0.5, 1e-9);
  assert.equal(r.win, true);

  const loss = evaluateTrade({
    choice: 'buy',
    entry: 2000,
    sl: 1990,
    tp: 2050,
    future: [{ h: 2002, l: 1996, c: 1997 }],
  });
  approx(loss.r, -0.3, 1e-9);
  assert.equal(loss.win, false);
});

test('evaluateTrade: từ chối dữ liệu không hợp lệ (trả null)', () => {
  const future = [{ h: 2010, l: 1990, c: 2005 }];
  assert.equal(evaluateTrade({ choice: 'buy', entry: 2000, sl: 2000, tp: 2020, future }), null, 'SL bằng giá vào');
  assert.equal(evaluateTrade({ choice: 'buy', entry: 2000, sl: 2005, tp: 2020, future }), null, 'SL trên giá vào');
  assert.equal(evaluateTrade({ choice: 'buy', entry: 2000, sl: 1990, tp: 1999, future }), null, 'TP dưới giá vào');
  assert.equal(evaluateTrade({ choice: 'sell', entry: 2000, sl: 1995, tp: 1980, future }), null, 'Bán cần SL trên giá vào');
  assert.equal(evaluateTrade({ choice: 'buy', entry: 2000, sl: 1990, tp: 2020, future: [] }), null, 'Không có nến tương lai');
  assert.equal(evaluateTrade({ choice: 'stand_aside', entry: 2000, sl: 1990, tp: 2020, future }), null);
  assert.equal(evaluateTrade({ choice: 'buy', entry: 'x', sl: 1990, tp: 2020, future }), null);
  assert.equal(evaluateTrade({ choice: 'buy', entry: 2000, sl: 1990, tp: 2020, future: [{ h: 'a', l: 1, c: 2 }] }), null);
  assert.equal(evaluateTrade(null), null);
  assert.equal(evaluateTrade(), null);
});

test('suggestLevels: SL = 1,5×ATR, TP = 3×ATR đúng phía cho Mua và Bán', () => {
  const buy = suggestLevels(2000, 10, 'buy');
  approx(buy.sl, 1985, 1e-9, '2000 − 1,5×10');
  approx(buy.tp, 2030, 1e-9, '2000 + 3×10');

  const sell = suggestLevels(2000, 10, 'sell');
  approx(sell.sl, 2015, 1e-9);
  approx(sell.tp, 1970, 1e-9);

  const rounded = suggestLevels(2000.005, 1.333, 'buy');
  approx(rounded.sl, 1998.01, 1e-9, 'làm tròn 2 số lẻ');
  approx(rounded.tp, 2004.0, 1e-9);
});

test('suggestLevels: từ chối đầu vào sai', () => {
  assert.equal(suggestLevels(2000, 0, 'buy'), null, 'ATR = 0');
  assert.equal(suggestLevels(2000, -5, 'buy'), null);
  assert.equal(suggestLevels(2000, NaN, 'buy'), null);
  assert.equal(suggestLevels('x', 10, 'buy'), null);
  assert.equal(suggestLevels(2000, 10, 'stand_aside'), null, 'đứng ngoài không cần SL/TP');
  assert.equal(suggestLevels(2000, 10, 'random'), null);
  assert.equal(suggestLevels(null, 10, 'buy'), null);
});

test('Thống kê: applyDrillResult cộng điểm, chuỗi đúng, chuỗi tốt nhất, R tổng và theo từng loại', () => {
  const zero = emptyDrillStats();
  assert.deepEqual(zero, { total: 0, correct: 0, streak: 0, bestStreak: 0, rSum: 0, byType: {} });

  let st = applyDrillResult(zero, { type: 'pinbar_support', correct: true, r: 2 });
  st = applyDrillResult(st, { type: 'pinbar_support', correct: true, r: -1 });
  approx(st.total, 2, 1e-9);
  approx(st.correct, 2, 1e-9);
  approx(st.streak, 2, 1e-9);
  approx(st.bestStreak, 2, 1e-9);
  approx(st.rSum, 1, 1e-9);
  assert.deepEqual(st.byType.pinbar_support, { total: 2, correct: 2 });

  st = applyDrillResult(st, { type: 'false_breakout', correct: false, r: null });
  approx(st.streak, 0, 1e-9, 'trả lời sai thì chuỗi đúng về 0');
  approx(st.bestStreak, 2, 1e-9, 'chuỗi tốt nhất được giữ lại');
  approx(st.rSum, 1, 1e-9, 'đứng ngoài/lỗi không cộng R');
  assert.deepEqual(st.byType.false_breakout, { total: 1, correct: 0 });

  st = applyDrillResult(st, { type: 'pinbar_support', correct: true, r: 0.5 });
  approx(st.streak, 1, 1e-9);
  approx(st.bestStreak, 2, 1e-9);
  approx(st.rSum, 1.5, 1e-9);
  assert.deepEqual(st.byType.pinbar_support, { total: 3, correct: 3 });
});

test('Thống kê: không sửa đối tượng cũ (thuần khiết) và bỏ qua r không phải số', () => {
  const before = emptyDrillStats();
  const snapshot = JSON.stringify(before);
  const after = applyDrillResult(before, { type: 'macd_cross', correct: true, r: 1.5 });
  assert.equal(JSON.stringify(before), snapshot, 'đối tượng gốc phải nguyên vẹn');
  approx(after.rSum, 1.5, 1e-9);

  const again = applyDrillResult(after, { type: 'macd_cross', correct: false, r: 'không phải số' });
  approx(again.rSum, 1.5, 1e-9, 'r không hợp lệ cộng 0');
  approx(again.total, 2, 1e-9);
});

test('Thống kê: applyDrillResult chịu được đầu vào rỗng/hỏng', () => {
  const st = applyDrillResult(null, { type: 'breakout_retest', correct: true, r: 2 });
  approx(st.total, 1, 1e-9);
  approx(st.correct, 1, 1e-9);
  const broken = applyDrillResult({ byType: 'hỏng', total: 'x' }, { type: 'macd_cross', correct: true, r: 1 });
  approx(broken.total, 1, 1e-9);
  assert.deepEqual(broken.byType.macd_cross, { total: 1, correct: 1 });
  assert.equal(applyDrillResult(emptyDrillStats(), {}).total, 1, 'thiếu type vẫn tính vào khong_ro');
});

test('Thống kê: typeAccuracy và overallAccuracy tính phần trăm chính xác', () => {
  let st = emptyDrillStats();
  st = applyDrillResult(st, { type: 'pinbar_support', correct: true, r: 2 });
  st = applyDrillResult(st, { type: 'pinbar_support', correct: true, r: 2 });
  st = applyDrillResult(st, { type: 'pinbar_support', correct: false, r: -1 });
  st = applyDrillResult(st, { type: 'false_breakout', correct: false, r: null });
  st = applyDrillResult(st, { type: 'choppy_no_trade', correct: true, r: null });

  const pin = typeAccuracy(st, 'pinbar_support');
  approx(pin.total, 3, 1e-9);
  approx(pin.correct, 2, 1e-9);
  approx(pin.accuracy, 66.7, 1e-9, '2/3 = 66,7%');

  const fb = typeAccuracy(st, 'false_breakout');
  approx(fb.accuracy, 0, 1e-9);

  const none = typeAccuracy(st, 'macd_cross');
  approx(none.total, 0, 1e-9);
  assert.equal(none.accuracy, null, 'chưa luyện thì không có phần trăm');

  approx(overallAccuracy(st), 60, 1e-9, '3/5 = 60%');
  assert.equal(overallAccuracy(null), 0);
  assert.equal(overallAccuracy(emptyDrillStats()), 0);
});

/* ---- S2: chế độ Ngẫu nhiên không được lộ loại tín hiệu trước khi chốt ---- */

function makeBars(count, start) {
  const bars = [];
  let price = start;
  for (let i = 0; i < count; i++) {
    price += i % 2 === 0 ? 1.2 : -0.9;
    bars.push({ o: price - 0.5, h: price + 1, l: price - 1, c: price });
  }
  return bars;
}

test("buildChartConfig('random'): cấu hình trung lập như nhau cho mọi đề, markers rỗng", () => {
  const bars60 = makeBars(60, 2000);
  const bars90 = makeBars(90, 1980);
  assert.ok(bars60.length >= 60, 'dùng ít nhất 60 nến');
  const cfg1 = buildChartConfig('random', bars60);
  const cfg2 = buildChartConfig('random', bars90);

  assert.equal(cfg1.overlays.length, 4, 'EMA 20, EMA 50, Bollinger trên, Bollinger dưới');
  assert.equal(cfg1.panes.length, 2, 'pane RSI và pane MACD');
  assert.deepEqual(cfg1.panes.map((p) => p.name), ['RSI (14)', 'MACD (12/26/9)']);
  assert.deepEqual(cfg1.panes[0].range, [0, 100], 'RSI có dải 0..100');
  assert.equal(cfg1.panes[1].series.length, 3, 'MACD có hist + macd + signal');
  assert.equal(cfg1.legend.length, 6, 'legend đủ mục cho 4 overlay + 2 pane');
  assert.equal(cfg1.markers.length, 0, 'không marker đỉnh/đáy phân kỳ lộ đáp án');

  assert.equal(cfg2.overlays.length, cfg1.overlays.length, 'cùng số overlay giữa hai đề');
  assert.equal(cfg2.panes.length, cfg1.panes.length, 'cùng số pane giữa hai đề');
  assert.equal(cfg2.legend.length, cfg1.legend.length, 'cùng số mục legend giữa hai đề');
  assert.equal(cfg2.markers.length, 0, 'đề khác vẫn markers rỗng');

  const labels = cfg1.legend.map((l) => l.label).join(' | ');
  assert.ok(labels.includes('EMA 20') && labels.includes('EMA 50'), 'legend có EMA');
  assert.ok(labels.includes('Bollinger trên') && labels.includes('Bollinger dưới'), 'legend có Bollinger');
  assert.ok(labels.includes('RSI') && labels.includes('MACD'), 'legend có RSI và MACD');

  const tail = (values) => values.slice(-10).every((v) => isFinite(v));
  for (const ov of cfg1.overlays) {
    assert.ok(Array.isArray(ov.values) && ov.values.length === bars60.length, 'overlay đủ chiều dài nến');
    assert.ok(tail(ov.values), 'chỉ báo được tính thật ở phần đuôi dãy');
  }
  for (const pane of cfg1.panes) {
    for (const s of pane.series) {
      assert.ok(Array.isArray(s.values) && s.values.length === bars60.length, 'pane đủ chiều dài nến');
      assert.ok(tail(s.values), 'chuỗi pane được tính thật ở phần đuôi dãy');
    }
  }
});

test('chartTypeFor: random khi chưa chốt, trả loại thật sau khi chốt hoặc luyện đúng loại', () => {
  assert.equal(chartTypeFor('random', 'macd_cross', false), 'random', 'chế độ random + chưa chốt → trung lập');
  assert.equal(chartTypeFor('random', 'macd_cross', true), 'macd_cross', 'chế độ random + đã chốt → cấu hình đúng loại');
  assert.equal(chartTypeFor('macd_cross', 'macd_cross', false), 'macd_cross', 'luyện đúng loại + chưa chốt → vẫn loại đó');
  assert.equal(chartTypeFor('pinbar_support', 'ema_pullback_up', true), 'ema_pullback_up', 'đã chốt → luôn trả loại thật của đề');
});

/* ---- S3: hook trục thời gian tương đối phải đúng quy ước gọi của chart.js ----
   chart.js gọi this._drawTimeAxis(L) và this._drawReadout(L, idx) với đối số đầu
   tiên là KHUNG BỐ CỤC. Trước đây drill định nghĩa hook nhận (chart, L) nên L là
   undefined → TypeError "Cannot read properties of undefined (reading 'plotW')"
   ở mọi lần nạp đề và mỗi lần đổi kích thước màn hình. */

function makeCtxStub() {
  const calls = { fillText: [] };
  return {
    calls,
    fillStyle: '',
    strokeStyle: '',
    lineWidth: 1,
    font: '',
    textAlign: '',
    textBaseline: '',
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
    fillText(text) {
      calls.fillText.push(String(text));
    },
    strokeText() {},
    arc() {},
    setLineDash() {},
    measureText: () => ({ width: 10 }),
  };
}

const LAYOUT = {
  w: 800,
  h: 300,
  plotLeft: 8,
  plotRight: 730,
  plotW: 722,
  mainTop: 8,
  mainBottom: 228,
  mainH: 220,
  n: 160,
};

function makeChartApi(bars = null) {
  const ctx = makeCtxStub();
  return {
    ctx,
    bars: bars || [{ t: 1000, o: 2000, h: 2005, l: 1995, c: 2002, v: 10 }],
    _xAt: (L, i) => L.plotLeft + (i + 0.5) * (L.plotW / Math.max(1, L.n)),
  };
}

test('relAxisStep: chọn bước nhảy theo chiều rộng vẽ, tối thiểu 2 nhãn, bước ≥ 1', () => {
  assert.equal(relAxisStep(722, 160), 20, '722px → tối đa 8 nhãn → bước ceil(160/8)');
  assert.equal(relAxisStep(300, 160), 54, '300px → 3 nhãn → bước ceil(160/3)');
  assert.equal(relAxisStep(90, 10), 5, '90px → tối thiểu 2 nhãn → bước 5');
  assert.equal(relAxisStep(0, 160), 80, 'chiều rộng 0 → 2 nhãn');
  assert.equal(relAxisStep(722, 0), 1, 'không có nến → bước 1');
  assert.equal(relAxisStep(722, 1), 1);
  assert.equal(relAxisStep(undefined, 10), 5, 'thiếu chiều rộng → dùng tối thiểu 2 nhãn, không gây lỗi');
});

test('createRelTimeHooks: drawTimeAxis(L) nhận layout trước — không ném plotW lỗi và vẽ nhãn tương đối', () => {
  const api = makeChartApi();
  const hooks = createRelTimeHooks(api, { signalIndex: () => 100 });
  assert.doesNotThrow(() => hooks.drawTimeAxis(LAYOUT), 'gọi đúng quy ước chart.js phải không ném lỗi');
  const labels = api.ctx.calls.fillText;
  assert.ok(labels.length > 0, 'phải vẽ ít nhất một nhãn');
  assert.ok(labels.includes('−60'), 'nhãn tương đối −60 phải xuất hiện');
  assert.ok(labels.includes('0'), 'nhãn 0 tại nến tín hiệu');
  assert.ok(labels.includes('+20'), 'nhãn dương sau nến tín hiệu');
  assert.ok(!labels.some((t) => /^\d{2}\/\d{2}/.test(t)), 'không được vẽ ngày tháng trước khi chốt');
});

test('createRelTimeHooks: drawReadout(L, idx) nhận layout trước, đọc bar từ chartApi.bars', () => {
  const bars = [];
  for (let i = 0; i < 160; i++) bars.push({ t: 1000 + i, o: 2000, h: 2005, l: 1995, c: 2002, v: 10 });
  const api = makeChartApi(bars);
  const hooks = createRelTimeHooks(api, { signalIndex: () => 100 });
  assert.doesNotThrow(() => hooks.drawReadout(LAYOUT, 100));
  const labels = api.ctx.calls.fillText;
  assert.ok(labels.some((t) => t.startsWith('Nến 0')), 'nhãn "Nến 0" cho nến tín hiệu');
  assert.ok(labels.some((t) => t.startsWith('O ')), 'dải đọc số có giá mở');
  assert.doesNotThrow(() => hooks.drawReadout(LAYOUT, 999), 'index ngoài dãy không ném lỗi');
});

test('createRelTimeHooks: đầu vào thiếu/không hợp lệ thì bỏ qua vẽ, không ném lỗi', () => {
  const api = makeChartApi();
  const hooks = createRelTimeHooks(api, { signalIndex: () => 0 });
  assert.doesNotThrow(() => hooks.drawTimeAxis(null));
  assert.doesNotThrow(() => hooks.drawTimeAxis(undefined));
  assert.doesNotThrow(() => hooks.drawTimeAxis({}));
  assert.doesNotThrow(() => hooks.drawReadout(null, 0));
  assert.doesNotThrow(() => hooks.drawReadout(LAYOUT, 0));
  assert.doesNotThrow(() => createRelTimeHooks(null).drawTimeAxis(LAYOUT));
});

test('relLabel phối hợp signalIndex: nhãn tương đối dùng dấu trừ hiển thị', () => {
  assert.equal(relLabel(40, 100), '−60');
  assert.equal(relLabel(100, 100), '0');
  assert.equal(relLabel(103, 100), '+3');
});

/* ---- S4: câu "đọc đúng mẫu nhưng lệnh vẫn thua" theo thống kê thật ---- */

test('fmtInt: số đếm kiểu Việt Nam với dấu chấm hàng nghìn', () => {
  assert.equal(fmtInt(2582), '2.582');
  assert.equal(fmtInt(120), '120');
  assert.equal(fmtInt(1234567), '1.234.567');
  assert.equal(fmtInt(0), '0');
  assert.equal(fmtInt('x'), 'x');
});

test('patternEdge: chênh lệch win_pct − baseline_win_pct; null khi thiếu số liệu', () => {
  approx(patternEdge({ win_pct: 55.5, baseline_win_pct: 48.2 }), 7.3, 1e-9);
  approx(patternEdge({ win_pct: 40, baseline_win_pct: 52 }), -12, 1e-9);
  assert.equal(patternEdge({ win_pct: 40 }), null, 'thiếu baseline');
  assert.equal(patternEdge({ baseline_win_pct: 52 }), null, 'thiếu win_pct');
  assert.equal(patternEdge({ win_pct: '', baseline_win_pct: 52 }), null, "chuỗi rỗng không tính thành 0");
  assert.equal(patternEdge(null), null);
});

test('patternLossNote: chênh lệch < 3 điểm — đừng dồn niềm tin vào riêng hình mẫu', () => {
  const below = patternLossNote({ n: 2582, win_pct: 49, baseline_win_pct: 48 });
  assert.ok(below.includes('đọc đúng mẫu theo sách nhưng lệnh vẫn thua'), below);
  assert.ok(below.includes('không thắng nhiều hơn vào lệnh ngẫu nhiên'), below);
  assert.ok(below.includes('đừng dồn niềm tin vào riêng hình mẫu'), below);

  const equal = patternLossNote({ n: 100, win_pct: 50, baseline_win_pct: 50 });
  assert.ok(equal.includes('không thắng nhiều hơn vào lệnh ngẫu nhiên'), equal);

  const worse = patternLossNote({ n: 100, win_pct: 40, baseline_win_pct: 52 });
  assert.ok(worse.includes('không thắng nhiều hơn vào lệnh ngẫu nhiên'), worse);

  assert.ok(patternLossNote(null).includes('không thắng nhiều hơn'), 'thiếu thống kê vẫn phải cảnh báo');
  assert.ok(patternLossNote({ n: 100, win_pct: 51 }).includes('không thắng nhiều hơn'), 'thiếu baseline vẫn phải cảnh báo');
});

test('patternLossNote: chênh lệch ≥ 3 điểm — nêu mức nhỉnh và nhắc vẫn thua đa số lệnh', () => {
  const note = patternLossNote({ n: 2582, win_pct: 44.5, baseline_win_pct: 38.2 });
  assert.ok(note.includes('6,3 điểm phần trăm'), note);
  assert.ok(note.includes('44,5%'), note);
  assert.ok(note.includes('38,2%'), note);
  assert.ok(note.includes('thua đa số lệnh'), note);

  const strong = patternLossNote({ n: 500, win_pct: 58, baseline_win_pct: 50 });
  assert.ok(strong.includes('8 điểm phần trăm'), strong);
  assert.ok(!strong.includes('thua đa số lệnh'), 'win ≥ 50% thì không được nói "thua đa số lệnh"');
  assert.ok(strong.includes('không bảo đảm nó thắng mỗi lần'), strong);
});

test('patternLossNote: ngưỡng đúng 3 điểm phần trăm', () => {
  const at2_9 = patternLossNote({ n: 100, win_pct: 50.9, baseline_win_pct: 48 });
  assert.ok(at2_9.includes('không thắng nhiều hơn vào lệnh ngẫu nhiên'), '2,9 điểm → cảnh báo');
  const at3 = patternLossNote({ n: 100, win_pct: 51, baseline_win_pct: 48 });
  assert.ok(at3.includes('3 điểm phần trăm'), 'đúng 3 điểm → nêu mức nhỉnh');
});
