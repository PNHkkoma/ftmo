import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  GRAMS_PER_OZ,
  GRAMS_PER_LUONG,
  GRAMS_PER_CHI,
  toGrams,
  toOz,
  convertGold,
  usdOzToVndPerLuong,
  vndPerLuongToUsdOz,
  holdingBasisUsdOz,
  holdingPnl,
  tradeResult,
  journalStats,
  fmt2,
  fmtPct,
  fmtR,
  fmtVnd,
  fmtSignedUsd,
  holdingsSumText,
} from '../../app/static/js/pages/track.js';

function approx(actual, expected, eps = 1e-9, msg = '') {
  assert.ok(
    Math.abs(actual - expected) <= eps,
    `${msg} kỳ vọng ${expected}, thực tế ${actual}`
  );
}

function approxRel(actual, expected, rel = 1e-9, msg = '') {
  assert.ok(
    Math.abs(actual - expected) <= rel * Math.max(1, Math.abs(expected)),
    `${msg} kỳ vọng ${expected}, thực tế ${actual}`
  );
}

test('Hằng số quy đổi: 1 lượng = 37,5 g; 1 chỉ = 3,75 g; 1 oz = 31,1035 g', () => {
  approx(GRAMS_PER_LUONG, 37.5, 1e-12);
  approx(GRAMS_PER_CHI, 3.75, 1e-12);
  approx(GRAMS_PER_OZ, 31.1035, 1e-12);
  approx(GRAMS_PER_LUONG / GRAMS_PER_CHI, 10, 1e-12, '1 lượng = 10 chỉ');
});

test('toGrams/toOz quy đổi đúng giữa các đơn vị', () => {
  approx(toGrams(1, 'luong'), 37.5, 1e-12);
  approx(toGrams(10, 'chi'), 37.5, 1e-12);
  approx(toGrams(2, 'oz'), 62.207, 1e-12);
  approx(toGrams(5, 'gram'), 5, 1e-12);
  approx(toOz(1, 'luong'), 37.5 / 31.1035, 1e-12);
  approx(toOz(1, 'chi'), 3.75 / 31.1035, 1e-12);
  approx(toOz(1, 'oz'), 1, 1e-12);
  assert.ok(Number.isNaN(toGrams(1, 'khong_co')));
  assert.ok(Number.isNaN(toOz('abc', 'luong')));
});

test('convertGold trả đủ oz, lượng, chỉ, gram', () => {
  const c = convertGold(1, 'luong');
  approxRel(c.gram, 37.5);
  approxRel(c.oz, 37.5 / 31.1035);
  approxRel(c.luong, 1);
  approxRel(c.chi, 10);
  assert.equal(convertGold('x', 'luong'), null);
  assert.equal(convertGold(1, 'sai'), null);
});

test('Quy đổi USD/oz <-> VND/lượng hai chiều qua tỷ giá', () => {
  const fx = 26000;
  const vndLuong = usdOzToVndPerLuong(3600, fx);
  approxRel(vndLuong, (3600 / 31.1035) * 37.5 * 26000, 1e-12);
  approxRel(vndPerLuongToUsdOz(vndLuong, fx), 3600, 1e-9, 'đổi ngược về USD/oz');
  assert.ok(Number.isNaN(usdOzToVndPerLuong(3600, 0)));
  assert.ok(Number.isNaN(vndPerLuongToUsdOz(3600, -5)));
});

test('holdingBasisUsdOz: giá mua USD/oz giữ nguyên, VND/lượng quy về USD/oz', () => {
  approx(
    holdingBasisUsdOz({ buyUnit: 'usd_oz', buyPrice: 2650, fx: 26000 }),
    2650,
    1e-12
  );
  approxRel(
    holdingBasisUsdOz({ buyUnit: 'vnd_luong', buyPrice: 112500000, fx: 26000 }),
    (112500000 / 37.5 / 26000) * 31.1035,
    1e-12
  );
  assert.ok(Number.isNaN(holdingBasisUsdOz({ buyUnit: 'vnd_luong', buyPrice: 112500000, fx: null })));
  assert.ok(Number.isNaN(holdingBasisUsdOz(null)));
});

test('holdingPnl: lãi/lỗ USD theo quy đổi oz, lãi/lỗ VND theo tỷ giá hiện tại', () => {
  const h = { unit: 'luong', qty: 1, buyUnit: 'vnd_luong', buyPrice: 112500000, fx: 26000 };
  const price = 3600;
  const fxNow = 26000;
  const r = holdingPnl(h, price, fxNow);
  const qtyOz = 37.5 / 31.1035;
  const basis = (112500000 / 37.5 / 26000) * 31.1035;
  approxRel(r.qtyOz, qtyOz, 1e-12);
  approxRel(r.basisUsdOz, basis, 1e-12);
  approxRel(r.pnlUsd, (price - basis) * qtyOz, 1e-9);
  approxRel(r.pnlVnd, (price - basis) * qtyOz * 26000, 1e-9);
  assert.equal(holdingPnl(h, null, fxNow), null);
  assert.equal(holdingPnl({ unit: 'luong', qty: 1, buyUnit: 'vnd_luong', buyPrice: -1, fx: 26000 }, price, fxNow), null);
});

test('tradeResult: lãi/lỗ theo 1 lot = 100 oz, R theo khoảng cách vào–SL', () => {
  const buy = tradeResult({ side: 'buy', lots: 1, entry: 2000, exit: 2020, sl: 1990 });
  approx(buy.pnl, 2000, 1e-9);
  approx(buy.risk, 1000, 1e-9);
  approx(buy.r, 2, 1e-9);
  assert.equal(buy.win, true);

  const sell = tradeResult({ side: 'sell', lots: 0.5, entry: 2000, exit: 1980, sl: 2010 });
  approx(sell.pnl, 1000, 1e-9);
  approx(sell.risk, 500, 1e-9);
  approx(sell.r, 2, 1e-9);

  const noSl = tradeResult({ side: 'buy', lots: 1, entry: 2000, exit: 2050, sl: null });
  approx(noSl.pnl, 5000, 1e-9);
  assert.equal(noSl.risk, null);
  assert.equal(noSl.r, null);

  const breakeven = tradeResult({ side: 'buy', lots: 1, entry: 2000, exit: 2000, sl: 1990 });
  approx(breakeven.pnl, 0, 1e-9);
  assert.equal(breakeven.win, false);

  assert.equal(tradeResult(null), null);
  assert.equal(tradeResult({ side: 'buy', lots: 0, entry: 2000, exit: 2010, sl: null }), null);
  assert.equal(tradeResult({ side: 'buy', lots: 1, entry: 'x', exit: 2010, sl: null }), null);
});

test('journalStats: tỷ lệ thắng, R trung bình, expectancy, drawdown, equity theo thứ tự ngày', () => {
  const trades = [
    { id: 'a', date: '2026-01-03', side: 'buy', lots: 1, entry: 2000, exit: 2020, sl: 1990, note: '' },
    { id: 'b', date: '2026-01-01', side: 'buy', lots: 1, entry: 2000, exit: 1900, sl: 2050, note: '' },
    { id: 'c', date: '2026-01-02', side: 'sell', lots: 0.5, entry: 2000, exit: 1980, sl: 2010, note: '' },
  ];
  const st = journalStats(trades);
  assert.equal(st.count, 3);
  assert.equal(st.wins, 2);
  assert.equal(st.losses, 1);
  assert.equal(st.breakeven, 0);
  approx(st.winRate, (2 / 3) * 100, 1e-9);
  approx(st.totalPnl, 2000 - 10000 + 1000, 1e-9);
  approx(st.expectancy, -7000 / 3, 1e-9);
  approx(st.avgR, (2 - 2 + 2) / 3, 1e-9);
  assert.equal(st.equity.length, 4);
  approx(st.equity[0].equity, 0, 1e-9);
  approx(st.equity[1].equity, -10000, 1e-9, 'lệnh ngày 01/01 trước');
  approx(st.equity[2].equity, -9000, 1e-9);
  approx(st.equity[3].equity, -7000, 1e-9);
  approx(st.maxDrawdown, 10000, 1e-9, 'peak 0, đáy -10000');
});

test('journalStats: drawdown tính từ đỉnh equity mới nhất', () => {
  const trades = [
    { id: 'a', date: '2026-01-01', side: 'buy', lots: 1, entry: 2000, exit: 2100, sl: 1990, note: '' },
    { id: 'b', date: '2026-01-02', side: 'sell', lots: 1, entry: 2100, exit: 2050, sl: 2120, note: '' },
    { id: 'c', date: '2026-01-03', side: 'buy', lots: 1, entry: 2050, exit: 2020, sl: 2070, note: '' },
  ];
  const st = journalStats(trades);
  approx(st.totalPnl, 10000 + 5000 - 3000, 1e-9);
  approx(st.maxDrawdown, 3000, 1e-9, 'đỉnh 15000, đáy 12000');
  approx(st.winRate, (2 / 3) * 100, 1e-9);
});

test('journalStats: danh sách rỗng trả giá trị an toàn', () => {
  const st = journalStats([]);
  assert.equal(st.count, 0);
  assert.equal(st.wins, 0);
  assert.equal(st.losses, 0);
  assert.equal(st.winRate, 0);
  assert.equal(st.avgR, null);
  assert.equal(st.expectancy, 0);
  assert.equal(st.totalPnl, 0);
  assert.equal(st.maxDrawdown, 0);
  assert.equal(st.equity.length, 1);
  approx(st.equity[0].equity, 0, 1e-12);
  assert.equal(journalStats(null).count, 0);
});

test('journalStats: lệnh hòa vốn không tính là thắng', () => {
  const st = journalStats([
    { id: 'a', date: '2026-01-01', side: 'buy', lots: 1, entry: 2000, exit: 2000, sl: 1990, note: '' },
    { id: 'b', date: '2026-01-02', side: 'buy', lots: 1, entry: 2000, exit: 2020, sl: null, note: '' },
  ]);
  assert.equal(st.count, 2);
  assert.equal(st.wins, 1);
  assert.equal(st.losses, 0);
  assert.equal(st.breakeven, 1);
  approx(st.winRate, 50, 1e-9);
  approx(st.avgR, 0, 1e-9, 'chỉ lệnh có SL được tính R; lệnh hòa vốn có R = 0');
});

test('Định dạng: giá trị null/undefined/rỗng hiển thị dấu gạch ngang thay vì số 0', () => {
  for (const rong of [null, undefined, '']) {
    assert.equal(fmt2(rong), '—', `fmt2(${String(rong)})`);
    assert.equal(fmtPct(rong), '—', `fmtPct(${String(rong)})`);
    assert.equal(fmtR(rong), '—', `fmtR(${String(rong)})`);
    assert.equal(fmtVnd(rong), '—', `fmtVnd(${String(rong)})`);
    assert.equal(fmtSignedUsd(rong), '—', `fmtSignedUsd(${String(rong)})`);
  }
  assert.equal(fmt2('abc'), '—', 'chuỗi không phải số cũng trả —');
});

test('Định dạng: giá trị hợp lệ vẫn hiển thị đúng (vi-VN)', () => {
  assert.equal(fmt2(1.5), '1,50');
  assert.equal(fmtPct(66.666), '66,7%');
  assert.equal(fmtR(0), '+0,00', 'R đúng bằng 0 (có SL, hòa vốn) vẫn là +0,00');
  assert.equal(fmtR(2), '+2,00');
  assert.equal(fmtR(-1.5), '-1,50');
  assert.equal(fmtVnd(112500000), '112.500.000 VND');
  assert.equal(fmtSignedUsd(1000), '+1.000,00 USD');
  assert.equal(fmtSignedUsd(-500), '-500,00 USD');
  assert.equal(fmtSignedUsd(0), '0,00 USD');
});

test('Định dạng: lệnh không có SL hiển thị R là — (không phải +0,00)', () => {
  const noSl = tradeResult({ side: 'sell', lots: 0.5, entry: 2700, exit: 2680, sl: null });
  assert.equal(noSl.r, null);
  assert.equal(fmtR(noSl.r), '—');
  const withSl = tradeResult({ side: 'sell', lots: 0.5, entry: 2700, exit: 2660, sl: 2720 });
  approx(withSl.r, 2, 1e-9);
  assert.equal(fmtR(withSl.r), '+2,00');
});

test('V3-01: dòng tổng có tỷ giá hợp lệ thì nối thêm phần (≈ ... VND)', () => {
  const txt = holdingsSumText({ totalOz: 1.2062, pnlUsd: 100, pnlVnd: 2600000 });
  assert.ok(txt.includes('Tổng: 1,21 oz'), `phải có tổng oz (thực tế: ${txt})`);
  assert.ok(txt.includes('lượng'), `phải có tổng lượng (thực tế: ${txt})`);
  assert.ok(txt.includes('+100,00 USD'), `phải có lãi/lỗ USD (thực tế: ${txt})`);
  assert.ok(txt.includes('(≈ 2.600.000 VND)'), `phải nối phần quy VND khi có tỷ giá (thực tế: ${txt})`);
});

test('V3-01: dòng tổng thiếu tỷ giá thì KHÔNG hiện "(≈ 0 VND)"', () => {
  const txt = holdingsSumText({ totalOz: 1.2062, pnlUsd: 100, pnlVnd: null });
  assert.ok(txt.includes('+100,00 USD'), `vẫn phải hiện lãi/lỗ USD (thực tế: ${txt})`);
  assert.ok(!txt.includes('VND)'), `không được nối phần (≈ ... VND) khi thiếu tỷ giá (thực tế: ${txt})`);
  assert.ok(!txt.includes('0 VND'), `không được hiện 0 VND khi thiếu tỷ giá (thực tế: ${txt})`);
});

test('V3-01: dòng tổng chưa có giá thì chỉ hiện tổng oz/lượng, không hiện lãi/lỗ', () => {
  const txt = holdingsSumText({ totalOz: 1.2062, pnlUsd: null, pnlVnd: null });
  assert.ok(txt.includes('Tổng: 1,21 oz'));
  assert.ok(txt.includes('lượng'));
  assert.ok(!txt.includes('Lãi/lỗ'), `không được hiện phần lãi/lỗ khi chưa có giá (thực tế: ${txt})`);
  assert.ok(!txt.includes('0 VND'));
  const rong = holdingsSumText({ totalOz: 0, pnlUsd: null, pnlVnd: null });
  assert.ok(rong.includes('Tổng: 0,00 oz'), `danh mục rỗng vẫn hiện dòng tổng 0 (thực tế: ${rong})`);
});
