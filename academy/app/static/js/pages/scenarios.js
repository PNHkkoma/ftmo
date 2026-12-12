import { api, errorMessage, formatVNDateTime } from '../api.js';
import { load, save } from '../storage.js';
import {
  TIMEFRAMES,
  createReplaySession,
  escapeHtml,
  fmtMoney,
  fmtInt,
  fmtPrice,
  pnlClass,
} from './demo.js';

const LEVEL_META = {
  de: {
    label: 'Dễ',
    badge: 'badge green',
    mark: 'D',
    intro: 'Nhịp giá dễ đọc, phù hợp để làm quen nhịp phát lại và cách đặt lệnh.',
  },
  trung_binh: {
    label: 'Trung bình',
    badge: 'badge',
    mark: 'T',
    intro: 'Có tin tức, bẫy giá và cú giật — cần xác nhận tín hiệu trước khi vào lệnh.',
  },
  kho: {
    label: 'Khó',
    badge: 'badge gold',
    mark: 'K',
    intro: 'Biến động mạnh, tin lớn và cú sốc — đòi hỏi kỷ luật và quản trị rủi ro chặt.',
  },
  sieu_ky_la: {
    label: 'Siêu kỳ lạ',
    badge: 'badge red',
    mark: 'X',
    intro: 'Trường hợp hiếm gặp: flash crash, gap cuối tuần, biến động cực lớn trong ngày.',
  },
};

const LEVEL_ORDER = ['de', 'trung_binh', 'kho', 'sieu_ky_la'];
const RESULTS_KEY = 'gia-lap.ketqua';

function loadResults() {
  const r = load(RESULTS_KEY, {});
  return r && typeof r === 'object' && !Array.isArray(r) ? r : {};
}

function timeframeLabel(tf) {
  const found = TIMEFRAMES.find((o) => o.v === tf);
  return found ? found.v : tf;
}

function periodText(period) {
  if (!period || !period.from || !period.to) return '';
  return `${formatVNDateTime(period.from)} → ${formatVNDateTime(period.to)} (giờ Việt Nam)`;
}

function scenarioCard(item, result) {
  const meta = LEVEL_META[item.level] || { mark: '?' };
  const resultLine = result
    ? `<p class="scn-result small">Lần trước: <strong class="${pnlClass(result.pnl)}">${fmtMoney(
        result.pnl
      )} USD</strong> · ${fmtInt(result.trades)} lệnh · thắng ${fmtPrice(result.winRate)}%</p>`
    : '<p class="scn-result small muted">Chưa thử — bắt đầu ngay.</p>';
  const periodLine = item.period ? `<p class="scn-result small muted">${escapeHtml(periodText(item.period))}</p>` : '';
  return `
    <a class="card scn-card" href="#/gia-lap/${encodeURIComponent(item.id)}">
      <span class="card-mark" aria-hidden="true">${meta.mark}</span>
      <h3>${escapeHtml(item.title)}</h3>
      <p>${escapeHtml(item.summary)}</p>
      ${periodLine}
      ${resultLine}
    </a>`;
}

function renderList(root) {
  root.innerHTML = '<div class="page-loading">Đang tải danh sách tình huống…</div>';
  return api
    .getScenarios()
    .then((items) => {
      if (!Array.isArray(items) || !items.length) {
        root.innerHTML = `
          <h1 class="page-title">Giả lập tình huống</h1>
          <section class="panel center">
            <h2>Chưa có tình huống nào</h2>
            <p class="muted">Danh sách đang được cập nhật, hãy quay lại sau.</p>
            <p><a class="btn" href="#/demo">Sang Demo huấn luyện</a></p>
          </section>`;
        return;
      }
      const results = loadResults();
      const groups = LEVEL_ORDER.map((level) => ({
        level,
        items: items.filter((it) => it.level === level),
      })).filter((g) => g.items.length);
      const levelText = LEVEL_ORDER.map((lv) => LEVEL_META[lv].label).join(' → ');
      root.innerHTML = `
        <div class="stack">
          <div>
            <h1 class="page-title">Giả lập tình huống</h1>
            <p class="muted">Tổng cộng <strong>${items.length}</strong> tình huống chia 4 mức: ${escapeHtml(
              levelText
            )}. Mỗi tình huống là một đoạn <strong>giá thật XAU/USD</strong> đã chọn lọc,
            kèm bối cảnh tin tức của chính khoảng thời gian đó và phần rút kinh nghiệm sau khi kết thúc.</p>
            <p><span class="badge green">Giá thật XAU/USD</span></p>
          </div>
          <section class="panel ds-guide">
            <h2>Bắt đầu thế nào?</h2>
            <ol>
              <li>Chọn một tình huống theo mức độ, từ <strong>Dễ</strong> tới <strong>Siêu kỳ lạ</strong> (flash crash, gap cuối tuần, biến động cực lớn…).</li>
              <li>Đọc <strong>Bối cảnh</strong> và <strong>Mục tiêu luyện tập</strong> của tình huống trước khi giao dịch.</li>
              <li>Giao dịch trên bàn phát lại như Demo: <strong>Tới 1 nến</strong> / <strong>Tự chạy</strong>, đặt lệnh Mua/Bán kèm SL, TP.</li>
              <li>Kết thúc phiên để xem tổng kết, ô giải thích từng lệnh và phần <strong>Rút kinh nghiệm</strong>.</li>
            </ol>
          </section>
          ${groups
            .map((g) => {
              const meta = LEVEL_META[g.level];
              return `
          <section>
            <div class="section-head">
              <h2>${escapeHtml(meta.label)}</h2>
              <span class="${meta.badge}">${g.items.length} tình huống</span>
              <span class="muted">${escapeHtml(meta.intro)}</span>
            </div>
            <div class="grid-cards">
              ${g.items.map((it) => scenarioCard(it, results[it.id])).join('')}
            </div>
          </section>`;
            })
            .join('')}
        </div>`;
    })
    .catch((err) => {
      console.error(err);
      root.innerHTML = `
        <h1 class="page-title">Giả lập tình huống</h1>
        <section class="panel error-panel">
          <h2>Không tải được danh sách</h2>
          <p class="muted">${escapeHtml(errorMessage(err))}</p>
          <button type="button" class="btn js-retry">Thử lại</button>
        </section>`;
      root.querySelector('.js-retry').addEventListener('click', () => {
        renderList(root);
      });
      return null;
    });
}

function renderDetail(root, scenarioId) {
  root.innerHTML = '<div class="page-loading">Đang tải tình huống…</div>';
  let session = null;

  function showError(err) {
    const notFound = err && err.status === 404;
    root.innerHTML = `
      <p class="small"><a href="#/gia-lap">← Tất cả tình huống</a></p>
      <section class="panel error-panel">
        <h2>${notFound ? 'Không tìm thấy tình huống' : 'Không tải được tình huống'}</h2>
        <p class="muted">${escapeHtml(errorMessage(err))}</p>
        <p>
          <a class="btn" href="#/gia-lap">Về danh sách tình huống</a>
          ${notFound ? '' : '<button type="button" class="btn js-retry">Thử lại</button>'}
        </p>
      </section>`;
    const retry = root.querySelector('.js-retry');
    if (retry) retry.addEventListener('click', () => renderDetail(root, scenarioId));
  }

  function mountSession(data) {
    if (session) {
      session.destroy();
      session = null;
    }
    const workspace = root.querySelector('.js-workspace');
    workspace.innerHTML = '';
    const period =
      data.period && data.period.from && data.period.to
        ? data.period
        : Array.isArray(data.bars) && data.bars.length
          ? {
              from: new Date(data.bars[0].t * 1000).toISOString(),
              to: new Date(data.bars[data.bars.length - 1].t * 1000).toISOString(),
            }
          : null;
    session = createReplaySession(workspace, {
      bars: data.bars,
      spread: Array.isArray(data.spread) ? data.spread : [],
      slippage: Array.isArray(data.slippage) ? data.slippage : [],
      revealFrom: data.reveal_from,
      startBalance: data.start_balance,
      timeframe: data.timeframe,
      events: data.events,
      speedMs: 800,
      periodText: periodText(period),
      onFinish(st, account, summaryEl) {
        const results = loadResults();
        results[data.id] = {
          pnl: st.pnl,
          trades: st.trades,
          winRate: st.winRate,
          at: new Date().toISOString(),
        };
        save(RESULTS_KEY, results);
        const box = document.createElement('div');
        box.className = 'scn-debrief';
        box.innerHTML = `
          <h3>Rút kinh nghiệm</h3>
          <ol class="debrief-list">
            ${(data.debrief || []).map((d) => `<li>${escapeHtml(d)}</li>`).join('')}
          </ol>
          <div class="order-actions">
            <button type="button" class="btn js-redo">Chạy lại tình huống này</button>
            <a class="btn" href="#/gia-lap">Chọn tình huống khác</a>
          </div>`;
        summaryEl.appendChild(box);
        box.querySelector('.js-redo').addEventListener('click', () => {
          mountSession(data);
          workspace.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
      },
    });
  }

  return api
    .getScenario(scenarioId)
    .then((data) => {
      const meta = LEVEL_META[data.level] || { label: data.level, badge: 'badge' };
      const n = Array.isArray(data.bars) ? data.bars.length : 0;
      const period =
        data.period && data.period.from && data.period.to
          ? data.period
          : n
            ? {
                from: new Date(data.bars[0].t * 1000).toISOString(),
                to: new Date(data.bars[n - 1].t * 1000).toISOString(),
              }
            : null;
      const periodChip = periodText(period);
      root.innerHTML = `
        <div class="stack">
          <div>
            <p class="small" style="margin-bottom:4px"><a href="#/gia-lap">← Tất cả tình huống</a></p>
            <h1 class="page-title">${escapeHtml(data.title)} <span class="${meta.badge}">${escapeHtml(
                meta.label
              )}</span></h1>
            <div class="scn-chips">
              <span class="badge green">Giá thật XAU/USD</span>
              <span class="badge">Khung ${escapeHtml(timeframeLabel(data.timeframe))}</span>
              <span class="badge">${n} nến · lộ từ nến ${fmtInt(data.reveal_from)}</span>
              <span class="badge">Số dư ${fmtInt(data.start_balance)} USD (tài khoản ảo)</span>
              <span class="badge">${(data.events || []).length} sự kiện</span>
              ${periodChip ? `<span class="badge gold">${escapeHtml(periodChip)}</span>` : ''}
            </div>
          </div>
          <section class="panel">
            <h2>Bối cảnh</h2>
            <p>${escapeHtml(data.context)}</p>
          </section>
          <section class="panel">
            <h2>Mục tiêu luyện tập</h2>
            <p>${escapeHtml(data.objective)}</p>
          </section>
          <section class="panel ds-guide">
            <h2>Bắt đầu thế nào?</h2>
            <ol>
              <li>Đọc lại <strong>Bối cảnh</strong> và <strong>Mục tiêu luyện tập</strong> ở trên.</li>
              <li>Dùng <strong>Tới 1 nến</strong> / <strong>Tự chạy</strong> để phát lại diễn biến; lịch kinh tế hiện trước 24 nến, tin bất ngờ chỉ hiện khi tới nến của nó.</li>
              <li>Đặt lệnh Mua/Bán với khối lượng, SL, TP ở panel <strong>Đặt lệnh</strong>; theo dõi Tài khoản ảo bên cạnh.</li>
              <li>Kết thúc phiên để xem tổng kết, ô <strong>Vì sao lệnh này như vậy?</strong> và phần <strong>Rút kinh nghiệm</strong>.</li>
            </ol>
          </section>
          <p class="muted small">Giá thật XAU/USD của khoảng thời gian trên, phát lại từng nến kèm spread từng nến.
          Tài khoản là tài khoản ảo — dữ liệu mang tính giáo dục, không phải khuyến nghị đầu tư.</p>
          <div class="js-workspace"></div>
        </div>`;
      mountSession(data);
      return function cleanup() {
        if (session) {
          session.destroy();
          session = null;
        }
      };
    })
    .catch((err) => {
      console.error(err);
      showError(err);
      return null;
    });
}

export async function render(root, params) {
  if (params && params.id) {
    return renderDetail(root, params.id);
  }
  return renderList(root);
}
