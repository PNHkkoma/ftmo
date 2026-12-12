import { loadProgress, markLessonDone, load, save } from '../storage.js';

function escapeHtml(s) {
  return String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function quizStore() {
  const q = load('quiz', {});
  return q && typeof q === 'object' && !Array.isArray(q) ? q : {};
}

function quizBest(chapterId) {
  const st = quizStore()[chapterId];
  if (!st) return null;
  const best = Number(st.best);
  const total = Number(st.total);
  if (!isFinite(best) || !isFinite(total)) return null;
  return { best, total };
}

function saveQuizScore(chapterId, score, total) {
  const prev = quizBest(chapterId);
  const isNewBest = !prev || score > prev.best;
  if (isNewBest) {
    const store = quizStore();
    store[chapterId] = { best: score, total, ts: new Date().toISOString() };
    save('quiz', store);
  }
  return isNewBest;
}

function lessonIds(chapter) {
  return (Array.isArray(chapter.lessons) ? chapter.lessons : []).map((l) => l.id);
}

function renderSources(sources) {
  if (!Array.isArray(sources)) return '';
  const items = sources
    .filter((s) => s && typeof s.title === 'string' && s.title && typeof s.url === 'string' && s.url)
    .map((s) => {
      const href = escapeHtml(s.url);
      const link = s.url.startsWith('#/')
        ? `<a href="${href}">${escapeHtml(s.title)}</a>`
        : `<a href="${href}" target="_blank" rel="noopener noreferrer">${escapeHtml(s.title)}</a>`;
      return `<li>${link}</li>`;
    })
    .join('');
  if (!items) return '';
  return `
      <aside class="lesson-sources" aria-label="Nguồn tham khảo">
        <h2>Nguồn</h2>
        <ul>${items}</ul>
      </aside>`;
}

function chapterDoneCount(chapter, progress) {
  return lessonIds(chapter).filter((id) => progress[id] === true).length;
}

function errorPanel(title, message, backHref, backLabel) {
  return `
    <section class="panel error-panel">
      <h1 class="page-title">${escapeHtml(title)}</h1>
      <p class="muted">${escapeHtml(message)}</p>
      <p><a class="btn primary" href="${backHref || '#/hoc'}">${escapeHtml(backLabel || 'Về danh sách bài học')}</a></p>
    </section>`;
}

function renderIndex(root, chapters) {
  const progress = loadProgress();
  const allLessons = chapters.flatMap((c) => c.lessons || []);
  const total = allLessons.length;
  const done = allLessons.filter((l) => progress[l.id] === true).length;
  const percent = total ? Math.round((done / total) * 100) : 0;
  const nextLesson = allLessons.find((l) => progress[l.id] !== true) || null;
  const quiz = quizStore();
  const quizDone = chapters.filter((c) => quizBest(c.id)).length;

  root.innerHTML = `
    <div class="stack">
      <section class="hero">
        <h1>Lộ trình học</h1>
        <p>${total} bài học chia thành ${chapters.length} chương, theo thứ tự từ nền tảng tới xây kế hoạch giao dịch.
        Mỗi chương kết thúc bằng bài kiểm tra trắc nghiệm có chấm điểm và giải thích.</p>
        <div class="progress" role="progressbar" aria-valuenow="${percent}" aria-valuemin="0" aria-valuemax="100">
          <div class="progress-fill" style="width:${percent}%"></div>
        </div>
        <p class="muted small">Hoàn thành <strong>${done}/${total}</strong> bài (${percent}%) · Bài kiểm tra đã làm: <strong>${quizDone}/${chapters.length}</strong> chương</p>
        ${
          done === total
            ? '<p><span class="badge green">Chúc mừng, bạn đã học hết toàn bộ bài học!</span></p>'
            : nextLesson
              ? `<p><a class="btn primary" href="#/hoc/${encodeURIComponent(nextLesson.id)}">Tiếp tục: ${escapeHtml(nextLesson.title)}</a></p>`
              : ''
        }
      </section>
      ${chapters.map((ch, i) => renderChapterCard(ch, i, progress, quiz)).join('')}
    </div>`;
}

function renderChapterCard(chapter, index, progress, quiz) {
  const lessons = Array.isArray(chapter.lessons) ? chapter.lessons : [];
  const doneCount = chapterDoneCount(chapter, progress);
  const percent = lessons.length ? Math.round((doneCount / lessons.length) * 100) : 0;
  const best = quizBest(chapter.id);
  return `
    <section class="panel chapter-card" aria-labelledby="ch-${chapter.id}">
      <div class="ch-head">
        <span class="ch-num" aria-hidden="true">${index + 1}</span>
        <div class="ch-head-main">
          <h2 id="ch-${chapter.id}">${escapeHtml(chapter.title)}</h2>
          <p class="muted small ch-summary">${escapeHtml(chapter.summary || '')}</p>
        </div>
        <div class="ch-side">
          ${
            doneCount === lessons.length && lessons.length
              ? '<span class="badge green">Hoàn thành</span>'
              : `<span class="badge">${doneCount}/${lessons.length} bài</span>`
          }
          ${best ? `<span class="badge gold">Quiz ${best.best}/${best.total}</span>` : '<span class="badge">Quiz chưa làm</span>'}
        </div>
      </div>
      <div class="progress ch-progress" role="progressbar" aria-valuenow="${percent}" aria-valuemin="0" aria-valuemax="100">
        <div class="progress-fill" style="width:${percent}%"></div>
      </div>
      <ul class="lesson-list">
        ${lessons
          .map((lesson) => {
            const isDone = progress[lesson.id] === true;
            return `
          <li>
            <a class="lesson-row${isDone ? ' is-done' : ''}" href="#/hoc/${encodeURIComponent(lesson.id)}">
              <span class="lesson-check${isDone ? ' ok' : ''}" aria-hidden="true">${isDone ? '✓' : ''}</span>
              <span class="lesson-name">${escapeHtml(lesson.title)}</span>
              <span class="lesson-meta">${Number(lesson.minutes) || '?'} phút</span>
            </a>
          </li>`;
          })
          .join('')}
        <li>
          <a class="lesson-row quiz-row" href="#/hoc/quiz-${encodeURIComponent(chapter.id)}">
            <span class="lesson-check quiz-mark" aria-hidden="true">?</span>
            <span class="lesson-name">Bài kiểm tra cuối chương</span>
            <span class="lesson-meta">${best ? `Điểm cao nhất: ${best.best}/${best.total}` : 'Chưa làm'}</span>
          </a>
        </li>
      </ul>
    </section>`;
}

function renderLesson(root, mod, lessonId) {
  const lesson = mod.findLesson(lessonId);
  if (!lesson) {
    root.innerHTML = errorPanel(
      'Không tìm thấy bài học',
      'Bài học bạn mở không tồn tại hoặc đã bị đổi mã. Hãy chọn lại từ danh sách chương.',
    );
    return;
  }
  const chapters = mod.CHAPTERS;
  const chapter = chapters.find((c) => c.id === lesson.chapterId) || null;
  const all = mod.ALL_LESSONS;
  const idx = all.findIndex((l) => l.id === lessonId);
  const prev = idx > 0 ? all[idx - 1] : null;
  const next = idx >= 0 && idx < all.length - 1 ? all[idx + 1] : null;
  const progress = loadProgress();
  const done = progress[lessonId] === true;
  const isLastOfChapter = chapter && chapter.lessons[chapter.lessons.length - 1].id === lessonId;
  document.title = `${lesson.title} — Gold Academy`;

  root.innerHTML = `
    <nav class="crumbs" aria-label="Vị trí hiện tại">
      <a href="#/hoc">Học</a><span aria-hidden="true">/</span><span>${escapeHtml(chapter ? chapter.title : '')}</span>
    </nav>
    <article class="panel lesson-page">
      <div class="lesson-head">
        <span class="badge gold">${Number(lesson.minutes) || '?'} phút đọc</span>
        ${done ? '<span class="badge green">✓ Đã học</span>' : ''}
      </div>
      <h1 class="page-title">${escapeHtml(lesson.title)}</h1>
      <div class="lesson-body">${lesson.body || ''}</div>
      ${
        Array.isArray(lesson.keyPoints) && lesson.keyPoints.length
          ? `
      <aside class="key-points" aria-label="Điểm cần ghi nhớ">
        <h2>Ghi nhớ</h2>
        <ul>${lesson.keyPoints.map((k) => `<li>${escapeHtml(k)}</li>`).join('')}</ul>
      </aside>`
          : ''
      }
      ${renderSources(lesson.sources)}
      <p class="small muted lesson-num-note">Số trong ví dụ được làm tròn cho dễ tính, không phải giá hiện tại.</p>
      <div class="lesson-actions">
        <button type="button" id="btn-done" class="btn ${done ? '' : 'primary'}">
          ${done ? 'Bỏ đánh dấu đã học' : 'Đánh dấu đã học'}
        </button>
        ${
          isLastOfChapter
            ? `<a class="btn gold" href="#/hoc/quiz-${encodeURIComponent(chapter.id)}">Làm bài kiểm tra cuối chương</a>`
            : ''
        }
      </div>
      <p class="small muted" id="done-note">
        ${done ? 'Bài này đã được đánh dấu là đã học. Tiến độ lưu trong trình duyệt của bạn.' : 'Sau khi đọc xong, bấm “Đánh dấu đã học” để lưu tiến độ.'}
      </p>
    </article>
    <nav class="lesson-pager" aria-label="Bài trước và bài sau">
      ${
        prev
          ? `<a class="btn" href="#/hoc/${encodeURIComponent(prev.id)}">← Bài trước: ${escapeHtml(prev.title)}</a>`
          : '<span class="btn pager-off" aria-disabled="true">← Bài trước</span>'
      }
      ${
        next
          ? `<a class="btn primary" href="#/hoc/${encodeURIComponent(next.id)}">Bài sau: ${escapeHtml(next.title)} →</a>`
          : '<span class="btn pager-off" aria-disabled="true">Bài sau →</span>'
      }
    </nav>`;

  const btnDone = document.getElementById('btn-done');
  if (btnDone) {
    btnDone.addEventListener('click', () => {
      markLessonDone(lessonId, !done);
      renderLesson(root, mod, lessonId);
    });
  }
}

function renderQuiz(root, mod, chapterId) {
  const chapter = mod.CHAPTERS.find((c) => c.id === chapterId) || null;
  const questions = chapter && Array.isArray(chapter.quiz) ? chapter.quiz : [];
  if (!chapter || !questions.length) {
    root.innerHTML = errorPanel(
      'Không tìm thấy bài kiểm tra',
      'Chương này chưa có bài kiểm tra hoặc mã chương không đúng. Hãy chọn lại từ danh sách chương.',
    );
    return;
  }
  const best = quizBest(chapterId);
  document.title = `Bài kiểm tra: ${chapter.title} — Gold Academy`;

  root.innerHTML = `
    <nav class="crumbs" aria-label="Vị trí hiện tại">
      <a href="#/hoc">Học</a><span aria-hidden="true">/</span><span>${escapeHtml(chapter.title)}</span>
    </nav>
    <section class="panel quiz-page">
      <h1 class="page-title">Bài kiểm tra cuối chương</h1>
      <p class="muted">Chương: <strong>${escapeHtml(chapter.title)}</strong> · ${questions.length} câu trắc nghiệm.
      Chọn một đáp án cho mỗi câu rồi bấm “Nộp bài” để xem điểm và giải thích.</p>
      ${best ? `<p><span class="badge gold">Điểm cao nhất: ${best.best}/${best.total}</span></p>` : ''}
      <form id="quiz-form" novalidate>
        ${questions.map((q, i) => renderQuizQuestion(q, i)).join('')}
        <p class="form-error" id="quiz-error" hidden>Hãy chọn đáp án cho tất cả các câu trước khi nộp bài.</p>
        <div class="quiz-actions">
          <button type="submit" id="btn-submit" class="btn primary">Nộp bài</button>
          <a class="btn" href="#/hoc">Về danh sách bài học</a>
        </div>
      </form>
      <div id="quiz-result" aria-live="polite"></div>
    </section>`;

  const form = document.getElementById('quiz-form');
  form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    submitQuiz(root, mod, chapter, questions);
  });
}

function renderQuizQuestion(q, i) {
  return `
    <fieldset class="quiz-q" data-q="${i}">
      <legend class="quiz-legend"><span class="quiz-qnum">Câu ${i + 1}.</span> ${escapeHtml(q.q)}</legend>
      <div class="quiz-options">
        ${q.options
          .map(
            (opt, j) => `
        <label class="quiz-opt" data-opt="${j}">
          <input type="radio" name="q${i}" value="${j}">
          <span>${escapeHtml(opt)}</span>
        </label>`,
          )
          .join('')}
      </div>
      <div class="quiz-explain" hidden>
        <p class="quiz-verdict"></p>
        <p class="quiz-explain-text"><strong>Giải thích:</strong> ${escapeHtml(q.explain || '')}</p>
      </div>
    </fieldset>`;
}

function submitQuiz(root, mod, chapter, questions) {
  const answers = [];
  let missing = 0;
  for (let i = 0; i < questions.length; i++) {
    const picked = document.querySelector(`input[name="q${i}"]:checked`);
    if (!picked) {
      missing++;
      answers.push(null);
    } else {
      answers.push(Number(picked.value));
    }
  }
  const errEl = document.getElementById('quiz-error');
  if (missing > 0) {
    if (errEl) errEl.hidden = false;
    const firstOpen = document.querySelector('.quiz-q:not(.answered)');
    if (firstOpen) firstOpen.scrollIntoView({ behavior: 'smooth', block: 'center' });
    return;
  }
  if (errEl) errEl.hidden = true;

  let score = 0;
  questions.forEach((q, i) => {
    const fieldset = document.querySelector(`.quiz-q[data-q="${i}"]`);
    if (!fieldset) return;
    fieldset.classList.add('answered');
    const sel = answers[i];
    const ok = sel === q.answer;
    if (ok) score++;
    fieldset.classList.toggle('is-correct-q', ok);
    fieldset.classList.toggle('is-wrong-q', !ok);
    fieldset.querySelectorAll('.quiz-opt').forEach((label) => {
      const j = Number(label.dataset.opt);
      label.classList.toggle('is-correct', j === q.answer);
      label.classList.toggle('is-selected', j === sel);
      label.classList.toggle('is-wrong', j === sel && j !== q.answer);
      const input = label.querySelector('input');
      if (input) input.disabled = true;
    });
    const explain = fieldset.querySelector('.quiz-explain');
    if (explain) {
      explain.hidden = false;
      const verdict = explain.querySelector('.quiz-verdict');
      if (verdict) {
        verdict.textContent = ok ? 'Đúng rồi.' : `Chưa đúng — bạn đã chọn “${questions[i].options[sel]}”.`;
        verdict.className = `quiz-verdict ${ok ? 'ok' : 'no'}`;
      }
    }
  });

  const submitBtn = document.getElementById('btn-submit');
  if (submitBtn) submitBtn.disabled = true;
  const isNewBest = saveQuizScore(chapter.id, score, questions.length);
  const best = quizBest(chapter.id);
  const percent = Math.round((score / questions.length) * 100);
  const msg =
    percent >= 80
      ? 'Xuất sắc! Bạn nắm rất chắc nội dung chương này.'
      : percent >= 50
        ? 'Khá tốt! Nên đọc lại vài bài bạn trả lời sai để chắc hơn.'
        : 'Bạn nên học lại các bài trong chương rồi quay lại kiểm tra nhé.';
  const resultEl = document.getElementById('quiz-result');
  if (resultEl) {
    resultEl.innerHTML = `
      <div class="quiz-result${percent >= 50 ? ' pass' : ' fail'}">
        <div class="quiz-score" aria-label="Điểm">${score}/${questions.length}</div>
        <p><strong>${percent}% đúng.</strong> ${escapeHtml(msg)}</p>
        ${isNewBest ? '<p><span class="badge green">Điểm cao mới! Đã lưu điểm cao nhất.</span></p>' : ''}
        ${best ? `<p class="small muted">Điểm cao nhất của bạn cho chương này: <strong>${best.best}/${best.total}</strong> (lưu trong trình duyệt).</p>` : ''}
        <div class="quiz-result-actions">
          <button type="button" id="btn-retry" class="btn gold">Làm lại</button>
          <a class="btn" href="#/hoc">Về danh sách bài học</a>
        </div>
      </div>`;
    const retry = document.getElementById('btn-retry');
    if (retry) {
      retry.addEventListener('click', () => {
        renderQuiz(root, mod, chapter.id);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
    resultEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }
}

export async function render(root, params) {
  root.innerHTML = '<div class="page-loading">Đang tải nội dung học…</div>';
  let mod;
  try {
    mod = await import('../lessons-data.js');
  } catch (err) {
    console.error(err);
    root.innerHTML = errorPanel(
      'Không tải được nội dung học',
      'Dữ liệu bài học chưa nạp được. Vui lòng thử tải lại trang.',
    );
    return;
  }
  const chapters = Array.isArray(mod.CHAPTERS) ? mod.CHAPTERS : [];
  if (!chapters.length) {
    root.innerHTML = errorPanel(
      'Chưa có bài học nào',
      'Nội dung chương trình đang được cập nhật. Hãy quay lại sau.',
    );
    return;
  }
  const target = params && params.bai ? String(params.bai) : '';
  if (target.startsWith('quiz-')) {
    renderQuiz(root, mod, target.slice('quiz-'.length));
    return;
  }
  if (target) {
    renderLesson(root, mod, target);
    return;
  }
  document.title = 'Học — Gold Academy';
  renderIndex(root, chapters);
}
