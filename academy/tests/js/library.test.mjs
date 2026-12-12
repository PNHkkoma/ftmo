import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  normalizePatternStats,
  patternHistoryComment,
  relLabel,
  signalTime,
  buildExplainPayload,
  vnDate,
  vnClock,
  vnDateTime,
} from '../../app/static/js/pages/drill.js';
import { normalizeLegendsPayload, normalizeExperiment } from '../../app/static/js/pages/legends.js';
import {
  normalizeEvents,
  fmtPctChange,
  isoToEpoch,
} from '../../app/static/js/pages/events.js';

function approx(actual, expected, eps = 1e-9, msg = '') {
  assert.ok(Math.abs(actual - expected) <= eps, `${msg} kỳ vọng ${expected}, thực tế ${actual}`);
}

/* ---- drill: thống kê lịch sử của mẫu ---- */

const STATS = { n: 120, win_pct: 55.5, avg_r: 0.21, baseline_win_pct: 48.2 };

test('normalizePatternStats: nhận khối stats trực tiếp hoặc lồng theo loại', () => {
  assert.deepEqual(normalizePatternStats(STATS, 'pinbar_support'), STATS);
  assert.deepEqual(normalizePatternStats({ pinbar_support: STATS }, 'pinbar_support'), STATS);
  assert.equal(normalizePatternStats(null, 'x'), null);
  assert.equal(normalizePatternStats({ n: 0, win_pct: 10 }), null, 'n=0 không coi là số liệu');
  assert.equal(normalizePatternStats({}), null);
  const partial = normalizePatternStats({ n: 10, win_pct: 'x' });
  approx(partial.n, 10);
  assert.equal(partial.win_pct, null);
});

test('patternHistoryComment: trung thực — không hơn ngẫu nhiên thì nói thẳng', () => {
  const better = patternHistoryComment(STATS);
  assert.ok(better.includes('120'), 'ghi số lần xuất hiện');
  assert.ok(better.includes('55,5%'), 'phần trăm kiểu Việt Nam');
  assert.ok(better.includes('48,2%'));
  assert.ok(better.includes('cao hơn'), 'thắng hơn ngẫu nhiên → nói cao hơn');

  const worse = patternHistoryComment({ ...STATS, win_pct: 40, baseline_win_pct: 52 });
  assert.ok(worse.includes('THẤP HƠN'), 'thua ngẫu nhiên phải nói thẳng');
  assert.ok(worse.includes('52%'));

  const equal = patternHistoryComment({ ...STATS, win_pct: 50, baseline_win_pct: 50 });
  assert.ok(equal.includes('ngang bằng'));
  assert.ok(patternHistoryComment(null).includes('Chưa có thống kê'));
  assert.ok(patternHistoryComment({ n: 5 }).includes('Chưa có mốc so sánh'), 'thiếu baseline thì nói chưa có mốc');
  assert.ok(
    patternHistoryComment({ ...STATS, baseline_win_pct: null }).includes('Chưa có mốc so sánh'),
    'baseline null không bị tính thành 0%'
  );
});

/* ---- drill: ẩn ngày trước khi chốt ---- */

test('relLabel: số nến tương đối với dấu trừ kiểu hiển thị', () => {
  assert.equal(relLabel(0, 60), '−60');
  assert.equal(relLabel(60, 60), '0');
  assert.equal(relLabel(63, 60), '+3');
});

test('signalTime: ưu tiên d.time, fallback nến tín hiệu; null khi không có thời gian', () => {
  const d = {
    signal_index: 2,
    bars: [
      { t: 100, o: 1, h: 1, l: 1, c: 1 },
      { t: 200, o: 1, h: 1, l: 1, c: 1 },
      { t: 300, o: 1, h: 1, l: 1, c: 1 },
    ],
  };
  assert.equal(signalTime(d), 300, 'không có d.time → lấy nến tín hiệu');
  assert.equal(signalTime({ ...d, time: 100 }), 100, 'd.time ưu tiên');
  assert.equal(signalTime({ bars: [{ o: 1 }] }), null);
  assert.equal(signalTime(null), null);
});

test('buildExplainPayload: đúng hợp đồng POST /api/explain', () => {
  const d = {
    timeframe: 'H1',
    signal_index: 1,
    bars: [
      { t: 1000, o: 2000, h: 2005, l: 1995, c: 2002 },
      { t: 4600, o: 2002, h: 2008, l: 2000, c: 2004 },
    ],
    future: [{ t: 8200, o: 2004, h: 2030, l: 2003, c: 2028 }],
  };
  const trade = { exitIndex: 0, exitPrice: 2030, reason: 'tp', r: 2, win: true };
  const payload = buildExplainPayload(d, 'buy', trade, 1990, 2030);
  assert.deepEqual(payload, {
    timeframe: 'H1',
    side: 'buy',
    entry_time: 4600,
    exit_time: 8200,
    entry: 2004,
    exit: 2030,
    sl: 1990,
    tp: 2030,
    reason: 'tp',
  });
  const ended = buildExplainPayload(d, 'sell', { exitIndex: 0, exitPrice: 1980, reason: 'ket_thuc' }, 2010, 1980);
  assert.equal(ended.reason, 'end', 'ket_thuc → end theo hợp đồng API');
  assert.equal(buildExplainPayload(d, 'stand_aside', trade), null, 'đứng ngoài không có lệnh để giải thích');
  assert.equal(buildExplainPayload(null, 'buy', trade), null);
  assert.equal(buildExplainPayload({ bars: [], future: [] }, 'buy', trade), null, 'thiếu thời gian → null');
});

test('drill: giờ Việt Nam UTC+7 và ghi rõ trong nhãn ngày giờ', () => {
  // 2025-01-01T00:00Z = 07:00 ngày 01/01/2025 giờ Việt Nam.
  assert.equal(vnDate(1735689600), '01/01/2025');
  assert.equal(vnClock(1735689600), '07:00');
  assert.equal(vnDateTime(1735689600), '01/01/2025 07:00 (giờ Việt Nam)');
  assert.equal(vnDateTime('x'), '');
});

/* ---- legends: chuẩn hóa dữ liệu kho huyền thoại ---- */

test('normalizeLegendsPayload: nhận {legends, experiments} hoặc mảng thuần', () => {
  const exp = { sma200: { title: 'SMA 200', rows: [{ label: 'Tổng lời', value: '+120%' }], conclusion: 'Đúng.' } };
  const wrapped = normalizeLegendsPayload({ legends: [{ id: 'a', name: 'A' }], experiments: exp });
  assert.equal(wrapped.legends.length, 1);
  assert.equal(wrapped.experiments.sma200.title, 'SMA 200');
  const plain = normalizeLegendsPayload([{ id: 'b', name: 'B' }]);
  assert.equal(plain.legends.length, 1);
  assert.deepEqual(plain.experiments, {});
  assert.deepEqual(normalizeLegendsPayload(null), { legends: [], experiments: {} });
  assert.deepEqual(normalizeLegendsPayload({ items: [{ id: 'c' }] }).legends.length, 1);
});

test('normalizeLegendsPayload: experiment_result gắn sẵn trên từng mục (hợp đồng /api/legends thật)', () => {
  const result = { title: 'Mua đúng đỉnh 2011 thì sao?', rows: [{ label: 'Tổng lời', value: '+43,8%' }], conclusion: 'Phải chờ 13 năm mới hòa vốn.' };
  const data = [
    { id: 'a', experiment: 'buy_2011', experiment_result: result },
    { id: 'b', experiment: 'broken', experiment_result: null, name: 'B' },
    { id: 'c', name: 'C' },
  ];
  const out = normalizeLegendsPayload(data);
  assert.equal(out.legends.length, 3);
  assert.deepEqual(out.experiments.buy_2011, result, 'kết quả hợp lệ được lập bản đồ theo khóa experiment');
  assert.equal(out.experiments.broken, undefined, 'kết quả null không lập bản đồ');
  const both = normalizeLegendsPayload({ legends: data, experiments: { buy_2011: { title: 'cũ' } } });
  assert.equal(both.experiments.buy_2011.title, 'Mua đúng đỉnh 2011 thì sao?', 'kết quả gắn sẵn đè bản đồ cũ');
});

test('normalizeExperiment: làm sạch rows và conclusion', () => {
  const exp = normalizeExperiment({
    title: 'Phá đỉnh 20 ngày',
    rows: [{ label: 'Số lệnh', value: '210' }, null, { label: '', value: 'x' }, { label: 'Tỷ lệ thắng', value: '38,1%' }],
    conclusion: 'Hệ thống thua nhiều hơn thắng.',
  });
  assert.equal(exp.title, 'Phá đỉnh 20 ngày');
  assert.equal(exp.rows.length, 2, 'bỏ hàng rỗng, giữ hàng có nhãn (kể cả khi thiếu giá trị)');
  assert.equal(exp.rows[0].value, '210');
  assert.equal(exp.conclusion, 'Hệ thống thua nhiều hơn thắng.');
  assert.equal(normalizeExperiment(null), null);
  assert.equal(normalizeExperiment('x'), null);
});

/* ---- events: chuẩn hóa dòng sự kiện ---- */

const RAW_EVENTS = [
  {
    id: 'a',
    from: '2013-04-12T12:00Z',
    to: '2013-04-16T06:00Z',
    kind: 'dong_tien',
    title: 'Cú sập tháng 4/2013',
    body: 'Giá thủng vùng 1.500 USD.',
    experts: [{ name: 'Currie', who: 'Jeffrey Currie, Goldman Sachs', view: 'Khuyến nghị bán vàng.', url: 'https://example.com/a' }],
    sources: ['https://example.com/s1', 'https://example.com/s2'],
    gold_change_pct: -9.3,
    high: 1490.2,
    low: 1481.1,
  },
  { id: 'b', from: '2026-12-09T19:00Z', kind: 'fed', title: 'Fed tăng lãi suất' },
  { id: 'bad', from: 'khong-phai-ngay', title: 'Bỏ vì không đọc được thời điểm' },
  null,
];

test('normalizeEvents: sắp mới nhất trước, đọc % vàng/cao/thấp, bỏ mục hỏng', () => {
  const events = normalizeEvents(RAW_EVENTS);
  assert.equal(events.length, 2);
  assert.equal(events[0].id, 'b', 'mới nhất trước');
  assert.equal(events[1].id, 'a');
  const a = events[1];
  approx(a.from, Date.parse('2013-04-12T12:00Z') / 1000);
  approx(a.to, Date.parse('2013-04-16T06:00Z') / 1000);
  approx(a.changePct, -9.3);
  approx(a.high, 1490.2);
  approx(a.low, 1481.1);
  assert.equal(a.experts.length, 1);
  assert.equal(a.sources.length, 2);
  const b = events[0];
  assert.equal(b.changePct, null);
  assert.equal(b.high, null);
  assert.equal(b.to, b.from, 'thiếu "to" thì lấy bằng "from"');
  assert.equal(normalizeEvents({ items: RAW_EVENTS }).length, 2, 'nhận dạng {items}');
  assert.deepEqual(normalizeEvents(null), []);
});

test('normalizeEvents: hợp đồng thật /api/events — khối move {before, after, high, low, *_pct}', () => {
  const events = normalizeEvents([
    {
      id: 'mv',
      from: '2013-04-12T12:00Z',
      to: '2013-04-16T06:00Z',
      move: { before: 1560.5, after: 1482.1, high: 1490.2, low: 1481.1, change_pct: -5.02, high_pct: -4.5, low_pct: -5.08 },
    },
    { id: 'future', from: '2030-01-01T00:00Z', move: null },
  ]);
  const mv = events[1];
  approx(mv.before, 1560.5);
  approx(mv.after, 1482.1);
  approx(mv.changePct, -5.02);
  approx(mv.high, 1490.2);
  approx(mv.highPct, -4.5);
  approx(mv.low, 1481.1);
  approx(mv.lowPct, -5.08);
  const future = events[0];
  assert.equal(future.changePct, null, 'move null → không bị tính thành 0%');
  assert.equal(future.high, null);
  assert.equal(future.low, null);
  assert.equal(future.before, null);
  assert.equal(future.after, null);
  assert.equal(future.highPct, null);
  assert.equal(future.lowPct, null);
});

test('normalizeEvents: đọc được các tên trường % khác nhau của backend', () => {
  const variants = ['gold_change_pct', 'change_pct', 'gold_move_pct', 'move_pct', 'pct_change'];
  for (const key of variants) {
    const events = normalizeEvents([{ from: '2020-01-01T00:00Z', [key]: 2.5 }]);
    approx(events[0].changePct, 2.5, 1e-9, `trường ${key}`);
  }
});

test('isoToEpoch và fmtPctChange: kiểu Việt Nam, có dấu', () => {
  approx(isoToEpoch('2013-04-12T12:00Z'), 1365768000);
  assert.equal(isoToEpoch('x'), null);
  assert.equal(fmtPctChange(4.2), '+4,2%');
  assert.equal(fmtPctChange(-1.25), '−1,25%');
  assert.equal(fmtPctChange(0), '0%');
  assert.equal(fmtPctChange(null), '—');
});
