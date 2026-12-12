import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const pagesDir = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '..',
  '..',
  'app',
  'static',
  'js',
  'pages'
);

const files = readdirSync(pagesDir)
  .filter((f) => f.endsWith('.js'))
  .sort();

if (!files.length) {
  throw new Error('Không tìm thấy file .js nào trong js/pages');
}

for (const name of files) {
  test(`js/pages/${name} import được và export render(root)`, async () => {
    const mod = await import(pathToFileURL(path.join(pagesDir, name)).href);
    assert.equal(
      typeof mod.render,
      'function',
      `${name} phải export hàm render (lỗi import sai đường dẫn sẽ làm test này fail)`
    );
  });
}
