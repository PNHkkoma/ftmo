import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  createEventFeed,
  toFeedItems,
  parseCalendarText,
  groupFeedByTime,
  eventImportance,
  vnWhen,
  escapeHtml,
  isoToEpoch,
} from '../../app/static/js/event-feed.js';

function makeEl(tag = 'div') {
  const el = {
    tagName: String(tag).toUpperCase(),
    children: [],
    style: {},
    className: '',
    textContent: '',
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

const H = 3600;

function makeFeed() {
  const container = makeEl('div');
  const feed = createEventFeed(container);
  return { container, feed, ul: container.children[0] };
}

const texts = (ul) => ul.children.map((li) => li.innerHTML).join('\n');

test('toFeedItems: chuẩn hóa t/kind/title, bỏ mục không có mốc giờ', () => {
  const items = toFeedItems([
    { t: 100, kind: 'calendar', title: 'A' },
    { bar: 2, text: 'B' },
    { title: 'không có giờ' },
    null,
  ], [{ t: 1 }, { t: 2 }, { t: 3 }]);
  assert.equal(items.length, 2);
  assert.equal(items[0].t, 3, 'sắp xếp tăng dần theo t, mục lấy giờ từ bar đứng trước');
  assert.equal(items[1].t, 100);
  assert.equal(items[1].kind, 'calendar');
  assert.equal(items[0].kind, 'news', 'mặc định không phải lịch thì coi như tin bất ngờ');
});

/* ---- Gộp tin cùng giờ ---- */

test('groupFeedByTime: tin cùng t gộp một nhóm, tin quan trọng nhất (impact cao) làm tin chính', () => {
  const groups = groupFeedByTime([
    { t: 10 * H, kind: 'calendar', title: 'Đơn trợ cấp', impact: 2, actual: '220 nghìn' },
    { t: 10 * H, kind: 'calendar', title: 'Việc làm phi nông nghiệp', impact: 3, actual: '200 nghìn' },
    { t: 11 * H, kind: 'news', title: 'Tin lệch giờ' },
  ]);
  assert.equal(groups.length, 2, 'hai mốc giờ → hai nhóm');
  assert.equal(groups[0].primary.title, 'Việc làm phi nông nghiệp', 'impact 3 phải là tin chính');
  assert.equal(groups[0].rest.length, 1);
  assert.equal(groups[0].rest[0].title, 'Đơn trợ cấp');
  assert.equal(groups[1].rest.length, 0);
});

test('groupFeedByTime: cùng impact thì mục đã có số thực tế quan trọng hơn; đầu vào hỏng bị bỏ', () => {
  const groups = groupFeedByTime([
    { t: 5 * H, kind: 'calendar', title: 'Chưa có số', impact: 3 },
    { t: 5 * H, kind: 'calendar', title: 'Đã có số', impact: 3, actual: '0,4%' },
    null,
    { t: Number.NaN, kind: 'calendar', title: 'không có giờ' },
  ]);
  assert.equal(groups.length, 1);
  assert.equal(groups[0].primary.title, 'Đã có số');
  assert.equal(groups[0].rest[0].title, 'Chưa có số');
});

test('eventImportance: impact cao hơn trước, có số thực tế cộng thêm', () => {
  assert.ok(eventImportance({ impact: 3 }) > eventImportance({ impact: 2 }));
  assert.ok(eventImportance({ impact: 3, actual: '1' }) > eventImportance({ impact: 3 }));
  assert.equal(eventImportance(null), 0);
});

test('vnWhen: giờ hiển thị kèm cả ngày (dd/mm/yyyy hh:mm) theo giờ Việt Nam', () => {
  // 2025-01-01T00:00Z = 07:00 ngày 01/01/2025 giờ Việt Nam.
  assert.equal(vnWhen(1735689600), '01/01/2025 07:00');
  assert.equal(vnWhen('x'), '');
});

test('setEvents + advance: lịch trong 24 nến hiện "Sắp có" kèm kỳ trước và đếm nến, không lộ số thật', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([
    { t: 10 * H, kind: 'calendar', title: 'CPI Mỹ', actual: '0,4%', previous: '0,2%', forecast: '0,3%' },
  ]);
  feed.advance(5 * H, H);
  const txt = texts(ul);
  assert.ok(txt.includes('Sắp có'), txt);
  assert.ok(txt.includes('CPI Mỹ'), txt);
  assert.ok(txt.includes('kỳ trước 0,2%'), txt);
  assert.ok(txt.includes('còn 5 nến'), txt);
  assert.ok(!txt.includes('0,4%'), 'số thực tế chưa được phép lộ');
  assert.ok(!txt.includes('dự báo'), 'trang không hiển thị số dự báo');
});

test('advance qua nến chứa tin: hiện thực tế và mức vàng chạy, hết nhãn Sắp có', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([
    { t: 10 * H, kind: 'calendar', title: 'CPI Mỹ', actual: '0,4%', previous: '0,2%', gold_move: 12.5 },
  ]);
  feed.advance(11 * H, H); // nến chứa tin (mở 10h) đã đóng
  const txt = texts(ul);
  assert.ok(!txt.includes('Sắp có'), txt);
  assert.ok(txt.includes('0,4%'), txt);
  assert.ok(txt.includes('Kỳ trước') && txt.includes('0,2%'), txt);
  assert.ok(txt.includes('+12,50 USD'), txt);
  assert.ok(!txt.includes('dự báo'), 'trạng thái đã có kết quả cũng không hiển thị dự báo');
});

test('news bất ngờ chỉ hiện khi tới nến của nó', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([{ t: 10 * H, kind: 'news', title: 'Tin chớp nhoáng' }]);
  feed.advance(5 * H, H);
  assert.ok(!texts(ul).includes('Tin chớp nhoáng'));
  feed.advance(10 * H, H);
  assert.ok(texts(ul).includes('Tin chớp nhoáng'));
});

test('khối Đã xảy ra mới nhất ở trên, tối đa 12 mục, tách khỏi nhãn khối', () => {
  const { feed, ul } = makeFeed();
  const events = [];
  for (let i = 1; i <= 15; i++) {
    events.push({ t: i * H, kind: 'calendar', title: `Sự kiện ${i}`, actual: `${i}` });
  }
  feed.setEvents(events);
  feed.advance(20 * H, H);
  assert.equal(ul.children.length, 13, 'nhãn khối "Đã xảy ra" + tối đa 12 mục');
  assert.equal(ul.children[0].textContent, 'Đã xảy ra', 'phải có nhãn khối Đã xảy ra');
  assert.ok(ul.children[1].innerHTML.includes('Sự kiện 15'), 'mới nhất phải ở trên');
  assert.ok(ul.children[12].innerHTML.includes('Sự kiện 4'), 'cắt đúng 12 mục');
});

test('hai khối Sắp tới và Đã xảy ra tách nhau: Sắp tới gần nhất trước, Đã xảy ra mới nhất trước', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([
    { t: 30 * H, kind: 'calendar', title: 'Sắp xa', previous: '1%' },
    { t: 22 * H, kind: 'calendar', title: 'Sắp gần', previous: '2%' },
    { t: 3 * H, kind: 'calendar', title: 'Đã xảy ra sớm', actual: '1' },
    { t: 8 * H, kind: 'calendar', title: 'Đã xảy ra muộn', actual: '2' },
  ]);
  feed.advance(10 * H, H);
  const kids = ul.children.map((li) => li.textContent || li.innerHTML);
  assert.equal(kids[0], 'Sắp tới', 'khối Sắp tới đứng trước');
  assert.ok(kids[1].includes('Sắp gần'), 'gần nhất trước trong khối Sắp tới');
  assert.ok(kids[1].includes('kỳ trước 2%'), 'khối Sắp tới phải kèm kỳ trước');
  assert.ok(kids[2].includes('Sắp xa'));
  assert.equal(kids[3], 'Đã xảy ra', 'nhãn khối Đã xảy ra');
  assert.ok(kids[4].includes('Đã xảy ra muộn'), 'mới nhất trước trong khối Đã xảy ra');
  assert.ok(kids[5].includes('Đã xảy ra sớm'));
  assert.equal(kids.length, 6);
});

test('tin cùng giờ gộp một nhóm: tin chính đầy đủ, tin phụ cỡ nhỏ ngay dưới', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([
    { t: 10 * H, kind: 'calendar', title: 'Đơn trợ cấp', impact: 2, actual: '220 nghìn' },
    { t: 10 * H, kind: 'calendar', title: 'Việc làm phi nông nghiệp', impact: 3, actual: '200 nghìn', gold_move: 8.5 },
  ]);
  feed.advance(11 * H, H);
  const items = ul.children.filter((li) => (li.className || '').includes('event-item'));
  assert.equal(items.length, 1, 'hai tin cùng giờ → một mục');
  const html = items[0].innerHTML;
  assert.ok(html.includes('Việc làm phi nông nghiệp'), 'tin chính là tin quan trọng nhất');
  assert.ok(html.includes('+8,50 USD'), 'tin chính hiện đầy đủ số');
  const sub = items[0].children.find((c) => (c.className || '').includes('ev-sub'));
  assert.ok(sub, 'phải có tin phụ cỡ nhỏ');
  assert.ok(sub.innerHTML.includes('Đơn trợ cấp'), 'tin phụ giữ nội dung của tin còn lại');
  assert.ok(!sub.innerHTML.includes('còn'), 'tin phụ không lặp đếm nến');
});

test('lịch kinh tế đã qua trước điểm bắt đầu vẫn hiện ở trạng thái có kết quả', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([{ t: 2 * H, kind: 'calendar', title: 'Đơn trợ cấp', actual: '220 nghìn' }]);
  feed.advance(8 * H, H);
  const txt = texts(ul);
  assert.ok(txt.includes('Đơn trợ cấp'), txt);
  assert.ok(txt.includes('220 nghìn'), txt);
});

test('tiêu đề và liên kết qua escapeHtml; liên kết ngoài có rel noopener noreferrer', () => {
  assert.equal(escapeHtml('<script>&"'), '&lt;script&gt;&amp;&quot;');
  const { feed, ul } = makeFeed();
  feed.setEvents([
    { t: H, kind: 'news', title: 'Tin <b>kém</b> an toàn', url: 'https://example.com/x' },
  ]);
  feed.advance(2 * H, H);
  const txt = texts(ul);
  assert.ok(!txt.includes('<b>'), 'tiêu đề phải được escape');
  assert.ok(txt.includes('target="_blank"'), 'liên kết ngoài mở tab mới');
  assert.ok(txt.includes('rel="noopener noreferrer"'), 'liên kết ngoài phải có rel noopener noreferrer');
});

test('parseCalendarText: tách đúng 3 dạng text sự kiện lịch do backend soạn', () => {
  assert.deepEqual(parseCalendarText('CPI Mỹ: thực tế 0,4%, kỳ trước 0,3%.'), {
    title: 'CPI Mỹ',
    actual: '0,4%',
    previous: '0,3%',
  });
  assert.deepEqual(parseCalendarText('Việc làm phi nông nghiệp (NFP) sắp công bố, kỳ trước 200 nghìn.'), {
    title: 'Việc làm phi nông nghiệp (NFP)',
    previous: '200 nghìn',
  });
  assert.deepEqual(parseCalendarText('Quyết định lãi suất Fed được công bố.'), {
    title: 'Quyết định lãi suất Fed',
  });
  assert.deepEqual(parseCalendarText('Tiêu đề lạ không theo mẫu'), { title: 'Tiêu đề lạ không theo mẫu' });
  assert.deepEqual(parseCalendarText(''), { title: '' });
});

test('parseCalendarText: vẫn đọc được dạng cũ "…, dự báo Y." nhưng giao diện bỏ số đó', () => {
  assert.deepEqual(parseCalendarText('CPI Mỹ: thực tế 0,4%, dự báo 0,3%.'), {
    title: 'CPI Mỹ',
    actual: '0,4%',
    forecast: '0,3%',
  });
  assert.deepEqual(parseCalendarText('Việc làm phi nông nghiệp (NFP) sắp công bố, dự báo 200 nghìn.'), {
    title: 'Việc làm phi nông nghiệp (NFP)',
    forecast: '200 nghìn',
  });
  // Mục feed không còn trường dự báo: số cũ (nếu còn trong dữ liệu) bị bỏ qua.
  const items = toFeedItems([
    { t: 10 * H, kind: 'calendar', title: 'CPI Mỹ', forecast: '0,3%', actual: '0,4%', previous: '0,2%' },
  ]);
  assert.ok(!('forecast' in items[0]), 'không còn trường forecast trong mục feed');
  assert.equal(items[0].previous, '0,2%');
});

test('sự kiện lịch dạng text không được lộ số thực tế khi nến tin chưa đóng', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([
    // Dạng backend Giả lập: text chứa sẵn "thực tế" vì dữ liệu là lịch sử.
    { t: 10 * H, kind: 'calendar', text: 'CPI Mỹ: thực tế 0,4%, kỳ trước 0,3%.' },
  ]);
  feed.advance(5 * H, H); // nến chứa tin chưa tới
  let txt = texts(ul);
  assert.ok(txt.includes('Sắp có'), txt);
  assert.ok(txt.includes('kỳ trước 0,3%'), txt);
  assert.ok(!txt.includes('0,4%'), `số thực tế phải ẩn trước giờ công bố (thực tế: ${txt})`);
  feed.advance(11 * H, H); // nến chứa tin đã đóng
  txt = texts(ul);
  assert.ok(!txt.includes('Sắp có'), txt);
  assert.ok(txt.includes('0,4%'), 'số thực tế chỉ hiện khi nến đã đóng');
  assert.ok(txt.includes('Kỳ trước') && txt.includes('0,3%'), 'kỳ trước vẫn hiện ở trạng thái đã có kết quả');
  assert.ok(!txt.includes('dự báo'), 'không hiển thị dự báo');
});

test('sự kiện lịch dạng text cũ "…, dự báo Y." vẫn hiện được, chỉ mất số dự báo', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([{ t: 10 * H, kind: 'calendar', text: 'CPI Mỹ: thực tế 0,4%, dự báo 0,3%.' }]);
  feed.advance(11 * H, H); // nến chứa tin đã đóng
  const txt = texts(ul);
  assert.ok(txt.includes('CPI Mỹ'), txt);
  assert.ok(txt.includes('0,4%'), 'số thực tế vẫn hiện');
  assert.ok(!txt.includes('0,3%'), 'số dự báo cũ không được hiện');
  assert.ok(!txt.includes('dự báo'), 'nhãn dự báo không còn');
});

/* ---- Mục lịch có trường cấu trúc (Giả lập): ưu tiên trường, không hiện "Vàng 0,00" ---- */

const STRUCTURED_EVENTS = [
  {
    bar: 10,
    t: 10 * H,
    kind: 'calendar',
    text: 'Việc làm phi nông nghiệp (NFP): thực tế 303 nghìn, kỳ trước 270 nghìn.',
    title: 'Việc làm phi nông nghiệp (NFP)',
    actual: '303 nghìn',
    previous: '270 nghìn',
    gold_move: -4.2,
    country_name: 'Mỹ',
    impact: 3,
  },
  {
    bar: 12,
    t: 12 * H,
    kind: 'calendar',
    text: 'PMI sản xuất ISM sắp công bố, kỳ trước 47,8.',
    title: 'PMI sản xuất ISM',
    actual: null,
    previous: '47,8',
    gold_move: null,
    country_name: 'Mỹ',
    impact: 2,
  },
  { bar: 14, t: 14 * H, kind: 'news', text: 'Tin thử vừa được công bố.', id: 'tin-thu' },
];

test('toFeedItems: ưu tiên trường có cấu trúc của mục lịch, không tách text khi đã có title', () => {
  const items = toFeedItems(STRUCTURED_EVENTS);
  assert.equal(items.length, 3);
  const nfp = items.find((it) => it.kind === 'calendar' && it.t === 10 * H);
  assert.equal(nfp.title, 'Việc làm phi nông nghiệp (NFP)');
  assert.equal(nfp.actual, '303 nghìn');
  assert.equal(nfp.previous, '270 nghìn');
  assert.equal(nfp.gold_move, -4.2);
  assert.equal(nfp.impact, 3);
  const pmi = items.find((it) => it.kind === 'calendar' && it.t === 12 * H);
  assert.equal(pmi.title, 'PMI sản xuất ISM', 'dùng title trả về, không tách text');
  assert.equal(pmi.actual, null);
  assert.equal(pmi.previous, '47,8');
  assert.equal(pmi.gold_move, null);
  const news = items.find((it) => it.kind === 'news');
  assert.equal(news.title, 'Tin thử vừa được công bố.', 'news không có flash thì dùng text');
});

test('toFeedItems: chỉ tách text khi thiếu title (dữ liệu cũ chỉ có text)', () => {
  const items = toFeedItems([
    { t: 10 * H, kind: 'calendar', text: 'CPI Mỹ: thực tế 0,4%, kỳ trước 0,3%.' },
  ]);
  assert.equal(items[0].title, 'CPI Mỹ');
  assert.equal(items[0].actual, '0,4%');
  assert.equal(items[0].previous, '0,3%');
});

test('feed Giả lập: gold_move có thì hiện, thiếu thì ẩn phần vàng (không còn "Vàng 0,00")', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents(STRUCTURED_EVENTS);
  feed.advance(20 * H, H); // mọi nến chứa tin đã đóng
  const txt = texts(ul);
  assert.ok(txt.includes('Việc làm phi nông nghiệp (NFP)'), txt);
  assert.ok(txt.includes('303 nghìn'), 'thực tế từ trường cấu trúc phải hiện');
  assert.ok(txt.includes('−4,20 USD'), 'gold_move có giá trị phải hiện phần Vàng');
  assert.ok(!txt.includes('0,00'), `không được hiện "Vàng 0,00" (thực tế: ${txt})`);
  const lines = ul.children.map((li) => li.innerHTML).join('\n');
  const pmiLine = lines.split('\n').find((s) => s.includes('PMI sản xuất ISM'));
  assert.ok(pmiLine, 'PMI phải được hiển thị');
  assert.ok(!pmiLine.includes('Vàng'), 'thiếu gold_move thì ẩn phần Vàng');
  assert.ok(!pmiLine.includes('cùng lúc'), 'không hiển thị text khi đã có trường cấu trúc');
});

test('feed Giả lập: mục lịch sắp tới có trường cấu trúc thì "Sắp có" không lộ số thực tế', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents(STRUCTURED_EVENTS);
  feed.advance(5 * H, H); // trước mọi sự kiện
  const txt = texts(ul);
  assert.ok(txt.includes('Sắp có'), txt);
  assert.ok(txt.includes('Việc làm phi nông nghiệp (NFP)'), txt);
  assert.ok(txt.includes('kỳ trước 270 nghìn'), 'Sắp có kèm kỳ trước từ trường cấu trúc');
  assert.ok(!txt.includes('303 nghìn'), 'số thực tế chưa được phép lộ');
  assert.ok(!txt.includes('0,00'), 'không hiện "Vàng 0,00" ở trạng thái sắp có');
});

/* ---- Tin bất ngờ: giờ theo `reveal`, nội dung là `flash` ---- */

test('isoToEpoch: đọc ISO UTC và số, sai thì trả null', () => {
  assert.equal(isoToEpoch('2020-01-07T23:30Z'), Math.floor(Date.parse('2020-01-07T23:30Z') / 1000));
  assert.equal(isoToEpoch(1735689600.7), 1735689600);
  assert.equal(isoToEpoch(''), null);
  assert.equal(isoToEpoch(null), null);
  assert.equal(isoToEpoch('không phải giờ'), null);
});

test('toFeedItems: news lấy t từ reveal (không phải from) và title là flash; thiếu thì lùi về cách cũ', () => {
  const items = toFeedItems([
    {
      t: 100,
      from: '2025-01-01T10:00Z',
      reveal: '2025-01-01T12:00Z',
      title: 'Việc làm Mỹ trái chiều, USD lao dốc',
      flash: 'Việc làm Mỹ tăng hơn dự báo, nhưng tỷ lệ thất nghiệp cũng tăng.',
      kind: 'news',
    },
    { t: 200, from: '2025-01-01T10:00Z', title: 'Tin cũ không có reveal', kind: 'news' },
    { t: 300, kind: 'news', reveal: 'giờ sai', title: 'Reveal hỏng giữ t cũ', flash: '' },
  ]);
  const byTitle = new Map(items.map((it) => [it.title, it]));
  const byFlash = byTitle.get('Việc làm Mỹ tăng hơn dự báo, nhưng tỷ lệ thất nghiệp cũng tăng.');
  assert.ok(byFlash, 'phải có mục dùng câu flash');
  assert.equal(byFlash.t, isoToEpoch('2025-01-01T12:00Z'), 't phải theo reveal, không phải from hay t cũ');
  assert.equal(byTitle.get('Tin cũ không có reveal').t, 200, 'không có reveal thì giữ t cũ');
  assert.equal(byTitle.get('Reveal hỏng giữ t cũ').t, 300, 'reveal sai định dạng thì giữ t cũ');
});

test('news chỉ hiện từ nến đầu tiên có giờ mở >= reveal (không phải from), nội dung là flash', () => {
  const { feed, ul } = makeFeed();
  feed.setEvents([
    {
      from: '2025-01-01T10:00Z',
      reveal: '2025-01-01T12:00Z',
      title: 'Iran phóng tên lửa, vàng bật rồi giảm mạnh',
      flash: 'Iran phóng tên lửa vào căn cứ có quân Mỹ ở Iraq.',
      kind: 'news',
    },
  ]);
  const T0 = isoToEpoch('2025-01-01T00:00Z');
  feed.advance(T0 + 11 * H, H); // nến mở 11h: chưa tới reveal (12h)
  let txt = texts(ul);
  assert.ok(!txt.includes('Iran'), `tin chưa được lộ trước reveal (thực tế: ${txt})`);
  feed.advance(T0 + 12 * H, H); // nến đầu tiên có giờ mở >= reveal
  txt = texts(ul);
  assert.ok(txt.includes('Iran phóng tên lửa vào căn cứ có quân Mỹ ở Iraq.'), `phải hiện câu flash (thực tế: ${txt})`);
  assert.ok(!txt.includes('vàng bật rồi giảm mạnh'), 'tiêu đề lộ diễn biến giá không được hiện trong phiên');
});
