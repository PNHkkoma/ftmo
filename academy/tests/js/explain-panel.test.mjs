import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  buildExplainPayload,
  renderExplain,
  groupInfo,
  verdictBadgeClass,
  formatMove,
  filterFactorsLikeVerdict,
  filterFactorsForNow,
  groupEventsByTime,
  countryLabel,
  newsView,
} from '../../app/static/js/explain-panel.js';
import { formatVNDateTimeFull, formatVNTime, shortDomain } from '../../app/static/js/api.js';

function makeEl(tag = 'div') {
  const el = {
    tagName: String(tag).toUpperCase(),
    children: [],
    style: {},
    className: '',
    textContent: '',
    disabled: false,
    parentElement: null,
    open: false,
    handlers: {},
    setAttribute() {},
    getAttribute: () => null,
    addEventListener(type, fn) {
      (el.handlers[type] = el.handlers[type] || []).push(fn);
    },
    removeEventListener() {},
    appendChild(child) {
      el.children.push(child);
      child.parentElement = el;
      return child;
    },
    querySelector: () => makeEl(),
    querySelectorAll: () => [],
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    scrollIntoView() {},
  };
  let html = '';
  Object.defineProperty(el, 'innerHTML', {
    get: () => html,
    set(v) {
      html = String(v);
      if (html === '') el.children = [];
    },
  });
  return el;
}

globalThis.document = { createElement: (tag) => makeEl(tag) };

const TRADE = {
  id: 3,
  side: 'sell',
  lots: 0.1,
  openPrice: 2650,
  closePrice: 2640,
  openTime: 1700000000,
  closeTime: 1700007200,
  sl: 2660,
  tp: 2630,
  pnl: 100,
  reason: 'sl',
};

test('buildExplainPayload: dựng đúng payload theo hợp đồng /api/explain', () => {
  const p = buildExplainPayload(TRADE, 'H1');
  assert.deepEqual(p, {
    timeframe: 'H1',
    side: 'sell',
    entry_time: 1700000000,
    exit_time: 1700007200,
    entry: 2650,
    exit: 2640,
    sl: 2660,
    tp: 2630,
    reason: 'sl',
  });
});

test('buildExplainPayload: ánh xạ reason về đúng bộ hợp đồng', () => {
  for (const [engine, contract] of [
    ['sl_gap', 'sl'],
    ['sl', 'sl'],
    ['tp', 'tp'],
    ['manual', 'manual'],
    ['stop_out', 'stopout'],
    ['ket_thuc', 'end'],
    ['end', 'end'],
  ]) {
    const p = buildExplainPayload({ ...TRADE, reason: engine }, 'H1');
    assert.equal(p.reason, contract, `${engine} phải ánh xạ thành ${contract}`);
  }
});

test('buildExplainPayload: thiếu dữ liệu bắt buộc trả null', () => {
  assert.equal(buildExplainPayload(null, 'H1'), null);
  assert.equal(buildExplainPayload(TRADE, 'H2'), null, 'khung không hợp lệ');
  assert.equal(buildExplainPayload({ side: 'buy' }, 'H1'), null);
  assert.equal(buildExplainPayload({ ...TRADE, side: 'x' }, 'H1'), null);
  assert.equal(buildExplainPayload({ ...TRADE, openPrice: 'x' }, 'H1'), null);
  assert.equal(buildExplainPayload({ ...TRADE, closeTime: undefined }, 'H1'), null);
  assert.equal(buildExplainPayload({ ...TRADE, sl: -5, tp: 0 }, 'H1').sl, null, 'SL vô nghĩa -> null');
  assert.equal(buildExplainPayload({ ...TRADE, sl: -5, tp: 0 }, 'H1').tp, null);
});

test('buildExplainPayload: có now (phiên còn chạy) thì gửi kèm now, không có thì bỏ trường', () => {
  const p = buildExplainPayload(TRADE, 'H1', 1700003600);
  assert.equal(p.now, 1700003600, 'now dạng số được gửi nguyên');
  const pStr = buildExplainPayload(TRADE, 'H1', '1700003600.4');
  assert.equal(pStr.now, 1700003600, 'now dạng chuỗi số được làm tròn');
  for (const empty of [undefined, null, '', 'rác', Number.NaN]) {
    const q = buildExplainPayload(TRADE, 'H1', empty);
    assert.ok(!('now' in q), `now = ${String(empty)} (phiên đã kết thúc) thì không gửi trường now`);
  }
});

test('Nhãn nhóm và màu verdict đúng bảng quy ước', () => {
  assert.equal(groupInfo('market').label, 'Thị trường');
  assert.equal(groupInfo('avoidable').label, 'Có thể tránh');
  assert.equal(groupInfo('normal').label, 'Bình thường');
  assert.equal(groupInfo('info').label, 'Lưu ý');
  assert.equal(groupInfo('lạ').label, 'Lưu ý');
  assert.equal(verdictBadgeClass('avoidable'), 'badge red');
  assert.equal(verdictBadgeClass('good_win'), 'badge green');
  assert.equal(verdictBadgeClass('market'), 'badge gold');
  assert.equal(verdictBadgeClass('khac'), 'badge');
});

test('formatMove: số kiểu Việt Nam, có dấu âm đúng', () => {
  assert.equal(formatMove(12.5), '+12,50');
  assert.equal(formatMove(-2.4), '−2,40');
  assert.equal(formatMove(0), '0,00');
  assert.equal(formatMove('x'), null);
});

test('formatVNDateTimeFull: hiển thị giờ Việt Nam (UTC+7) và ghi rõ', () => {
  // 1700000000 = 2023-11-14T22:13:20Z -> giờ Việt Nam 05:13 ngày 15/11/2023
  assert.equal(formatVNDateTimeFull(1700000000), '15/11/2023 05:13 (giờ Việt Nam)');
});

/* ---- (3a) Yếu tố trùng nội dung với verdict bị bỏ khỏi mục "Vì sao" ---- */

test('filterFactorsLikeVerdict: bỏ yếu tố trùng tiêu đề hoặc lặp gần như nguyên văn text verdict', () => {
  const verdict = {
    title: 'Chủ yếu do thị trường',
    text: 'Nến sốc trùng tin CPI, giá đi ngược 12 USD trước khi quét cắt lỗ của bạn.',
  };
  const factors = [
    { code: 'news_shock', title: 'Nến sốc trùng tin CPI', text: 'Nến sốc trùng tin CPI, giá đi ngược 12 USD trước khi quét cắt lỗ của bạn.', group: 'market' },
    { code: 'known_event', title: 'Nến sốc trùng tin CPI', text: 'Khác hoàn toàn.', group: 'avoidable' },
    { code: 'poor_rr', title: 'Lãi mục tiêu quá mỏng', text: 'R:R chỉ 0,8.', group: 'info' },
  ];
  const kept = filterFactorsLikeVerdict(factors, verdict);
  assert.equal(kept.length, 1, 'chỉ giữ yếu tố không trùng nội dung');
  assert.equal(kept[0].code, 'poor_rr');

  assert.equal(filterFactorsLikeVerdict(factors, null).length, 3, 'không có verdict thì giữ nguyên');
  assert.equal(filterFactorsLikeVerdict(null, verdict).length, 0);
  assert.deepEqual(filterFactorsLikeVerdict([], verdict), []);
});

test('renderExplain: các yếu tố đều trùng verdict thì ẩn mục "Vì sao"', async () => {
  const data = {
    verdict: { code: 'market', label: 'Chủ yếu do thị trường', title: 'Gap giá mở cửa', text: 'Giá mở nến ra đã vượt cắt lỗ.' },
    factors: [{ code: 'gap', title: 'Gap giá mở cửa', text: 'Giá mở nến ra đã vượt cắt lỗ.', group: 'market' }],
    key_bar: { t: 1700003600, range: 20, shock: 3.2, move: -18 },
    events: [],
    news: [],
    macro: {},
    base_rate: null,
    lessons: [],
  };
  globalThis.fetch = async () => ({ ok: true, text: async () => JSON.stringify(data) });
  const box = makeEl('div');
  await renderExplain(box, TRADE, 'H1');
  assert.ok(!box.innerHTML.includes('Vì sao'), 'không còn yếu tố khác thì ẩn mục Vì sao');
});

/* ---- (3b) Gộp tin cùng giờ ---- */

test('groupEventsByTime: tin cùng mốc giờ gộp nhóm, tin quan trọng nhất làm tin chính', () => {
  const timeOf = (ev) => formatVNTime(ev.t);
  const groups = groupEventsByTime(
    [
      { t: 1700002800, title: 'Đơn trợ cấp', impact: 2, actual: '220 nghìn' },
      { t: 1700002800, title: 'Việc làm phi nông nghiệp', impact: 3, actual: '200 nghìn' },
      { t: 1700006400, title: 'CPI', impact: 3 },
    ],
    timeOf
  );
  assert.equal(groups.length, 2);
  assert.equal(groups[0].primary.title, 'Việc làm phi nông nghiệp');
  assert.equal(groups[0].rest[0].title, 'Đơn trợ cấp');
  assert.equal(groups[1].rest.length, 0);
});

/* ---- (3f) country_name ---- */

test('countryLabel: ưu tiên country_name, fallback bảng mã phổ biến, mã lạ giữ nguyên', () => {
  assert.equal(countryLabel({ country: 'US' }), 'Mỹ');
  assert.equal(countryLabel({ country: 'gb' }), 'Anh');
  assert.equal(countryLabel({ country: 'US', country_name: 'Hoa Kỳ' }), 'Hoa Kỳ', 'country_name đè bảng mã');
  assert.equal(countryLabel({ country: 'ZA' }), 'ZA');
  assert.equal(countryLabel({ country: '' }), '');
  assert.equal(countryLabel(null), '');
  assert.equal(countryLabel({ title: 'không có nước' }), '');
});

test('renderExplain: tin cùng giờ gộp nhóm, thiếu thực tế nói rõ, ngày số liệu dd/mm/yyyy, chú thích thiếu đồng thuận, nguồn tên miền gọn', async () => {
  const data = {
    verdict: { code: 'market', label: 'Chủ yếu do thị trường', title: 'Tin lớn giật giá', text: 'Nến then chốt đi ngược mạnh trùng giờ công bố số liệu.' },
    factors: [{ code: 'poor_rr', title: 'Lãi mục tiêu quá mỏng', text: 'R:R chỉ 0,7.', group: 'info' }],
    key_bar: { t: 1700003600, range: 15.3, shock: 2.4, move: -12.1 },
    events: [
      {
        t: 1700002800,
        title: 'Việc làm phi nông nghiệp',
        country: 'US',
        impact: 3,
        actual: '200 nghìn',
        previous: '180 nghìn',
        gold_move: 8.5,
      },
      { t: 1700002800, title: 'Đơn trợ cấp tuần', country: 'US', impact: 2, actual: null, previous: '220 nghìn' },
    ],
    news: [
      {
        id: 'x',
        title: 'CPI nóng hơn dự báo',
        sources: ['https://www.bloomberg.com/news/a?x=1', 'https://www.reuters.com/b'],
      },
    ],
    macro: {
      real_yield: { value: 2.05, change: 0.12, date: '2023-11-13' },
      dxy: { value: 105.2, change: -0.4, date: '2023-11-13' },
    },
    base_rate: { n: 320, sl_first_pct: 55, tp_first_pct: 40 },
    coverage: { calendar_to: 1700000000, has_calendar: true },
    lessons: [],
  };
  globalThis.fetch = async () => ({ ok: true, text: async () => JSON.stringify(data) });
  const box = makeEl('div');
  await renderExplain(box, TRADE, 'H1');
  const html = box.innerHTML;
  assert.ok(html.includes('ex-event-sub'), 'tin phụ cùng giờ phải có lớp cỡ nhỏ');
  assert.ok(html.includes('Đơn trợ cấp tuần'), 'tin phụ vẫn hiện ngay dưới tin chính');
  assert.ok(html.includes('Thực tế: không có trong dữ liệu'), 'thiếu số thực tế phải nói rõ');
  assert.ok(html.includes('Kỳ trước 180 nghìn'), 'tin phải kèm kỳ trước');
  assert.ok(html.includes('Mỹ'), 'dùng tên nước thay mã US');
  assert.ok(html.includes('13/11/2023'), 'ngày số liệu kiểu dd/mm/yyyy');
  assert.ok(
    html.includes('Trang không có mức dự báo đồng thuận của thị trường nên chỉ ghi số thực tế và kỳ trước.'),
    'phải có chú thích thiếu mức dự báo đồng thuận'
  );
  assert.ok(!html.includes('Dự báo'), 'trang không hiển thị số dự báo');
  assert.ok(html.includes('>bloomberg.com<'), 'nguồn hiện tên miền gọn');
  assert.ok(!html.includes('>bloomberg.com/news'), 'không hiện cả URL dài trong chữ hiển thị');
  assert.ok(html.includes('>reuters.com<'));
});

test('renderExplain: lệnh kéo dài hơn một ngày thì tin hiện cả ngày (dd/mm/yyyy hh:mm)', async () => {
  const data = {
    verdict: { code: 'market', label: 'Chủ yếu do thị trường', title: 'Tin lớn giật giá', text: 'Giá đi ngược mạnh.' },
    factors: [],
    key_bar: { t: 1700003600, range: 15.3, shock: 2.4, move: -12.1 },
    events: [{ t: 1700002800, title: 'CPI Mỹ', impact: 3, actual: '0,4%', previous: '0,3%' }],
    news: [],
    macro: {},
    base_rate: null,
    lessons: [],
  };
  globalThis.fetch = async () => ({ ok: true, text: async () => JSON.stringify(data) });
  const longTrade = { ...TRADE, openTime: 1700000000, closeTime: 1700000000 + 3 * 86400 };
  const box = makeEl('div');
  await renderExplain(box, longTrade, 'H1');
  assert.ok(box.innerHTML.includes('15/11/2023'), 'tin phải hiện kèm cả ngày');

  const boxShort = makeEl('div');
  await renderExplain(boxShort, TRADE, 'H1');
  assert.ok(!boxShort.innerHTML.includes('14/11/2023'), 'lệnh ngắn dưới một ngày chỉ hiện giờ');
});

test('shortDomain: tên miền gọn từ URL, bỏ www, giữ liên kết nội bộ', () => {
  assert.equal(shortDomain('https://www.bloomberg.com/news/a?x=1'), 'bloomberg.com');
  assert.equal(shortDomain('http://reuters.com'), 'reuters.com');
  assert.equal(shortDomain('https://example.com'), 'example.com');
  assert.equal(shortDomain('#/phan-tich'), '#/phan-tich');
  assert.equal(shortDomain('/api/x'), '/api/x');
  assert.equal(shortDomain(''), '');
  assert.equal(shortDomain(null), '');
  assert.equal(shortDomain('không phải url'), 'không phải url');
});

test('renderExplain: render đủ bố cục khi API trả dữ liệu đầy đủ', async () => {
  const data = {
    verdict: { code: 'market', label: 'Chủ yếu do thị trường', title: 'Chủ yếu do thị trường', text: 'Nến sốc trùng tin.' },
    factors: [
      { code: 'news_shock', title: 'Nến sốc trùng tin', text: 'Nến có biên độ lớn.', group: 'market' },
      { code: 'poor_rr', title: 'Lãi mục tiêu quá mỏng', text: 'R:R 0,8.', group: 'info' },
    ],
    key_bar: { t: 1700003600, range: 15.3, shock: 2.4, move: -12.1 },
    events: [
      {
        t: 1700003600,
        title: 'CPI Mỹ',
        actual: '0,4%',
        previous: '0,2%',
        gold_move: -9.5,
      },
    ],
    news: [
      {
        id: 'x',
        title: 'CPI nóng hơn dự báo',
        body: 'Giá vàng rơi nhanh.',
        experts: [{ who: 'Chuyên gia A', view: 'USD sẽ mạnh tiếp.', url: 'https://example.com/a' }],
        sources: ['https://example.com/s1'],
      },
    ],
    macro: {
      real_yield: { value: 2.05, change: 0.12, date: '2023-11-13' },
      dxy: { value: 105.2, change: -0.4, date: '2023-11-13' },
    },
    after: { hit_tp: false, bars_to_tp: null, best_r: 0.2, worst_r: -1.0 },
    base_rate: { n: 320, sl_first_pct: 55, tp_first_pct: 40 },
    coverage: { calendar_to: 1700000000, has_calendar: true },
    lessons: ['ch2-l6', 'khong-co-trong-kho'],
  };
  const calls = [];
  globalThis.fetch = async () => {
    calls.push(true);
    return { ok: true, text: async () => JSON.stringify(data) };
  };
  const box = makeEl('div');
  const shown = [];
  const result = await renderExplain(box, TRADE, 'H1', { onShowBar: (t) => shown.push(t) });
  assert.deepEqual(result, data);
  assert.equal(calls.length, 1);
  const html = box.innerHTML;
  assert.ok(html.includes('Chủ yếu do thị trường'), 'phải có nhãn verdict');
  assert.ok(html.includes('Vì sao'), 'phải có mục Vì sao');
  assert.ok(html.includes('Nến then chốt'), 'phải có mục nến then chốt');
  assert.ok(html.includes('Xem trên biểu đồ'), 'có onShowBar thì phải có nút xem biểu đồ');
  assert.ok(html.includes('Tin trong lúc giữ lệnh'), 'phải có mục tin trong lúc giữ lệnh');
  assert.ok(html.includes('Thực tế') && html.includes('0,4%'), 'tin phải có số thực tế');
  assert.ok(html.includes('Kỳ trước') && html.includes('0,2%'), 'tin phải có số kỳ trước');
  assert.ok(!html.includes('Dự báo'), 'trang không hiển thị số dự báo');
  assert.ok(html.includes('Chuyện gì xảy ra lúc đó'), 'phải có mục news');
  assert.ok(html.includes('Chuyên gia A'), 'phải có ý kiến chuyên gia');
  assert.ok(html.includes('rel="noopener noreferrer"'), 'liên kết nguồn phải an toàn');
  assert.ok(html.includes('Bối cảnh'), 'phải có mục bối cảnh');
  assert.ok(html.includes('2,05%'), 'lợi suất thực kiểu Việt Nam');
  assert.ok(html.includes('So với vào lệnh ngẫu nhiên'), 'phải có mục so sánh');
  assert.ok(html.includes('320'), 'phải nêu số mẫu');
  assert.ok(html.includes('Học lại'), 'phải có mục học lại');
  assert.ok(html.includes('#/hoc/ch2-l6'), 'liên kết bài học đúng đường dẫn');
  assert.ok(html.includes('khong-co-trong-kho'), 'bài học lạ vẫn hiện mã');
});

test('renderExplain: không có tin nào thì hiện câu thông báo kho tin trống; verdict market mở các <details>', async () => {
  const data = {
    verdict: { code: 'market', label: 'Chủ yếu do thị trường', title: 'Chủ yếu do thị trường', text: 'Gap giá.' },
    factors: [],
    key_bar: { t: 1700003600, range: 20, shock: 3.2, move: -18 },
    events: [],
    news: [],
    macro: {},
    base_rate: null,
    lessons: [],
  };
  globalThis.fetch = async () => ({ ok: true, text: async () => JSON.stringify(data) });
  const box = makeEl('div');
  await renderExplain(box, TRADE, 'H1');
  const html = box.innerHTML;
  assert.ok(
    html.includes('Kho tin không ghi nhận tin lớn nào trong lúc bạn giữ lệnh.'),
    'phải hiện đúng câu trạng thái rỗng'
  );
  assert.ok(html.includes('Phép so sánh chỉ chạy khi lệnh có cả cắt lỗ và chốt lời.'), 'base_rate rỗng phải giải thích');
  assert.ok(!html.includes('Chuyện gì xảy ra lúc đó'), 'không có news thì ẩn mục');
});

test('renderExplain: thiếu dữ liệu lệnh thì hiện lỗi, không gọi API', async () => {
  let called = 0;
  globalThis.fetch = async () => {
    called += 1;
    return { ok: true, text: async () => '{}' };
  };
  const box = makeEl('div');
  const result = await renderExplain(box, { side: 'buy' }, 'H1');
  assert.equal(result, null);
  assert.equal(called, 0);
  assert.ok(box.innerHTML.includes('Không đủ dữ liệu lệnh để giải thích.'));
});

test('renderExplain: API lỗi thì hiện thông báo và nút thử lại', async () => {
  globalThis.fetch = async () => ({ ok: false, status: 503, text: async () => JSON.stringify({ detail: 'Chưa có dữ liệu.' }) });
  const box = makeEl('div');
  const result = await renderExplain(box, TRADE, 'H1');
  assert.equal(result, null);
  assert.ok(box.innerHTML.includes('Chưa có dữ liệu.'));
  assert.ok(box.innerHTML.includes('Thử lại'));
});

/* ---- (now) Chọn nội dung news theo mốc nến hiện tại của phiên ---- */

const iso = (s) => Math.floor(Date.parse(s) / 1000);

const NEWS_ITEM = {
  id: 'iran-2020',
  from: '2020-01-07T22:00Z',
  to: '2020-01-08T21:00Z',
  reveal: '2020-01-07T23:30Z',
  title: 'Iran phóng tên lửa, vàng bật rồi giảm mạnh',
  flash: 'Iran phóng tên lửa vào căn cứ có quân Mỹ ở Iraq.',
  body: 'Vàng vượt 1.600 USD lần đầu sau gần bảy năm, rồi giảm mạnh khi xung đột không leo thang.',
  experts: [{ who: 'Chuyên gia A', view: 'Thị trường gỡ rủi ro.', url: 'https://example.com/a' }],
  sources: ['https://example.com/s1', 42, null, ''],
};

test('newsView: phiên đã kết thúc (không có now) thì hiện đủ flash, body, experts, sources', () => {
  for (const now of [undefined, null, '']) {
    const view = newsView(NEWS_ITEM, now);
    assert.equal(view.locked, false, `now = ${String(now)} nghĩa là phiên đã kết thúc`);
    assert.equal(view.flash, NEWS_ITEM.flash);
    assert.equal(view.body, NEWS_ITEM.body);
    assert.equal(view.experts.length, 1);
    assert.deepEqual(view.sources, ['https://example.com/s1'], 'nguồn không phải chuỗi bị lọc bỏ');
  }
});

test('newsView: phiên còn chạy mà to > now thì chỉ được hiện flash', () => {
  const view = newsView(NEWS_ITEM, iso('2020-01-08T12:00Z'));
  assert.equal(view.locked, true);
  assert.equal(view.flash, NEWS_ITEM.flash, 'câu trung tính vẫn hiện');
  assert.equal(view.body, '', 'body tiết lộ diễn biến giá nên phải ẩn');
  assert.deepEqual(view.experts, [], 'ý kiến chuyên gia phải ẩn');
  assert.deepEqual(view.sources, [], 'nguồn phải ẩn');
});

test('newsView: sự kiện đã kết thúc trong phiên (to <= now) thì mở đủ nội dung', () => {
  assert.equal(newsView(NEWS_ITEM, iso('2020-01-08T21:00Z')).locked, false, 'to đúng bằng now là đã kết thúc');
  assert.equal(newsView(NEWS_ITEM, iso('2020-01-09T02:00Z')).locked, false);
  const view = newsView(NEWS_ITEM, iso('2020-01-08T21:00Z'));
  assert.equal(view.body, NEWS_ITEM.body);
  assert.equal(view.experts.length, 1);
});

test('newsView: thiếu flash lùi về title; thiếu/sai to thì không khóa khi còn now', () => {
  const noFlash = newsView({ title: 'Chỉ có tiêu đề', to: '2020-01-08T21:00Z' }, iso('2020-01-08T10:00Z'));
  assert.equal(noFlash.flash, 'Chỉ có tiêu đề', 'thiếu flash thì dùng title làm nội dung');
  assert.equal(noFlash.locked, true);
  const noTo = newsView({ title: 'X', flash: 'Y' }, iso('2020-01-08T10:00Z'));
  assert.equal(noTo.locked, false, 'không đọc được to thì không khóa');
  const badTo = newsView({ title: 'X', flash: 'Y', to: 'chưa rõ' }, iso('2020-01-08T10:00Z'));
  assert.equal(badTo.locked, false);
  assert.equal(newsView(null, iso('2020-01-08T10:00Z')).flash, '', 'mục hỏng trả nội dung rỗng');
});

test('filterFactorsForNow: phiên còn chạy thì ẩn swept_then_right, hết phiên giữ nguyên danh sách', () => {
  const factors = [
    { code: 'swept_then_right', title: 'Bị quét cắt lỗ rồi giá đi đúng', text: '…', group: 'info' },
    { code: 'news_shock', title: 'Nến sốc trùng tin', text: '…', group: 'market' },
    { code: 'poor_rr', title: 'R:R mỏng', text: '…', group: 'info' },
  ];
  const kept = filterFactorsForNow(factors, iso('2020-01-08T12:00Z'));
  assert.deepEqual(
    kept.map((f) => f.code),
    ['news_shock', 'poor_rr'],
    'swept_then_right nói về tương lai nên phải ẩn khi phiên còn chạy'
  );
  const all = filterFactorsForNow(factors, null);
  assert.equal(all.length, 3, 'hết phiên hiện đủ');
  assert.notEqual(all, factors, 'phải trả danh sách mới, không sửa danh sách gốc');
  assert.equal(filterFactorsForNow(null, null).length, 0);
  assert.equal(filterFactorsForNow('rác', iso('2020-01-08T12:00Z')).length, 0);
});

test('renderExplain: phiên còn chạy (có now) — news chỉ hiện flash kèm dòng hẹn mở, swept_then_right bị ẩn', async () => {
  const data = {
    verdict: { code: 'avoidable', label: 'Có thể tránh', title: 'Bị quét cắt lỗ', text: 'Giá quét SL rồi mới đi đúng hướng.' },
    factors: [
      { code: 'swept_then_right', title: 'Bị quét cắt lỗ rồi giá đi đúng', text: 'Sau khi thoát lệnh giá đạt TP.', group: 'info' },
      { code: 'poor_rr', title: 'Lãi mục tiêu quá mỏng', text: 'R:R chỉ 0,8.', group: 'info' },
    ],
    key_bar: { t: 1578442800, range: 15.3, shock: 2.4, move: -12.1 },
    events: [],
    news: [NEWS_ITEM],
    macro: {},
    base_rate: null,
    lessons: [],
  };
  globalThis.fetch = async () => ({ ok: true, text: async () => JSON.stringify(data) });
  const box = makeEl('div');
  await renderExplain(box, TRADE, 'H1', { now: iso('2020-01-08T12:00Z') });
  const html = box.innerHTML;
  assert.ok(html.includes('Iran phóng tên lửa vào căn cứ có quân Mỹ ở Iraq.'), 'phải hiện câu flash trung tính');
  assert.ok(
    html.includes('Phần diễn biến và ý kiến chuyên gia sẽ mở khi phiên kết thúc.'),
    'phải có dòng nhỏ hẹn mở sau khi phiên kết thúc'
  );
  assert.ok(!html.includes('vàng bật rồi giảm mạnh'), 'tiêu đề lộ diễn biến không được hiện');
  assert.ok(!html.includes('Vàng vượt 1.600 USD'), 'body phải ẩn khi phiên còn chạy');
  assert.ok(!html.includes('Chuyên gia A'), 'ý kiến chuyên gia phải ẩn');
  assert.ok(!html.includes('>example.com<'), 'nguồn phải ẩn');
  assert.ok(!html.includes('Bị quét cắt lỗ rồi giá đi đúng'), 'yếu tố swept_then_right phải ẩn khi phiên còn chạy');
  assert.ok(html.includes('Lãi mục tiêu quá mỏng'), 'yếu tố khác vẫn hiện');
});

test('renderExplain: không có now (phiên đã kết thúc) — news hiện đủ, swept_then_right trở lại', async () => {
  const data = {
    verdict: { code: 'avoidable', label: 'Có thể tránh', title: 'Bị quét cắt lỗ', text: 'Giá quét SL rồi mới đi đúng hướng.' },
    factors: [{ code: 'swept_then_right', title: 'Bị quét cắt lỗ rồi giá đi đúng', text: 'Sau khi thoát lệnh giá đạt TP.', group: 'info' }],
    key_bar: { t: 1578442800, range: 15.3, shock: 2.4, move: -12.1 },
    events: [],
    news: [NEWS_ITEM],
    macro: {},
    base_rate: null,
    lessons: [],
  };
  globalThis.fetch = async () => ({ ok: true, text: async () => JSON.stringify(data) });
  const box = makeEl('div');
  await renderExplain(box, TRADE, 'H1');
  const html = box.innerHTML;
  assert.ok(html.includes('Iran phóng tên lửa vào căn cứ có quân Mỹ ở Iraq.'), 'flash vẫn hiện');
  assert.ok(html.includes('Vàng vượt 1.600 USD'), 'body phải mở khi phiên kết thúc');
  assert.ok(html.includes('Chuyên gia A'), 'ý kiến chuyên gia phải mở');
  assert.ok(html.includes('>example.com<'), 'nguồn phải mở');
  assert.ok(!html.includes('sẽ mở khi phiên kết thúc'), 'không còn dòng hẹn mở');
  assert.ok(html.includes('Bị quét cắt lỗ rồi giá đi đúng'), 'swept_then_right hiện lại khi phiên kết thúc');
});

test('renderExplain: phiên còn chạy (options.now) thì body gửi kèm now; hết phiên thì không', async () => {
  const data = {
    verdict: { code: 'good_win', label: 'Thắng đúng bài', title: 'Vào đúng bài và được trả công', text: 'Giá đi đúng hướng.' },
    factors: [],
    key_bar: { t: 1578442800, range: 15.3, shock: 2.4, move: -12.1 },
    events: [],
    news: [],
    macro: {},
    base_rate: null,
    lessons: [],
  };
  const bodies = [];
  globalThis.fetch = async (path, options) => {
    bodies.push(options && options.body ? JSON.parse(options.body) : null);
    return { ok: true, text: async () => JSON.stringify(data) };
  };
  const box = makeEl('div');
  await renderExplain(box, TRADE, 'H1', { now: 1700003600 });
  assert.equal(bodies[0].now, 1700003600, 'payload phải chứa now của nến hiện tại');
  assert.equal(bodies[0].timeframe, 'H1');

  bodies.length = 0;
  const boxEnded = makeEl('div');
  await renderExplain(boxEnded, TRADE, 'H1', { now: null });
  assert.ok(!('now' in bodies[0]), 'phiên đã kết thúc thì không gửi now');

  bodies.length = 0;
  const boxDefault = makeEl('div');
  await renderExplain(boxDefault, TRADE, 'H1');
  assert.ok(!('now' in bodies[0]), 'không truyền options.now cũng không gửi now');
});
