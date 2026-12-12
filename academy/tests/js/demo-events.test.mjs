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
    handlers: {},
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

const { createReplaySession } = await import('../../app/static/js/pages/demo.js');

const BARS = Array.from({ length: 10 }, (_, i) => ({
  t: 1700000000 + i * 3600,
  o: 2600 + i,
  h: 2605 + i,
  l: 2595 + i,
  c: 2602 + i,
}));

const EVENTS = [
  { bar: 1, text: 'Sự kiện đã lộ sẵn A' },
  { bar: 3, text: 'Sự kiện đã lộ sẵn B' },
  { bar: 5, text: 'Sự kiện tương lai A' },
  { bar: 8, text: 'Sự kiện tương lai B' },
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
    spread: new Array(BARS.length).fill(0.35),
    slippage: new Array(BARS.length).fill(0.05),
    revealFrom: 4,
    startBalance: 10000,
    timeframe: 'H1',
    events: EVENTS,
    speedMs: 800,
    onFinish(st) {
      finished.push(st);
    },
  });
  return {
    feed: container.querySelector('.js-feed'),
    next: container.querySelector('.js-next'),
    restart: container.querySelector('.js-restart'),
    finished,
  };
}

const feedTexts = (feed) => feed.children.map((li) => li.innerHTML).join('\n');

test('V3-03: mới mở phiên chỉ hiện sự kiện thuộc phần nến lộ sẵn, không lộ sự kiện tương lai', () => {
  const { feed } = makeSession();
  const txt = feedTexts(feed);
  assert.equal(feed.children.length, 2, `phải hiện đúng 2 sự kiện đã lộ sẵn (thực tế: ${txt})`);
  assert.ok(txt.includes('Nến 2') && txt.includes('Nến 4'), `phần lộ sẵn là nến 2 và nến 4 (thực tế: ${txt})`);
  assert.ok(!txt.includes('Nến 6'), `không được lộ sự kiện tương lai ở nến 6 (thực tế: ${txt})`);
  assert.ok(!txt.includes('Nến 9'), `không được lộ sự kiện tương lai ở nến 9 (thực tế: ${txt})`);
});

test('V3-03: sự kiện chỉ hiện khi phát lại tới đúng nến (ev.bar <= nến hiện tại)', () => {
  const { feed, next } = makeSession();
  next.click();
  assert.equal(feed.children.length, 2, 'nến 5 chưa có sự kiện nên feed không đổi');
  next.click();
  assert.equal(feed.children.length, 3, 'tới nến 6 phải hiện đúng sự kiện nến 6');
  assert.ok(feedTexts(feed).includes('Nến 6'));
  next.click();
  next.click();
  assert.equal(feed.children.length, 3, 'nến 7, 8 không có sự kiện thì feed không đổi');
  next.click();
  assert.equal(feed.children.length, 4, 'tới nến 9 phải hiện sự kiện nến 9');
  assert.ok(feedTexts(feed).includes('Nến 9'));
});

test('V3-03: Chạy lại xóa các sự kiện đã hiện, chỉ hiện lại phần lộ sẵn ban đầu', () => {
  const { feed, next, restart, finished } = makeSession();
  for (let i = 0; i < 5; i++) next.click();
  assert.equal(feed.children.length, 4, 'trước khi chạy lại đã hiện 4 sự kiện');
  assert.equal(finished.length, 0, 'phiên chưa kết thúc');
  restart.click();
  const txt = feedTexts(feed);
  assert.equal(feed.children.length, 2, `chạy lại phải xóa sự kiện đã hiện, chỉ còn phần lộ sẵn (thực tế: ${txt})`);
  assert.ok(txt.includes('Nến 2') && txt.includes('Nến 4'), `phần lộ sẵn phải hiện lại (thực tế: ${txt})`);
  assert.ok(!txt.includes('Nến 6'), `không được lộ lại sự kiện tương lai nến 6 (thực tế: ${txt})`);
  assert.ok(!txt.includes('Nến 9'), `không được lộ lại sự kiện tương lai nến 9 (thực tế: ${txt})`);
  next.click();
  next.click();
  const txt2 = feedTexts(feed);
  assert.equal(feed.children.length, 3, 'chạy lại xong vẫn phát lại bình thường, sự kiện nến 6 hiện đúng lúc');
  assert.ok(txt2.includes('Nến 6'), txt2);
});
