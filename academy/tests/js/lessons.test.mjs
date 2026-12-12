// Test đính chính bài học (12/12/2026) — theo DINH-CHINH-BAI-HOC.md.
// Kiểm: đủ 47 bài/6 chương; sources đúng bảng, url hợp lệ; hết cụm sai cũ; quiz hợp lệ.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const baseDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const lessonsDataUrl = pathToFileURL(
  path.join(baseDir, 'app', 'static', 'js', 'lessons-data.js'),
).href;

const { CHAPTERS, ALL_LESSONS, findLesson } = await import(lessonsDataUrl);

// ---- Bảng nguồn cho phép (mục "Nguồn cho từng bài" trong tài liệu đính chính) ----

const INTERNAL_SOURCE = { title: 'Tính từ giá XAU/USD thật của trang, từ 2013', url: '#/phan-tich' };

const ALLOWED_SOURCES = {
  'ch1-l1': ['https://www.gold.org/goldhub/data/how-much-gold'],
  'ch1-l2': [
    'https://www.federalreservehistory.org/essays/bretton-woods-created',
    'https://www.federalreservehistory.org/essays/gold-convertibility-ends',
  ],
  'ch1-l4': [
    'https://www.esma.europa.eu/press-news/esma-news/esma-agrees-prohibit-binary-options-and-restrict-cfds-protect-retail-investors',
    'https://www.spdrgoldshares.com/',
  ],
  'ch1-l5': [
    'https://nhandan.vn/chinh-thuc-xoa-bo-co-che-nha-nuoc-doc-quyen-san-xuat-vang-mieng-post903778.html',
    'https://baolaocai.vn/gia-vang-hom-nay-12122026-vang-the-gioi-bat-tang-sjc-co-dao-chieu-post916772.html',
  ],
  'ch1-l6': [
    'https://www.caixinglobal.com/2026-03-19/gold-falls-despite-war-as-oil-surge-us-yields-weigh-102424545.html',
    'https://www.gold.org/goldhub/research/gold-prices-swing-as-markets-sell-off',
  ],
  'ch3-l5': ['#/phan-tich'],
  'ch3-l7': ['#/phan-tich'],
  'ch3-l8': ['#/phan-tich'],
  'ch3-l9': ['#/phan-tich'],
  'ch4-l1': ['https://fred.stlouisfed.org/series/DFII10'],
  'ch4-l2': [
    'https://www.federalreserve.gov/monetarypolicy/fomc.htm',
    'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm',
  ],
  'ch4-l3': ['https://www.ice.com/publicdocs/ICE_USDX_Brochure.pdf'],
  'ch4-l4': [
    'https://www.bls.gov/cpi/',
    'https://www.bea.gov/data/personal-consumption-expenditures-price-index',
    'https://www.federalreserve.gov/economy-at-a-glance-inflation-pce.htm',
  ],
  'ch4-l5': ['https://www.bls.gov/ces/'],
  'ch4-l6': [
    'https://www.gold.org/goldhub/research/gold-demand-trends/gold-demand-trends-full-year-2025/central-banks',
    'https://www.gold.org/goldhub/research/gold-demand-trends/gold-demand-trends-q3-2026',
  ],
  'ch4-l7': [
    'https://www.gold.org/goldhub/research/gold-demand-trends/gold-demand-trends-q3-2026/investment',
    'https://www.gold.org/goldhub/data/gold-etfs-holdings-and-flows',
  ],
  'ch4-l8': ['https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm'],
  'ch4-l9': [
    'https://www.caixinglobal.com/2026-03-19/gold-falls-despite-war-as-oil-surge-us-yields-weigh-102424545.html',
  ],
  'ch4-l10': ['https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'],
  'ch5-l3': ['#/phan-tich'],
};

// ---- Các cụm sai cũ đã bị đính chính — không được còn trong bất kỳ văn bản nào ----

const FORBIDDEN = [
  { name: '"khoảng 95% giá nằm trong băng" (Bollinger)', re: /95\s*%\s*giá\s*nằm\s*trong\s*băng/ },
  { name: '"dải 50–61,8%" (Fibonacci)', re: /50\s*[–-]\s*61,8\s*%/ },
  { name: '"dòng tiền lớn nhất" (ngân hàng trung ương)', re: /dòng\s*tiền\s*lớn\s*nhất/ },
  { name: '"bền bỉ nhất"', re: /bền\s*bỉ\s*nhất/ },
  { name: '"70–80% tài khoản" (tỷ lệ thua lỗ)', re: /70\s*[–-]\s*80\s*%\s*tài\s*khoản/ },
  { name: '"lớn hơn sản lượng khai thác một tháng" (COT)', re: /lớn hơn sản lượng khai thác một tháng/ },
];

function lessonTexts(lesson) {
  const parts = [lesson.title || '', lesson.body || ''];
  for (const k of Array.isArray(lesson.keyPoints) ? lesson.keyPoints : []) parts.push(String(k));
  return parts;
}

function chapterTexts(chapter) {
  const parts = [chapter.title || '', chapter.summary || ''];
  for (const l of chapter.lessons || []) parts.push(...lessonTexts(l));
  for (const q of chapter.quiz || []) {
    parts.push(q.q || '', q.explain || '');
    for (const o of q.options || []) parts.push(String(o));
  }
  return parts;
}

test('Có đúng 6 chương, theo thứ tự ch1 → ch6', () => {
  assert.equal(Array.isArray(CHAPTERS), true);
  assert.equal(CHAPTERS.length, 6, 'phải có 6 chương');
  CHAPTERS.forEach((ch, i) => {
    assert.equal(ch.id, `ch${i + 1}`, `chương thứ ${i + 1} phải là ch${i + 1}`);
    assert.ok(ch.title, `ch${i + 1} phải có tiêu đề`);
    assert.ok(ch.summary, `ch${i + 1} phải có summary`);
  });
});

test('Tổng cộng đủ 47 bài học, mỗi bài có id/title/minutes/body và id duy nhất', () => {
  assert.equal(ALL_LESSONS.length, 47, `cần đúng 47 bài, hiện ${ALL_LESSONS.length}`);
  const ids = new Set();
  const perChapter = {};
  for (const ch of CHAPTERS) {
    perChapter[ch.id] = (ch.lessons || []).length;
    for (const l of ch.lessons || []) {
      assert.ok(l.id, 'bài phải có id');
      assert.ok(l.title, `${l.id} phải có tiêu đề`);
      assert.ok(Number(l.minutes) > 0, `${l.id} phải có minutes > 0`);
      assert.ok(l.body && l.body.trim(), `${l.id} phải có nội dung body`);
      assert.ok(!ids.has(l.id), `id bị trùng: ${l.id}`);
      ids.add(l.id);
    }
  }
  assert.deepEqual(perChapter, { ch1: 6, ch2: 7, ch3: 11, ch4: 10, ch5: 7, ch6: 6 });
  assert.equal(findLesson('ch1-l1').id, 'ch1-l1');
  assert.equal(findLesson('khong-ton-tai'), null);
});

test('Bài có trong bảng nguồn thì có đúng nguồn đó; bài ngoài bảng thì không có sources', () => {
  for (const l of ALL_LESSONS) {
    const allowed = ALLOWED_SOURCES[l.id];
    if (!allowed) {
      assert.equal(
        l.sources,
        undefined,
        `${l.id} không có trong bảng nguồn nhưng đang khai báo sources — không tự thêm nguồn`,
      );
      continue;
    }
    assert.ok(Array.isArray(l.sources) && l.sources.length > 0, `${l.id} phải có sources theo bảng`);
    const urls = l.sources.map((s) => s.url).sort();
    assert.deepEqual(urls, [...allowed].sort(), `${l.id} sai danh sách url nguồn`);
  }
  assert.equal(Object.keys(ALLOWED_SOURCES).length, 20, 'bảng nguồn phải gồm 20 bài');
});

test('Mọi nguồn có title tiếng Việt ngắn gọn và url hợp lệ (https:// hoặc #/)', () => {
  for (const l of ALL_LESSONS) {
    for (const s of l.sources || []) {
      assert.ok(typeof s.title === 'string' && s.title.trim().length >= 3, `${l.id}: nguồn phải có title`);
      assert.ok(
        typeof s.url === 'string' && (s.url.startsWith('https://') || s.url.startsWith('#/')),
        `${l.id}: url nguồn phải bắt đầu bằng https:// hoặc #/ — thấy: ${s.url}`,
      );
      if (s.url.startsWith('https://')) {
        assert.ok(URL.canParse(s.url), `${l.id}: url https không hợp lệ — ${s.url}`);
      }
    }
  }
});

test('Không bài nào còn các cụm sai cũ (body, keyPoints, summary, quiz)', () => {
  for (const ch of CHAPTERS) {
    for (const text of chapterTexts(ch)) {
      for (const { name, re } of FORBIDDEN) {
        assert.doesNotMatch(text, re, `${ch.id}: vẫn còn cụm sai cũ ${name}`);
      }
    }
  }
  for (const l of ALL_LESSONS) {
    for (const text of lessonTexts(l)) {
      for (const { name, re } of FORBIDDEN) {
        assert.doesNotMatch(text, re, `${l.id}: vẫn còn cụm sai cũ ${name}`);
      }
    }
  }
});

test('Quiz: mỗi câu có hỏi, ít nhất 2 lựa chọn, giải thích và đáp án nằm trong khoảng lựa chọn', () => {
  for (const ch of CHAPTERS) {
    assert.ok(Array.isArray(ch.quiz) && ch.quiz.length >= 5, `${ch.id} phải có quiz cuối chương`);
    ch.quiz.forEach((q, i) => {
      const where = `${ch.id} câu ${i + 1}`;
      assert.ok(q.q && q.q.trim(), `${where}: thiếu câu hỏi`);
      assert.ok(Array.isArray(q.options) && q.options.length >= 2, `${where}: thiếu lựa chọn`);
      assert.ok(
        Number.isInteger(q.answer) && q.answer >= 0 && q.answer < q.options.length,
        `${where}: đáp án (index ${q.answer}) phải nằm trong khoảng 0..${q.options.length - 1}`,
      );
      assert.ok(q.explain && q.explain.trim(), `${where}: thiếu giải thích`);
      for (const o of q.options) assert.ok(String(o).trim(), `${where}: có lựa chọn rỗng`);
    });
  }
});

test('Hiển thị: learn.js có khối Nguồn (mở tab mới cho link ngoài, cùng tab cho link #/) và dòng số làm tròn', () => {
  const learnSrc = readFileSync(
    path.join(baseDir, 'app', 'static', 'js', 'pages', 'learn.js'),
    'utf8',
  );
  assert.match(learnSrc, /lesson-sources/, 'learn.js phải có khối lesson-sources');
  assert.match(learnSrc, /rel="noopener noreferrer"/, 'link ngoài phải có rel="noopener noreferrer"');
  assert.match(learnSrc, /target="_blank"/, 'link ngoài phải mở tab mới');
  assert.match(learnSrc, /startsWith\('#\/'\)/, 'link nội bộ #/ phải được tách ra để mở cùng tab');
  assert.match(
    learnSrc,
    /Số trong ví dụ được làm tròn cho dễ tính, không phải giá hiện tại\./,
    'thiếu dòng ghi chú số làm tròn cuối bài',
  );

  const cssSrc = readFileSync(path.join(baseDir, 'app', 'static', 'css', 'app.css'), 'utf8');
  assert.match(cssSrc, /\.lesson-sources\s*\{/, 'app.css phải có kiểu cho khối Nguồn');
});
