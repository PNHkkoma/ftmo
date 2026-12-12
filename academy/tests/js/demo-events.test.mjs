import { test } from 'node:test';
import assert from 'node:assert/strict';

globalThis.requestAnimationFrame = () => 0;
globalThis.cancelAnimationFrame = () => {};
if (typeof globalThis.window === 'undefined') {
  globalThis.window = { addEventListener() {}, removeEventListener() {}, devicePixelRatio: 1 };
}

function makeCtxStub() {
  return {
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
    fillText() {},
    strokeText() {},
    arc() {},
    setLineDash() {},
    measureText: () => ({ width: 10 }),
  };
}

function makeEl(tag = 'div') {
  const el = {
    tagName: String(tag).toUpperCase(),
    children: [],
    dataset: {},
    style: {},
    disabled: false,
    value: '',
    checked: false,
    className: '',
    textContent: '',
    scrollTop: 0,
    scrollHeight: 0,
    clientWidth: 0,
    clientHeight: 0,
    width: 0,
    height: 0,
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
    scrollIntoView() {},
    click() {
      for (const fn of el.handlers.click || []) fn({ target: el, preventDefault() {} });
    },
    getContext: () => makeCtxStub(),
    querySelector: () => makeEl(),
    querySelectorAll: () => [],
    classList: {
      _set: new Set(),
      add(c) {
        el.classList._set.add(c);
      },
      remove(c) {
        el.classList._set.delete(c);
      },
      toggle(c, force) {
        if (force === undefined) {
          if (el.classList._set.has(c)) el.classList._set.delete(c);
          else el.classList._set.add(c);
        } else if (force) el.classList._set.add(c);
        else el.classList._set.delete(c);
      },
      contains: (c) => el.classList._set.has(c),
    },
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

const { createReplaySession, TF_SECONDS } = await import('../../app/static/js/pages/demo.js');

const BARS = Array.from({ length: 10 }, (_, i) => ({
  t: 1700000000 + i * 3600,
  o: 2600 + i,
  h: 2605 + i,
  l: 2595 + i,
  c: 2602 + i,
  s: 0.35,
}));

const EVENTS = [
  {
    t: BARS[1].t,
    kind: 'calendar',
    title: 'Lịch đã công bố',
    actual: '120 nghìn',
    previous: '90 nghìn',
    gold_move: -2.5,
  },
  { t: BARS[5].t, kind: 'calendar', title: 'Lịch sắp tới', previous: '200 nghìn' },
  { t: BARS[5].t, kind: 'news', title: 'Tin bất ngờ chưa lộ' },
  { t: BARS[0].t + 40 * 3600, kind: 'calendar', title: 'Lịch xa quá 24 nến' },
];

function makeSession() {
  const cache = new Map();
  const container = makeEl('div');
  container.querySelector = (sel) => {
    if (!cache.has(sel)) cache.set(sel, makeEl(sel.includes('canvas') ? 'canvas' : 'div'));
    return cache.get(sel);
  };
  container.querySelectorAll = () => [];
  const finished = [];
  createReplaySession(container, {
    bars: BARS,
    revealFrom: 4,
    startBalance: 10000,
    timeframe: 'H1',
    events: EVENTS,
    speedMs: 800,
    onFinish(st) {
      finished.push(st);
    },
  });
  const host = container.querySelector('.js-feed');
  const ul = host.children[0];
  return {
    host,
    ul,
    next: container.querySelector('.js-next'),
    restart: container.querySelector('.js-restart'),
    finished,
  };
}

/* Gom text của cả phần tử con (tin phụ cùng giờ được append vào li). */
const collectText = (el) => [el.innerHTML, ...(el.children || []).map(collectText)].join('\n');
const feedTexts = (ul) => ul.children.map(collectText).join('\n');

test('V3-03: mới mở phiên, lịch đã qua hiện kết quả, lịch trong 24 nến hiện "Sắp có" kèm kỳ trước', () => {
  const { ul } = makeSession();
  const txt = feedTexts(ul);
  assert.equal(ul.children.length, 4, `phải hiện 4 dòng: nhãn khối Sắp tới + 1 mục sắp có + nhãn khối Đã xảy ra + 1 mục đã qua (thực tế: ${txt})`);
  assert.equal(ul.children[0].textContent, 'Sắp tới', `phải có nhãn khối Sắp tới (thực tế: ${txt})`);
  assert.equal(ul.children[2].textContent, 'Đã xảy ra', `phải có nhãn khối Đã xảy ra (thực tế: ${txt})`);
  assert.ok(txt.includes('Sắp có'), `phải có mục Sắp có (thực tế: ${txt})`);
  assert.ok(txt.includes('kỳ trước 200 nghìn'), `mục sắp có phải kèm kỳ trước (thực tế: ${txt})`);
  assert.ok(txt.includes('còn 2 nến'), `phải đếm số nến tới sự kiện (thực tế: ${txt})`);
  assert.ok(txt.includes('Thực tế') && txt.includes('120 nghìn'), `mục đã qua phải hiện số thực tế (thực tế: ${txt})`);
  assert.ok(txt.includes('−2,50 USD'), `phải hiện mức vàng chạy trong nến chứa tin (thực tế: ${txt})`);
  assert.ok(!txt.includes('Thực tế 200'), 'mục sắp có không được lộ số thực tế');
  assert.ok(!txt.includes('Tin bất ngờ'), `tin bất ngờ chưa được lộ (thực tế: ${txt})`);
  assert.ok(!txt.includes('Lịch xa'), `sự kiện ngoài 24 nến không được lộ (thực tế: ${txt})`);
});

test('V3-03: tin bất ngờ chỉ hiện khi phát lại tới đúng nến của nó', () => {
  const { ul, next } = makeSession();
  next.click();
  assert.ok(!feedTexts(ul).includes('Tin bất ngờ'), 'tới nến 5 (chưa đủ) tin vẫn ẩn');
  next.click();
  assert.ok(feedTexts(ul).includes('Tin bất ngờ'), 'tới nến 6 tin bất ngờ phải hiện');
  assert.ok(!feedTexts(ul).includes('Thực tế 200'), 'nến chứa lịch sắp tới chưa đóng thì chưa có số thực tế');
  next.click();
  assert.ok(feedTexts(ul).includes('Lịch sắp tới'), 'lịch sắp tới vẫn hiển thị sau khi đã qua');
  assert.ok(!feedTexts(ul).includes('Sắp có'), 'sự kiện đã qua không còn nhãn Sắp có');
});

test('V3-03: Chạy lại đưa dòng sự kiện về trạng thái ban đầu', () => {
  const { ul, next, restart } = makeSession();
  for (let i = 0; i < 5; i++) next.click();
  assert.ok(feedTexts(ul).includes('Tin bất ngờ'), 'trước khi chạy lại tin đã hiện');
  restart.click();
  const txt = feedTexts(ul);
  assert.equal(ul.children.length, 4, `chạy lại phải về đúng 4 dòng ban đầu (thực tế: ${txt})`);
  assert.ok(txt.includes('Sắp có') && txt.includes('120 nghìn'), txt);
  assert.ok(!txt.includes('Tin bất ngờ'), 'tin bất ngờ phải ẩn trở lại sau khi chạy lại');
  next.click();
  next.click();
  assert.ok(feedTexts(ul).includes('Tin bất ngờ'), 'phát lại tiếp vẫn hiện tin đúng lúc');
});

test('V3-03: phiên không có sự kiện thì hiện trạng thái rỗng', () => {
  const cache = new Map();
  const container = makeEl('div');
  container.querySelector = (sel) => {
    if (!cache.has(sel)) cache.set(sel, makeEl(sel.includes('canvas') ? 'canvas' : 'div'));
    return cache.get(sel);
  };
  container.querySelectorAll = () => [];
  createReplaySession(container, {
    bars: BARS,
    revealFrom: 4,
    timeframe: 'H1',
    events: [],
  });
  const ul = container.querySelector('.js-feed').children[0];
  assert.equal(ul.children.length, 1);
  assert.ok(ul.children[0].innerHTML.includes('Chưa có sự kiện'), 'phải có trạng thái rỗng');
});

test('V3-03: TF_SECONDS đủ 4 khung cho đếm nến', () => {
  assert.equal(TF_SECONDS.M15, 900);
  assert.equal(TF_SECONDS.H1, 3600);
  assert.equal(TF_SECONDS.H4, 14400);
  assert.equal(TF_SECONDS.D1, 86400);
});
