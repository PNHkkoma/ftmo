export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export function toQuery(params) {
  const q = new URLSearchParams();
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== '') q.set(k, String(v));
    }
  }
  const s = q.toString();
  return s ? `?${s}` : '';
}

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(path, options);
  } catch (err) {
    throw new ApiError('Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.');
  }
  let data = null;
  try {
    const text = await res.text();
    if (text) data = JSON.parse(text);
  } catch (err) {
    data = null;
  }
  if (!res.ok) {
    const detail = data && (data.detail ?? data.error ?? data.message);
    if (detail) throw new ApiError(String(detail), res.status);
    if (res.status === 404) throw new ApiError('Không tìm thấy dữ liệu yêu cầu.', 404);
    if (res.status === 422) throw new ApiError('Tham số không hợp lệ.', 422);
    throw new ApiError(`Lỗi máy chủ (HTTP ${res.status}).`, res.status);
  }
  return data;
}

export const api = {
  getPrice: () => request('/api/price'),
  getStatus: () => request('/api/status'),
  getHistory: (params = {}) => request(`/api/history${toQuery(historyParams(params))}`),
  getContext: (params = {}) => request(`/api/context${toQuery(params)}`),
  explain: (payload) =>
    request('/api/explain', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload ?? {}),
    }),
  getEvents: () => request('/api/events'),
  getLegends: () => request('/api/legends'),
  getScenarios: () => request('/api/scenarios'),
  getScenario: (id) => request(`/api/scenarios/${encodeURIComponent(id)}`),
  postAnalysis: (body) =>
    request('/api/analysis', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body ?? {}),
    }),
};

// GET /api/history theo hợp đồng V2: chỉ timeframe, bars, window, seed, year.
const HISTORY_KEYS = ['timeframe', 'bars', 'window', 'seed', 'year'];

function historyParams(params = {}) {
  const out = {};
  for (const key of HISTORY_KEYS) {
    if (params[key] !== undefined && params[key] !== null && params[key] !== '') {
      out[key] = params[key];
    }
  }
  return out;
}

export function errorMessage(err) {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error && err.message) return err.message;
  return 'Đã có lỗi không xác định. Vui lòng thử lại.';
}

const priceFmt = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const intFmt = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 });

export function formatPrice(value) {
  const n = Number(value);
  if (!isFinite(n)) return '—';
  return priceFmt.format(n);
}

export function formatInt(value) {
  const n = Number(value);
  if (!isFinite(n)) return '—';
  return intFmt.format(n);
}

export function formatClock(iso) {
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  return d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
}

export function formatDateTime(iso) {
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  const day = String(d.getDate()).padStart(2, '0');
  const month = String(d.getMonth() + 1).padStart(2, '0');
  return `${day}/${month}/${d.getFullYear()} ${d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}`;
}

// Giờ Việt Nam (UTC+7): dịch mốc thời gian +7 giờ rồi đọc bằng getter UTC,
// để hiển thị giống nhau ở mọi múi giờ máy người dùng.
const VN_OFFSET_MS = 7 * 3600 * 1000;

function toDate(value) {
  if (value === null || value === undefined || value === '') return null;
  let ms;
  if (value instanceof Date) ms = value.getTime();
  else if (typeof value === 'number') ms = value > 1e12 ? value : value * 1000;
  else ms = new Date(value).getTime();
  if (!Number.isFinite(ms)) return null;
  return new Date(ms + VN_OFFSET_MS);
}

function vnParts(value) {
  const d = toDate(value);
  if (!d) return null;
  const day = String(d.getUTCDate()).padStart(2, '0');
  const month = String(d.getUTCMonth() + 1).padStart(2, '0');
  const year = d.getUTCFullYear();
  const time = `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`;
  return { day, month, year, time };
}

export function formatVNDate(value) {
  const p = vnParts(value);
  return p ? `${p.day}/${p.month}/${p.year}` : '';
}

export function formatVNTime(value) {
  const p = vnParts(value);
  return p ? p.time : '';
}

export function formatVNDateTime(value) {
  const p = vnParts(value);
  return p ? `${p.day}/${p.month}/${p.year} ${p.time}` : '';
}

export function formatVNDateTimeFull(value) {
  const text = formatVNDateTime(value);
  return text ? `${text} (giờ Việt Nam)` : '';
}

/**
 * Tên miền gọn từ URL để hiện thay cho đường dẫn dài:
 * "https://www.bloomberg.com/a/b?x=1" → "bloomberg.com". Liên kết nội bộ (#/…)
 * hoặc không đọc được hostname thì trả nguyên chuỗi gốc.
 */
export function shortDomain(url) {
  const raw = String(url ?? '').trim();
  if (!raw) return '';
  if (raw.startsWith('#') || raw.startsWith('/')) return raw;
  try {
    const u = new URL(raw);
    const host = u.hostname.replace(/^www\./i, '');
    return host || raw;
  } catch (err) {
    return raw;
  }
}
