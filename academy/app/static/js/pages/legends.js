/* Huyền thoại — trang #/huyen-thoai.
   Kho chuyện các trader nổi tiếng với vàng (GET /api/legends): thẻ từng người,
   bấm mở chi tiết: chuyện, bài học, áp dụng cho bạn, cẩn thận, khối
   "Thử trên giá vàng thật" (bảng rows + conclusion từ phép thử), bài học liên
   quan và nguồn. Chuyện kể lại từ nguồn công khai, không phải lời khuyên đầu tư. */

import { api, ApiError, errorMessage, shortDomain } from '../api.js';
import { findLesson } from '../lessons-data.js';

function escapeHtml(s) {
  return String(s ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

/**
 * Chuẩn hóa dữ liệu /api/legends: nhận {legends, experiments} hoặc một mảng
 * huyền thoại thuần; mỗi mục có thể kèm sẵn `experiment_result` từ máy chủ.
 */
export function normalizeLegendsPayload(data) {
  const collect = (list) => {
    const legends = (Array.isArray(list) ? list : []).filter((x) => x && typeof x === 'object');
    const experiments = {};
    for (const item of legends) {
      const key = item.experiment;
      if (key && item.experiment_result && typeof item.experiment_result === 'object') {
        experiments[key] = item.experiment_result;
      }
    }
    return { legends, experiments };
  };
  if (Array.isArray(data)) return collect(data);
  const obj = data && typeof data === 'object' ? data : {};
  const fromList =
    Array.isArray(obj.legends) ? obj.legends : Array.isArray(obj.items) ? obj.items : null;
  if (fromList) {
    const merged = collect(fromList);
    if (obj.experiments && typeof obj.experiments === 'object' && !Array.isArray(obj.experiments)) {
      return { legends: merged.legends, experiments: { ...obj.experiments, ...merged.experiments } };
    }
    return merged;
  }
  const experiments =
    obj.experiments && typeof obj.experiments === 'object' && !Array.isArray(obj.experiments)
      ? obj.experiments
      : {};
  return { legends: [], experiments };
}

/** Chuẩn hóa một phép thử: {title, rows:[{label,value}], conclusion}. */
export function normalizeExperiment(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const rows = Array.isArray(raw.rows)
    ? raw.rows
        .filter((r) => r && typeof r === 'object')
        .map((r) => ({ label: String(r.label ?? ''), value: String(r.value ?? '') }))
        .filter((r) => r.label !== '')
    : [];
  return {
    title: String(raw.title ?? '').trim(),
    rows,
    conclusion: String(raw.conclusion ?? '').trim(),
  };
}

function initials(name) {
  const parts = String(name || '')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (!parts.length) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function experimentHtml(legend, experiments) {
  const key = legend.experiment;
  if (!key) return '';
  const exp = normalizeExperiment(experiments[key]);
  if (!exp) {
    return `
      <section class="lg-exp">
        <h4>Thử trên giá vàng thật</h4>
        <p class="muted small">Máy chủ chưa trả kết quả phép thử “${escapeHtml(key)}” cho bài học này.</p>
      </section>`;
  }
  return `
    <section class="lg-exp">
      <h4>Thử trên giá vàng thật${exp.title ? `: ${escapeHtml(exp.title)}` : ''}</h4>
      ${
        exp.rows.length
          ? `<div class="table-wrap"><table class="table">
              <tbody>
                ${exp.rows.map((r) => `<tr><th scope="row">${escapeHtml(r.label)}</th><td class="num">${escapeHtml(r.value)}</td></tr>`).join('')}
              </tbody>
            </table></div>`
          : '<p class="muted small">Phép thử chưa có số liệu.</p>'
      }
      ${exp.conclusion ? `<p class="lg-conclusion"><b>Kết luận trung thực:</b> ${escapeHtml(exp.conclusion)}</p>` : ''}
    </section>`;
}

function detailHtml(legend, experiments) {
  const apply = Array.isArray(legend.apply) ? legend.apply.filter(Boolean) : [];
  const related = Array.isArray(legend.related) ? legend.related.filter(Boolean) : [];
  const sources = Array.isArray(legend.sources) ? legend.sources.filter(Boolean) : [];
  const experts = Array.isArray(legend.experts) ? legend.experts.filter((x) => x && typeof x === 'object') : [];
  const expertsHtml = experts.length
    ? `<h4>Chuyên gia gắn với chuyện này</h4>
       <ul class="lg-experts">${experts
         .map((e) => {
           const who = escapeHtml(String(e.who || e.name || ''));
           const view = escapeHtml(String(e.view || ''));
           const url = typeof e.url === 'string' && e.url ? e.url : null;
           return `<li>${who ? `<b>${who}</b>` : ''}${who && view ? ' — ' : ''}${view}${
             url
               ? ` <a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(shortDomain(url))}</a>`
               : ''
           }</li>`;
         })
         .join('')}</ul>`
    : '';
  return `
    <h4>Chuyện</h4>
    <p>${escapeHtml(String(legend.story || ''))}</p>
    <h4>Bài học</h4>
    <p class="lg-lesson">${escapeHtml(String(legend.lesson || ''))}</p>
    ${
      apply.length
        ? `<h4>Áp dụng cho bạn</h4><ul class="lg-apply">${apply.map((a) => `<li>${escapeHtml(String(a))}</li>`).join('')}</ul>`
        : ''
    }
    ${legend.caution ? `<h4>Cẩn thận</h4><p class="lg-caution">${escapeHtml(String(legend.caution))}</p>` : ''}
    ${expertsHtml}
    ${experimentHtml(legend, experiments)}
    ${
      related.length
        ? `<h4>Bài học liên quan</h4><p class="lg-related">${related
            .map((id) => {
              const lesson = findLesson(String(id));
              const label = lesson && lesson.title ? lesson.title : String(id);
              return `<a class="badge" href="#/hoc/${encodeURIComponent(String(id))}">${escapeHtml(label)}</a>`;
            })
            .join(' ')}</p>`
        : ''
    }
    ${
      sources.length
        ? `<h4>Nguồn</h4><ul class="lg-sources">${sources
            .map(
              (url) =>
                `<li><a href="${escapeHtml(String(url))}" target="_blank" rel="noopener noreferrer">${escapeHtml(shortDomain(String(url)))}</a></li>`
            )
            .join('')}</ul>`
        : ''
    }`;
}

function cardHtml(legend, experiments, index) {
  const name = String(legend.name || 'Không tên');
  const knownFor = String(legend.known_for || '');
  return `
    <article class="lg-card" data-id="${escapeHtml(String(legend.id || index))}">
      <div class="lg-card-head">
        <span class="card-mark" aria-hidden="true">${escapeHtml(initials(name))}</span>
        <div class="lg-card-title">
          <h3>${escapeHtml(name)}</h3>
          ${knownFor ? `<p class="muted small">${escapeHtml(knownFor)}</p>` : ''}
        </div>
      </div>
      <button type="button" class="btn small js-lg-more" aria-expanded="false">Xem chi tiết</button>
      <div class="lg-detail" hidden>${detailHtml(legend, experiments)}</div>
    </article>`;
}

async function fetchLegends() {
  if (typeof api.getLegends !== 'function') {
    throw new ApiError('Máy chủ chưa có API kho huyền thoại (api.getLegends chưa được thêm vào js/api.js).');
  }
  return api.getLegends();
}

export async function render(root) {
  root.innerHTML = `
    <div class="stack">
      <div>
        <h1 class="page-title">Huyền thoại</h1>
        <p class="muted">Những người từng thắng — và từng thua rất đau — với vàng. Mỗi chuyện đều có
        bài học, cách áp dụng, điểm cần cẩn thận, và một phép thử trên <strong>giá thật
        XAU/USD</strong> để bạn tự kiểm bài học đó còn đúng không.</p>
        <p class="disclaimer">Chuyện kể lại từ nguồn công khai, không phải lời khuyên đầu tư.</p>
      </div>
      <div id="lg-body"><div class="page-loading">Đang tải kho huyền thoại…</div></div>
    </div>`;

  const body = root.querySelector('#lg-body');

  async function load() {
    body.innerHTML = '<div class="page-loading">Đang tải kho huyền thoại…</div>';
    try {
      const data = await fetchLegends();
      const { legends, experiments } = normalizeLegendsPayload(data);
      if (!legends.length) {
        body.innerHTML = `
          <section class="panel center">
            <h2>Kho huyền thoại đang trống</h2>
            <p class="muted">Máy chủ chưa có dữ liệu legends.json hoặc API chưa trả mục nào.</p>
          </section>`;
        return;
      }
      body.innerHTML = `
        <div class="lg-grid">
          ${legends.map((legend, i) => cardHtml(legend, experiments, i)).join('')}
        </div>
        <p class="disclaimer">Chuyện kể lại từ nguồn công khai, không phải lời khuyên đầu tư. Phép thử tính trên dữ liệu giá thật, kết quả quá khứ không bảo đảm tương lai.</p>`;
      body.querySelectorAll('.js-lg-more').forEach((btn) => {
        btn.addEventListener('click', () => {
          const card = btn.closest('.lg-card');
          const detail = card && card.querySelector('.lg-detail');
          if (!detail) return;
          const open = detail.hidden;
          /* Mở thẻ này thì thẻ khác tự đóng — cùng lúc chỉ một thẻ mở. */
          body.querySelectorAll('.lg-card.lg-open').forEach((other) => {
            if (other === card) return;
            other.classList.remove('lg-open');
            const otherDetail = other.querySelector('.lg-detail');
            const otherBtn = other.querySelector('.js-lg-more');
            if (otherDetail) otherDetail.hidden = true;
            if (otherBtn) {
              otherBtn.setAttribute('aria-expanded', 'false');
              otherBtn.textContent = 'Xem chi tiết';
            }
          });
          detail.hidden = !open;
          card.classList.toggle('lg-open', open);
          btn.setAttribute('aria-expanded', String(open));
          btn.textContent = open ? 'Thu gọn' : 'Xem chi tiết';
        });
      });
    } catch (err) {
      console.error(err);
      body.innerHTML = `
        <section class="panel error-panel">
          <h2>Không tải được kho huyền thoại</h2>
          <p class="muted">${escapeHtml(errorMessage(err))}</p>
          <button type="button" class="btn js-lg-retry">Thử lại</button>
        </section>`;
      body.querySelector('.js-lg-retry').addEventListener('click', load);
    }
  }

  await load();
  return function cleanup() {};
}
