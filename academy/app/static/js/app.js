import { api, formatPrice, formatClock, errorMessage, formatVNDate, formatVNDateTime } from './api.js';

const ROUTES = [
  { pattern: 'tong-quan', page: 'home' },
  { pattern: 'hoc', page: 'learn', param: 'bai' },
  { pattern: 'theo-doi', page: 'track' },
  { pattern: 'demo', page: 'demo' },
  { pattern: 'phan-tich', page: 'analysis' },
  { pattern: 'gia-lap', page: 'scenarios', param: 'id' },
  { pattern: 'luyen-tin-hieu', page: 'drill' },
  { pattern: 'su-kien', page: 'events' },
  { pattern: 'huyen-thoai', page: 'legends' },
];

const PAGE_TITLES = {
  home: 'Tổng quan',
  learn: 'Học',
  track: 'Theo dõi',
  demo: 'Demo huấn luyện',
  analysis: 'Phân tích',
  scenarios: 'Giả lập',
  drill: 'Luyện tín hiệu',
  events: 'Sự kiện',
  legends: 'Huyền thoại',
};

function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function parseHash() {
  const raw = location.hash.replace(/^#\/?/, '');
  const qIndex = raw.indexOf('?');
  const pathPart = qIndex >= 0 ? raw.slice(0, qIndex) : raw;
  const queryPart = qIndex >= 0 ? raw.slice(qIndex + 1) : '';
  const parts = pathPart ? pathPart.replace(/\/+$/, '').split('/').filter(Boolean) : [];
  if (!parts.length) return null;
  const route = ROUTES.find((r) => r.pattern === parts[0]);
  if (!route) return { unknown: parts[0] };
  const params = {};
  if (queryPart) {
    for (const [key, value] of new URLSearchParams(queryPart)) params[key] = value;
  }
  if (route.param && parts[1]) params[route.param] = decodeURIComponent(parts[1]);
  return { page: route.page, params };
}

function setActiveNav(page) {
  document.querySelectorAll('.nav a').forEach((a) => {
    a.classList.toggle('active', a.dataset.route === page);
  });
}

let renderSeq = 0;
let cleanup = null;

async function render() {
  const seq = ++renderSeq;
  const root = document.getElementById('view');
  const shell = document.getElementById('app-shell');
  if (cleanup) {
    try {
      cleanup();
    } catch (err) {
      console.error(err);
    }
    cleanup = null;
  }
  closeMobileNav(shell);
  const route = parseHash();

  if (!route || route.unknown) {
    setActiveNav(null);
    document.title = 'Không tìm thấy trang — Gold Academy';
    root.innerHTML = `
      <section class="panel center">
        <h1>Không tìm thấy trang</h1>
        <p class="muted">Đường dẫn #/${escapeHtml(route && route.unknown ? route.unknown : '')} không tồn tại.</p>
        <p><a class="btn primary" href="#/tong-quan">Về Tổng quan</a></p>
      </section>`;
    return;
  }

  setActiveNav(route.page);
  document.title = `${PAGE_TITLES[route.page] || 'Gold Academy'} — Gold Academy`;
  root.innerHTML = '<div class="page-loading">Đang tải…</div>';
  try {
    const mod = await import(`./pages/${route.page}.js`);
    if (seq !== renderSeq) return;
    if (typeof mod.render !== 'function') {
      throw new Error(`Trang "${route.page}" thiếu hàm render().`);
    }
    root.innerHTML = '';
    const result = mod.render(root, route.params || {});
    let maybeCleanup = null;
    if (result && typeof result.then === 'function') {
      maybeCleanup = await result;
    } else {
      maybeCleanup = result;
    }
    if (seq !== renderSeq) {
      if (typeof maybeCleanup === 'function') {
        try {
          maybeCleanup();
        } catch (err) {
          console.error(err);
        }
      }
      return;
    }
    if (typeof maybeCleanup === 'function') cleanup = maybeCleanup;
  } catch (err) {
    if (seq !== renderSeq) return;
    console.error(err);
    root.innerHTML = `
      <section class="panel error-panel">
        <h1>Không tải được trang</h1>
        <p class="muted">${escapeHtml(errorMessage(err))}</p>
        <p><a class="btn" href="#/tong-quan">Về Tổng quan</a></p>
      </section>`;
  }
}

function closeMobileNav(shell) {
  const el = shell || document.getElementById('app-shell');
  if (el) el.classList.remove('nav-open');
  const toggle = document.getElementById('menu-toggle');
  if (toggle) toggle.setAttribute('aria-expanded', 'false');
}

function setupMobileNav() {
  const shell = document.getElementById('app-shell');
  const toggle = document.getElementById('menu-toggle');
  if (!shell || !toggle) return;
  toggle.addEventListener('click', () => {
    const open = shell.classList.toggle('nav-open');
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Đóng menu điều hướng' : 'Mở menu điều hướng');
  });
  document.querySelectorAll('.nav a').forEach((a) => {
    a.addEventListener('click', () => closeMobileNav(shell));
  });
}

const priceBox = document.getElementById('topbar-price');
const footerData = document.getElementById('footer-data');

/* Chân trang: "Giá tới …, lịch kinh tế tới …" từ GET /api/status (giờ Việt Nam). */
async function refreshFooterStatus() {
  if (!footerData) return;
  try {
    if (typeof api.getStatus !== 'function') throw new Error('api.getStatus chưa sẵn sàng');
    const status = await api.getStatus();
    const meta = (status && status.meta) || {};
    const parts = [];
    if (meta.price_to) parts.push(`Giá tới ${formatVNDateTime(meta.price_to)}`);
    if (meta.calendar_actual_to) parts.push(`lịch kinh tế tới ${formatVNDate(meta.calendar_actual_to)}`);
    if (meta.macro_to) parts.push(`vĩ mô tới ${formatVNDate(meta.macro_to)}`);
    if (meta.updated_at) parts.push(`cập nhật lúc ${formatVNDateTime(meta.updated_at)}`);
    footerData.textContent = parts.length
      ? `${parts.join(' · ')} (giờ Việt Nam). Giá là XAU/USD thật; tài khoản giao dịch vẫn là tài khoản ảo.`
      : 'Máy chủ chưa ghi nhận dữ liệu. Giá là XAU/USD thật; tài khoản giao dịch vẫn là tài khoản ảo.';
  } catch (err) {
    console.error(err);
    footerData.textContent =
      'Chưa đọc được trạng thái dữ liệu từ máy chủ. Giá là XAU/USD thật; tài khoản giao dịch vẫn là tài khoản ảo.';
  }
}

async function refreshPrice() {
  if (!priceBox) return;
  priceBox.classList.add('is-loading');
  try {
    const data = await api.getPrice();
    if (data && data.price !== null && data.price !== undefined && isFinite(Number(data.price))) {
      const meta = [data.source, data.as_of ? formatClock(data.as_of) : ''].filter(Boolean).join(' · ');
      priceBox.classList.remove('is-error');
      priceBox.title = `Giá vàng thế giới${data.as_of ? ' lúc ' + formatClock(data.as_of) : ''}${data.source ? ' — nguồn: ' + data.source : ''}`;
      priceBox.innerHTML = `
        <span class="price-symbol">XAU</span>
        <span class="price-value">${escapeHtml(formatPrice(data.price))}</span>
        <span class="price-unit">USD/oz</span>
        ${meta ? `<span class="price-meta">${escapeHtml(meta)}</span>` : ''}`;
    } else {
      const msg = (data && data.error) || 'Chưa có dữ liệu giá vàng.';
      priceBox.classList.add('is-error');
      priceBox.title = msg;
      priceBox.innerHTML = `<span class="price-symbol">XAU</span><span class="price-error">Không lấy được giá vàng</span>`;
    }
  } catch (err) {
    console.error(err);
    const msg = errorMessage(err);
    priceBox.classList.add('is-error');
    priceBox.title = msg;
    priceBox.innerHTML = `<span class="price-symbol">XAU</span><span class="price-error">Không lấy được giá vàng</span>`;
  } finally {
    priceBox.classList.remove('is-loading');
  }
}

function setupPriceTicker() {
  if (!priceBox) return;
  refreshPrice();
  setInterval(refreshPrice, 60000);
  priceBox.addEventListener('click', refreshPrice);
  priceBox.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      refreshPrice();
    }
  });
}

function init() {
  if (!location.hash) history.replaceState(null, '', '#/tong-quan');
  setupMobileNav();
  setupPriceTicker();
  refreshFooterStatus();
  window.addEventListener('hashchange', () => {
    refreshFooterStatus();
    render();
  });
  render();
}

init();
