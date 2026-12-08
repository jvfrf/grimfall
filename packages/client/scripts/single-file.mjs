// Folds the playtest build (dist-playtest) into one self-contained HTML file:
// dist-playtest/grimfall-playtest.html. Run via `npm run build:playtest`.
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const dir = join(import.meta.dirname, '..', 'dist-playtest');
let html = readFileSync(join(dir, 'index.html'), 'utf8');

// </script> inside inlined code would end the tag early.
const safe = (code) => code.replace(/<\/script/gi, '<\\/script');

html = html.replace(/<script type="module" crossorigin src="\.\/([^"]+)"><\/script>/g, (_, file) => {
  return `<script type="module">${safe(readFileSync(join(dir, file), 'utf8'))}</script>`;
});
html = html.replace(/<link rel="modulepreload"[^>]*>/g, '');
html = html.replace(/<link rel="stylesheet" crossorigin href="\.\/([^"]+)">/g, (_, file) => {
  return `<style>${readFileSync(join(dir, file), 'utf8')}</style>`;
});

const leftovers = html.match(/(src|href)="\.\/[^"]+"/g);
if (leftovers) throw new Error(`Not folded in: ${leftovers.join(', ')}`);

const out = join(dir, 'grimfall-playtest.html');
writeFileSync(out, html);
console.log(`${out} (${(Buffer.byteLength(html) / 1024).toFixed(0)} KB)`);
