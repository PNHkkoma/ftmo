import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildAnalysisPayload } from '../../app/static/js/pages/analysis.js';

test('buildAnalysisPayload: luôn có timeframe, seed, source, fundamentals', () => {
  const payload = buildAnalysisPayload({
    timeframe: 'H1',
    seed: 7,
    source: 'real',
    fundamentals: { dxy: 'down', fed: 'dovish' },
  });
  assert.deepEqual(payload, {
    timeframe: 'H1',
    seed: 7,
    source: 'real',
    fundamentals: { dxy: 'down', fed: 'dovish' },
  });
});

test('buildAnalysisPayload: không gửi bars khi dữ liệu tới từ server', () => {
  const bars = [
    { t: 1735689600, o: 2000, h: 2005, l: 1995, c: 2002, v: 100 },
    { t: 1735693200, o: 2002, h: 2008, l: 2000, c: 2006, v: 100 },
  ];
  const payload = buildAnalysisPayload({
    timeframe: 'H1',
    seed: 7,
    source: 'real',
    fundamentals: {},
    bars,
    fromServer: true,
  });
  assert.ok(!('bars' in payload), 'bars không được gửi khi dữ liệu tới từ server');
  assert.equal(payload.source, 'real');
});

test('buildAnalysisPayload: gửi bars khi dữ liệu không tới từ server', () => {
  const bars = [{ t: 1, o: 2000, h: 2005, l: 1995, c: 2002, v: 100 }];
  const payload = buildAnalysisPayload({
    timeframe: 'M15',
    seed: 0,
    source: 'sim',
    fundamentals: null,
    bars,
  });
  assert.equal(payload.bars, bars);
  const emptyBars = buildAnalysisPayload({
    timeframe: 'M15',
    seed: 0,
    source: 'sim',
    fundamentals: null,
    bars: [],
  });
  assert.ok(!('bars' in emptyBars), 'bars rỗng không được gửi');
  const nullBars = buildAnalysisPayload({
    timeframe: 'M15',
    seed: 0,
    source: 'sim',
    fundamentals: null,
    bars: null,
  });
  assert.ok(!('bars' in nullBars), 'bars null không được gửi');
});

test('buildAnalysisPayload: hai nút (Áp dụng và Chạy phân tích) tạo cùng một payload', () => {
  const st = {
    timeframe: 'H1',
    seed: 42,
    source: 'real',
    fundamentals: { fed: 'dovish', dxy: 'down' },
    bars: [{ t: 1735689600, o: 2000, h: 2005, l: 1995, c: 2002, v: 100 }],
  };
  const fromApply = buildAnalysisPayload({
    timeframe: st.timeframe,
    seed: st.seed,
    source: st.source,
    fundamentals: st.fundamentals,
    bars: st.bars,
    fromServer: true,
  });
  const fromRun = buildAnalysisPayload({
    timeframe: st.timeframe,
    seed: st.seed,
    source: st.source,
    fundamentals: st.fundamentals,
    bars: st.bars,
    fromServer: true,
  });
  assert.deepEqual(fromApply, fromRun);
  assert.ok(!('bars' in fromApply) && !('bars' in fromRun));
});
