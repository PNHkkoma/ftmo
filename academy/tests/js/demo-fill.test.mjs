import { test } from 'node:test';
import assert from 'node:assert/strict';
import { expectedFill } from '../../app/static/js/pages/demo.js';
import { PaperAccount } from '../../app/static/js/sim-engine.js';

function approx(actual, expected, eps = 1e-9, msg = '') {
  assert.ok(
    Math.abs(actual - expected) <= eps,
    `${msg} kỳ vọng ${expected}, thực tế ${actual}`
  );
}

test('expectedFill: Mua khớp ở ask = close + spread/2 + trượt giá, Bán ở bid = close − spread/2 − trượt giá', () => {
  approx(expectedFill('buy', 2700, 0.35, 0.05), 2700.225);
  approx(expectedFill('sell', 2700, 0.35, 0.05), 2699.775);
  approx(expectedFill('buy', 2600, 6, 0), 2603, 1e-9, 'spread giãn x20: TP 2602 sẽ thấp hơn giá khớp');
  assert.equal(expectedFill('buy', 0, 1, 0), null);
  assert.equal(expectedFill('buy', 'x', 0, 0), null);
  assert.equal(expectedFill('sell', -5, 0, 0), null);
});

test('expectedFill trùng đúng giá mở lệnh thực tế của PaperAccount', () => {
  for (const side of ['buy', 'sell']) {
    const acc = new PaperAccount({ balance: 10000, leverage: 100 });
    const fill = expectedFill(side, 2600, 6, 0.2);
    const pos = acc.open({ side, lots: 0.1, price: 2600, spread: 6, slippage: 0.2 });
    approx(pos.openPrice, fill, 1e-9, `giá khớp ${side} phải trùng expectedFill`);
  }
});

test('D03: lot theo rủi ro tính từ giá khớp dự kiến, không vượt 2% khi có spread/trượt giá', () => {
  const balance = 10000;
  const close = 2700;
  const spread = 0.35;
  const slippage = 0.05;
  const sl = 2690;
  const fill = expectedFill('buy', close, spread, slippage);
  approx(fill, 2700.225, 1e-9, 'giá khớp dự kiến phải gồm spread và trượt giá');
  const dist = Math.abs(fill - sl);
  const rawLots = (0.02 * balance) / (dist * 100);
  const lots = Math.max(0.01, Math.floor(rawLots * 100) / 100);
  assert.ok(lots < rawLots, `lot phải làm tròn XUỐNG (raw ${rawLots}, lot ${lots})`);
  approx(lots, 0.19, 1e-9, '0.19559… làm tròn xuống 0,19');
  const acc = new PaperAccount({ balance, leverage: 100 });
  acc.open({ side: 'buy', lots, price: close, spread, slippage, sl });
  assert.equal(acc.stats.errors.riskOver2, 0, 'không được bị phạt lỗi kỷ luật rủi ro vượt 2%');
  const risk = Math.abs(fill - sl) * 100 * lots;
  assert.ok(risk <= 0.02 * balance + 1e-9, `rủi ro ${risk} phải ≤ 2% số dư (200)`);
});

test('D03: lot theo rủi ro vẫn ≤ 2% với spread giãn cực lớn (tình huống x20)', () => {
  const balance = 10000;
  const close = 2600;
  const spread = 6;
  const slippage = 0.5;
  const sl = 2580;
  const fill = expectedFill('sell', close, spread, slippage);
  const dist = Math.abs(fill - sl);
  const rawLots = (0.02 * balance) / (dist * 100);
  const lots = Math.max(0.01, Math.floor(rawLots * 100) / 100);
  const acc = new PaperAccount({ balance, leverage: 100 });
  acc.open({ side: 'sell', lots, price: close, spread, slippage, sl });
  assert.equal(acc.stats.errors.riskOver2, 0);
  const risk = Math.abs(fill - sl) * 100 * lots;
  assert.ok(risk <= 0.02 * balance + 1e-9, `rủi ro ${risk} phải ≤ 2% số dư (200)`);
});
