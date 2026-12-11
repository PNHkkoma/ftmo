import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  evaluateTrade,
  suggestLevels,
  emptyDrillStats,
  applyDrillResult,
  typeAccuracy,
  overallAccuracy,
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
