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
  getHistory: (params = {}) => request(`/api/history${toQuery(params)}`),
  getScenarios: () => request('/api/scenarios'),
  getScenario: (id) => request(`/api/scenarios/${encodeURIComponent(id)}`),
  postAnalysis: (body) =>
    request('/api/analysis', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body ?? {}),
    }),
};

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
