import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PaperAccount } from '../../app/static/js/sim-engine.js';

function approx(actual, expected, eps = 1e-6, msg = '') {
  assert.ok(
    Math.abs(actual - expected) <= eps,
    `${msg} kỳ vọng ${expected}, thực tế ${actual}`
  );
}

test('Lệnh mua khớp ở ask = close + spread/2 + trượt giá', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const pos = acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0.4, slippage: 0.2 });
  approx(pos.openPrice, 2000.4);
  approx(pos.margin, (2000.4 * 100 * 1) / 100);
  approx(acc.marginUsed, 2000.4);
  assert.equal(acc.positions.length, 1);
});

test('Lệnh bán khớp ở bid = close − spread/2 − trượt giá', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const pos = acc.open({ side: 'sell', lots: 1, price: 2000, spread: 0.4, slippage: 0.2 });
  approx(pos.openPrice, 1999.6);
});

test('Margin theo quy ước: giá × 100 × lot / đòn bẩy', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 200 });
  const pos = acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 });
  approx(pos.margin, (2000 * 100 * 1) / 200);
  approx(acc.marginUsed, 1000);
});

test('Lãi/lỗ mua = (giá đóng − giá mở) × 100 × lot', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const pos = acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 });
  const pnl = acc.close(pos.id, 2010);
  approx(pnl, 1000);
  approx(acc.balance, 11000);
});

test('Lãi/lỗ bán ngược chiều và tính spread khi đóng lệnh', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const pos = acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0.4 });
  const pnl = acc.close(pos.id, 2000, { spread: 0.4 });
  approx(pnl, -40);
  approx(acc.balance, 9960);
});

test('Bán lãi khi giá giảm', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const pos = acc.open({ side: 'sell', lots: 1, price: 2000, spread: 0 });
  const pnl = acc.close(pos.id, 1980);
  approx(pnl, 2000);
  approx(acc.balance, 12000);
});

test('Equity, margin level và free margin theo giá hiện tại', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0.4 });
  acc.mark(2000, 0.4);
  approx(acc.floatingPnlTotal, -40);
  approx(acc.equity, 9960);
  const level = acc.marginLevel;
  assert.ok(Math.abs(level - (9960 / 2000.2) * 100) < 1e-6);
  approx(acc.freeMargin, 9960 - 2000.2);
  acc.mark(2100, 0);
  assert.ok(acc.equity > 10000);
});

test('SL/TP kiểm bằng high/low của nến kế tiếp', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const pos = acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0, sl: 1990, tp: 2020 });
  acc.onBar({ t: 1, o: 2005, h: 2015, l: 1995, c: 2010 });
  assert.equal(acc.positions.length, 1);
  acc.onBar({ t: 2, o: 2010, h: 2025, l: 1985, c: 2022 });
  assert.equal(acc.positions.length, 0);
  assert.equal(acc.closedTrades.length, 1);
  assert.equal(acc.closedTrades[0].reason, 'sl');
  approx(acc.closedTrades[0].closePrice, 1990);
  approx(acc.balance, 9000);
});

test('TP chạm khi chỉ TP được chạm', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0, sl: 1990, tp: 2020 });
  acc.onBar({ t: 1, o: 2005, h: 2021, l: 1995, c: 2018 });
  assert.equal(acc.positions.length, 0);
  assert.equal(acc.closedTrades[0].reason, 'tp');
  approx(acc.closedTrades[0].closePrice, 2020);
  approx(acc.balance, 12000);
});

test('Bán: SL chạm trước TP khi cả hai cùng vượt qua trong một nến', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'sell', lots: 1, price: 2000, spread: 0, sl: 2010, tp: 1980 });
  acc.onBar({ t: 1, o: 2005, h: 2015, l: 1975, c: 2000 });
  assert.equal(acc.closedTrades[0].reason, 'sl');
  approx(acc.closedTrades[0].closePrice, 2010);
  approx(acc.balance, 9000);
});

test('Stop out khi margin level dưới 50%: đóng lệnh lỗ nhất', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 });
  acc.onBar({ t: 1, o: 1950, h: 1960, l: 1900, c: 1905 });
  assert.equal(acc.positions.length, 0);
  assert.equal(acc.closedTrades.length, 1);
  assert.equal(acc.closedTrades[0].reason, 'stopout');
  assert.equal(acc.closedTrades[0].entry_time, null, 'mở lệnh không kèm thời gian thì entry_time null');
  assert.equal(acc.closedTrades[0].exit_time, 1);
  approx(acc.balance, 500);
  assert.equal(acc.marginLevel, null);
});

test('Không đủ margin thì từ chối mở lệnh', () => {
  const acc = new PaperAccount({ balance: 1000, leverage: 100 });
  assert.throws(() => acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 }), /Không đủ margin/);
  assert.equal(acc.positions.length, 0);
});

test('V2-04: lệnh bị từ chối vì thiếu margin không tính lỗi kỷ luật', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  assert.throws(
    () => acc.open({ side: 'buy', lots: 10, price: 2000, spread: 0.4 }),
    /Không đủ margin/,
    '10 lot không đặt SL, thiếu margin'
  );
  assert.throws(
    () => acc.open({ side: 'buy', lots: 10, price: 2000, spread: 0.4, sl: 1990 }),
    /Không đủ margin/,
    '10 lot SL cách 10 USD (rủi ro 10.200 USD > 2%), thiếu margin'
  );
  assert.equal(acc.positions.length, 0);
  const st = acc.stats;
  assert.equal(st.trades, 0);
  assert.equal(st.errors.noSl, 0, 'lệnh không mở được không được cộng lỗi không đặt SL');
  assert.equal(st.errors.riskOver2, 0, 'lệnh không mở được không được cộng lỗi rủi ro vượt 2%');
  assert.equal(st.errors.revenge, 0);
});

test('V2-04: lệnh bán bị từ chối vì thiếu margin cũng không cộng lỗi revenge/noSl', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 0.1, price: 2000, spread: 0, sl: 1990 });
  acc.mark(1980, 0);
  assert.ok(acc.floatingPnlTotal < 0, 'lệnh mua đang lỗ thả nổi');
  assert.throws(() => acc.open({ side: 'sell', lots: 20, price: 1980, spread: 0.4 }), /Không đủ margin/);
  const st = acc.stats;
  assert.equal(st.errors.revenge, 0, 'lệnh không mở được không tính là nhồi lệnh ngược hướng');
  assert.equal(st.errors.noSl, 0);
  assert.equal(st.errors.riskOver2, 0);
  assert.equal(acc.positions.length, 1);
});

test('V2-11: gap mở cửa xuống dưới SL thì lệnh mua khớp ở giá mở cửa (reason "sl" theo hợp đồng)', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0, sl: 1990, tp: 2020, time: 100 });
  acc.onBar({ t: 200, o: 1975, h: 1998, l: 1965, c: 1985 });
  assert.equal(acc.positions.length, 0);
  const t = acc.closedTrades[0];
  assert.equal(t.reason, 'sl');
  assert.equal(t.entry_time, 100, 'entry_time là epoch giờ mở nến vào lệnh');
  assert.equal(t.exit_time, 200, 'exit_time là epoch giờ mở nến đóng lệnh');
  approx(t.closePrice, 1975, 1e-9, 'khớp ở giá mở cửa nến, không phải giá SL 1990');
  approx(acc.balance, 7500);
});

test('V2-11: gap mở cửa lên trên SL thì lệnh bán khớp ở giá mở cửa (reason "sl" theo hợp đồng)', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'sell', lots: 1, price: 2000, spread: 0, sl: 2010, tp: 1980 });
  acc.onBar({ t: 1, o: 2025, h: 2035, l: 2018, c: 2020 });
  assert.equal(acc.positions.length, 0);
  const t = acc.closedTrades[0];
  assert.equal(t.reason, 'sl');
  approx(t.closePrice, 2025, 1e-9, 'khớp ở giá mở cửa nến, không phải giá SL 2010');
  approx(acc.balance, 7500);
});

test('V2-11: SL nhảy giá vẫn cộng spread và trượt giá như đóng lệnh thường', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0, sl: 1990 });
  acc.onBar({ t: 1, o: 1980, h: 1985, l: 1970, c: 1982 }, { spread: 0.4, slippage: 0.2 });
  const t = acc.closedTrades[0];
  assert.equal(t.reason, 'sl');
  approx(t.closePrice, 1980 - 0.2 - 0.2, 1e-9, 'mua: open − spread/2 − trượt giá');
});

test('V2-11: không gap thì lệnh mua vẫn khớp đúng giá SL', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0, sl: 1990 });
  acc.onBar({ t: 1, o: 1999, h: 2005, l: 1985, c: 1992 });
  assert.equal(acc.positions.length, 0);
  const t = acc.closedTrades[0];
  assert.equal(t.reason, 'sl');
  approx(t.closePrice, 1990, 1e-9);
  approx(acc.balance, 9000);
});

test('V2-11: không gap thì lệnh bán vẫn khớp đúng giá SL', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'sell', lots: 1, price: 2000, spread: 0, sl: 2010 });
  acc.onBar({ t: 1, o: 2005, h: 2015, l: 1995, c: 2000 });
  assert.equal(acc.positions.length, 0);
  const t = acc.closedTrades[0];
  assert.equal(t.reason, 'sl');
  approx(t.closePrice, 2010, 1e-9);
  approx(acc.balance, 9000);
});

test('Lỗi kỷ luật: không đặt SL', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 });
  assert.equal(acc.stats.errors.noSl, 1);
});

test('Lỗi kỷ luật: rủi ro vượt 2% số dư mỗi lệnh', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0, sl: 1980 });
  assert.equal(acc.stats.errors.riskOver2, 1);
  acc.open({ side: 'buy', lots: 0.1, price: 2000, spread: 0, sl: 1999 });
  assert.equal(acc.stats.errors.riskOver2, 1);
});

test('Lỗi kỷ luật: nhồi lệnh ngược hướng khi đang lỗ', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 });
  acc.mark(1990);
  acc.open({ side: 'sell', lots: 1, price: 1990, spread: 0 });
  assert.equal(acc.stats.errors.revenge, 1);
  acc.open({ side: 'sell', lots: 1, price: 1990, spread: 0, sl: 2000 });
  assert.equal(acc.stats.errors.revenge, 2);
});

test('Thống kê: số lệnh, tỷ lệ thắng, lãi/lỗ, drawdown lớn nhất', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const p1 = acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0, sl: 1990, tp: 2020 });
  acc.onBar({ t: 1, o: 2010, h: 2025, l: 2005, c: 2020 });
  approx(acc.balance, 12000);
  const p2 = acc.open({ side: 'buy', lots: 1, price: 12000, spread: 0, sl: 11995, tp: 12100 });
  acc.onBar({ t: 2, o: 11999, h: 12001, l: 11990, c: 11995 });
  approx(acc.balance, 11500);
  const st = acc.stats;
  assert.equal(st.trades, 2);
  assert.equal(st.wins, 1);
  assert.equal(st.losses, 1);
  approx(st.winRate, 50);
  approx(st.pnl, 1500);
  approx(st.maxDrawdown, 500);
  approx(acc.closedTrades[0].pnl, 2000);
  approx(acc.closedTrades[1].pnl, -500);
});

test('reset() trả tài khoản về trạng thái ban đầu', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 });
  acc.close(1, 2010);
  acc.reset();
  approx(acc.balance, 10000);
  assert.equal(acc.positions.length, 0);
  assert.equal(acc.closedTrades.length, 0);
  const st = acc.stats;
  assert.equal(st.trades, 0);
  assert.equal(st.errors.noSl, 0);
  assert.equal(st.errors.riskOver2, 0);
  assert.equal(st.errors.revenge, 0);
});

test('Đầu vào không hợp lệ bị từ chối', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  assert.throws(() => acc.open({ side: 'x', lots: 1, price: 2000 }), /buy/);
  assert.throws(() => acc.open({ side: 'buy', lots: 0, price: 2000 }), /Khối lượng/);
  assert.throws(() => acc.open({ side: 'buy', lots: 1, price: -5 }), /Giá/);
  assert.throws(() => acc.close(999, 2000), /Không tìm thấy lệnh/);
  assert.throws(() => acc.onBar({ t: 1, o: 1, h: 2, l: 0, c: -1 }), /Nến/);
});

test('D02: lệnh hòa vốn (pnl = 0) không tính là thắng', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const pos = acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 });
  const pnl = acc.close(pos.id, 2000, { spread: 0 });
  approx(pnl, 0);
  const st = acc.stats;
  assert.equal(st.trades, 1);
  assert.equal(st.wins, 0, 'pnl = 0 không được tính là thắng');
  assert.equal(st.losses, 0);
  assert.equal(st.breakeven, 1);
  approx(st.winRate, 0);
});

test('D02: maxDrawdownPct tính từ đỉnh equity, không từ số dư ban đầu', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const p1 = acc.open({ side: 'buy', lots: 2, price: 2000, spread: 0 });
  acc.close(p1.id, 2100);
  approx(acc.balance, 30000);
  const p2 = acc.open({ side: 'sell', lots: 1.5, price: 2100, spread: 0, sl: 2110 });
  acc.close(p2.id, 2200);
  approx(acc.balance, 15000);
  const st = acc.stats;
  approx(st.maxDrawdown, 15000);
  approx(st.maxDrawdownPct, 50, 1e-9, 'sụt 15000 từ đỉnh 30000 = 50%, không phải 150%');
});

test('V2-01: maxDrawdownPct cập nhật độc lập với maxDrawdown (10.000, lỗ 3.000, thắng lên 100.000, lỗ 5.000)', () => {
  const acc = new PaperAccount({ balance: 10000, leverage: 100 });
  const t1 = acc.open({ side: 'buy', lots: 1, price: 2000, spread: 0 });
  acc.close(t1.id, 1970);
  approx(acc.balance, 7000, 1e-9, 'lỗ 3.000');
  approx(acc.stats.maxDrawdown, 3000, 1e-9);
  approx(acc.stats.maxDrawdownPct, 30, 1e-9, 'sụt 3.000 từ đỉnh 10.000 = 30%');
  const t2 = acc.open({ side: 'buy', lots: 1, price: 1970, spread: 0 });
  acc.close(t2.id, 2900);
  approx(acc.balance, 100000, 1e-9, 'thắng lên 100.000');
  const t3 = acc.open({ side: 'buy', lots: 1, price: 2900, spread: 0 });
  acc.close(t3.id, 2850);
  approx(acc.balance, 95000, 1e-9, 'lỗ 5.000');
  const st = acc.stats;
  approx(st.maxDrawdown, 5000, 1e-9, '5.000 > 3.000 nên maxDrawdown USD tăng lên 5.000');
  approx(
    st.maxDrawdownPct,
    30,
    1e-9,
    'nhịp giảm 5% từ đỉnh 100.000 không được ghi đè con số 30% cũ'
  );
});
