import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  buildAnalysisPayload,
  localInputToEpoch,
  epochToLocalInput,
  toEpoch,
  applyMacroAuto,
  mergeChangePoints,
  countryLabel,
} from '../../app/static/js/pages/analysis.js';

test('buildAnalysisPayload: luôn có timeframe, không còn seed và source (hợp đồng V2)', () => {
  const payload = buildAnalysisPayload({ timeframe: 'H1' });
  assert.deepEqual(payload, { timeframe: 'H1' });
  assert.ok(!('seed' in payload), 'seed phải bị bỏ khỏi hợp đồng');
  assert.ok(!('source' in payload), 'source phải bị bỏ khỏi hợp đồng');
  assert.ok(!('bars' in payload), 'bars không được gửi');
});

test('buildAnalysisPayload: gửi at khi có thời điểm, bỏ khi null/0/rỗng', () => {
  const withAt = buildAnalysisPayload({ timeframe: 'H1', at: 1735689600 });
  assert.deepEqual(withAt, { timeframe: 'H1', at: 1735689600 });
  const empty = buildAnalysisPayload({ timeframe: 'H1', at: null });
  assert.ok(!('at' in empty), 'at null = mới nhất, không gửi at');
  const zero = buildAnalysisPayload({ timeframe: 'H1', at: 0 });
  assert.ok(!('at' in zero), 'at 0 không hợp lệ, không gửi');
  const bad = buildAnalysisPayload({ timeframe: 'H1', at: 'abc' });
  assert.ok(!('at' in bad), 'at không đọc được thì bỏ qua');
});

test('buildAnalysisPayload: gửi fundamentals và tạo bản sao riêng', () => {
  const fundamentals = { dxy: 'down', fed: 'dovish' };
  const payload = buildAnalysisPayload({ timeframe: 'M15', fundamentals });
  assert.deepEqual(payload.fundamentals, { dxy: 'down', fed: 'dovish' });
  payload.fundamentals.dxy = 'up';
  assert.equal(fundamentals.dxy, 'down', 'payload phải copy, không tham chiếu ngược');
  assert.ok(!('fundamentals' in buildAnalysisPayload({ timeframe: 'H1', fundamentals: null })));
  assert.ok(
    !('fundamentals' in buildAnalysisPayload({ timeframe: 'H1', fundamentals: [1, 2] })),
    'fundamentals mảng thì bỏ qua'
  );
});

test('buildAnalysisPayload: two nút Áp dụng và Chạy phân tích tạo cùng một payload', () => {
  const st = {
    timeframe: 'H1',
    at: 1735689600,
    fundamentals: { fed: 'dovish', dxy: 'down', real_yield: 'down', geopolitics: 'high', cb_buying: 'normal' },
  };
  const fromApply = buildAnalysisPayload(st);
  const fromRun = buildAnalysisPayload(st);
  assert.deepEqual(fromApply, fromRun);
});

test('toEpoch: nhận epoch giây, mili-giây và chuỗi ISO', () => {
  assert.equal(toEpoch(1735689600), 1735689600, '2025-01-01T00:00Z');
  assert.equal(toEpoch(1735689600000), 1735689600, 'ms → giây');
  assert.equal(toEpoch('2025-01-01T00:00:00Z'), 1735689600);
  assert.equal(toEpoch('2024-12-31T00:00:00Z'), 1735603200);
  assert.equal(toEpoch('1735689600'), 1735689600);
  assert.equal(toEpoch(null), null);
  assert.equal(toEpoch(''), null);
  assert.equal(toEpoch('khong-phai-thoi-gian'), null);
});

test('localInputToEpoch: hiểu giá trị nhập là giờ Việt Nam (UTC+7)', () => {
  // "2024-12-31T07:00" giờ VN = 2024-12-31T00:00Z.
  assert.equal(localInputToEpoch('2024-12-31T07:00'), 1735603200);
  assert.equal(localInputToEpoch('2024-12-31T07:00:00'), 1735603200);
  assert.equal(localInputToEpoch(''), null);
  assert.equal(localInputToEpoch('31/12/2024 07:00'), null);
  assert.equal(localInputToEpoch('2024-12-31'), null);
});

test('epochToLocalInput: vòng quay qua lại với localInputToEpoch', () => {
  const input = '2013-04-12T19:00';
  const epoch = localInputToEpoch(input);
  assert.equal(epochToLocalInput(epoch), input);
  assert.equal(epochToLocalInput(null), '');
  assert.equal(epochToLocalInput('x'), '');
});

test('applyMacroAuto: tự điền real_yield/dxy/fed kèm số và ngày, giữ geopolitics/cb_buying', () => {
  const current = { real_yield: 'flat', dxy: 'flat', fed: 'neutral', geopolitics: 'high', cb_buying: 'normal' };
  const { values, notes } = applyMacroAuto(current, {
    real_yield: { dir: 'down', value: 1.85, change: -0.12, date: '2026-11-01' },
    dxy: { dir: 'up', value: 108.42, change: 1.2, date: '2026-11-01' },
    fed: { dir: 'dovish', rate: 4.25, last_change: -0.25, date: '2026-12-10' },
  });
  assert.equal(values.real_yield, 'down');
  assert.equal(values.dxy, 'up');
  assert.equal(values.fed, 'dovish');
  assert.equal(values.geopolitics, 'high', 'không có tự động, giữ nguyên');
  assert.equal(values.cb_buying, 'normal');
  assert.equal(notes.length, 3);
  assert.ok(notes[0].includes('1,85'), 'ghi số kiểu Việt Nam');
  assert.ok(notes[0].includes('01/11/2026'), 'ghi ngày số liệu kiểu Việt Nam');
  assert.ok(notes[1].includes('108,42'));
  assert.ok(notes[2].includes('4,25%'));
  assert.ok(notes[2].includes('−0,25'), 'last_change là mức đổi điểm, hiện dạng số');
  assert.ok(notes[2].includes('10/12/2026'), 'ngày số liệu lấy từ trường date');
});

test('applyMacroAuto: không đè khóa người dùng tự chỉnh; không có macro_auto thì nguyên trạng', () => {
  const current = { real_yield: 'up', dxy: 'flat', fed: 'hawkish', geopolitics: 'normal', cb_buying: 'weak' };
  const { values, notes } = applyMacroAuto(
    current,
    {
      real_yield: { dir: 'down', value: 1, change: -1, date: '2026-01-01' },
      fed: { dir: 'dovish', rate: 4, last_change: '2026-02-01', date: '2026-02-01' },
    },
    { real_yield: true }
  );
  assert.equal(values.real_yield, 'up', 'người dùng đã chọn → không đè');
  assert.equal(values.fed, 'dovish');
  assert.equal(notes.length, 2, 'vẫn ghi chú để người dùng biết');
  const none = applyMacroAuto(current, null);
  assert.deepEqual(none.values, current);
  assert.deepEqual(none.notes, []);
});

test('applyMacroAuto: ghi chú nói rõ mức đổi tính so với 20 số liệu trước', () => {
  const { notes } = applyMacroAuto(
    { real_yield: 'flat', dxy: 'flat', fed: 'neutral', geopolitics: 'normal', cb_buying: 'normal' },
    { real_yield: { dir: 'up', value: 2.1, change: 0.3, date: '2026-12-01' } }
  );
  assert.equal(notes.length, 1);
  assert.ok(notes[0].includes('so với 20 số liệu trước'), notes[0]);
  assert.ok(notes[0].includes('01/12/2026'), 'ngày số liệu dd/mm/yyyy');
});

/* ---- change_points: số liệu "so với 20 số liệu trước" do máy chủ trả ---- */

test('mergeChangePoints: change/date hợp lệ từ máy chủ đè macro_auto; thiếu thì giữ nguyên', () => {
  const macroAuto = {
    real_yield: { dir: 'up', value: 2.0, change: 0.3, date: '2026-12-01' },
    dxy: { dir: 'down', value: 105.1, change: -1.2, date: '2026-12-01' },
  };
  const merged = mergeChangePoints(macroAuto, {
    real_yield: { change: 0.45, date: '2026-12-10' },
    dxy: { change: 'không hợp lệ' },
    fed: { change: -0.25, date: '2026-12-11' },
  });
  assert.equal(merged.real_yield.change, 0.45, 'change hợp lệ được đè');
  assert.equal(merged.real_yield.date, '2026-12-10');
  assert.equal(merged.real_yield.value, 2.0, 'giá trị gốc giữ nguyên');
  assert.equal(merged.dxy.change, -1.2, 'change không hợp lệ không đè');
  assert.equal(merged.fed.change, -0.25, 'nhánh thiếu trong macro_auto cũng được bổ sung');
  assert.deepEqual(mergeChangePoints(macroAuto, null), macroAuto, 'không có change_points → nguyên trạng');
  assert.deepEqual(mergeChangePoints(macroAuto, [1, 2]), macroAuto, 'change_points mảng bị bỏ qua');
  assert.deepEqual(mergeChangePoints(null, { real_yield: { change: 1 } }).real_yield.change, 1);
});

test('countryLabel: country_name ưu tiên, fallback bảng mã phổ biến, mã lạ giữ nguyên', () => {
  assert.equal(countryLabel({ country: 'US' }), 'Mỹ');
  assert.equal(countryLabel({ country: 'EU' }), 'Khu vực euro');
  assert.equal(countryLabel({ country: 'GB' }), 'Anh');
  assert.equal(countryLabel({ country: 'us', country_name: 'Hoa Kỳ' }), 'Hoa Kỳ');
  assert.equal(countryLabel({ country: 'ZA' }), 'ZA');
  assert.equal(countryLabel({ country: '' }), '');
  assert.equal(countryLabel(null), '');
  assert.equal(countryLabel('US'), '');
});
