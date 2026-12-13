// Turns Blender renders into game sprite sheets with Grimfall's shared 256-colour palette.
//
//   node tools/sprites/pack.mjs                 pack every sprite in art/sprites.json
//   node tools/sprites/pack.mjs --new-palette   rebuild art/palette.json from all renders first
//   node tools/sprites/pack.mjs --only=a,b      pack just these (keeps the palette)
//   node tools/sprites/pack.mjs --only=skin_000_x,... --skin-palette   also rebuild the skins' accent colours
//
// Skins (sprites named skin_NNN_*) get the shared palette plus up to ACCENTS colours of their own
// (art/palettes/skin_NNN.json), picked from the skin's renders where the shared palette matches worst, so
// a skin's oxblood or teal survives without changing anyone else's sprites. --skin-palette rebuilds those
// from every render the skin has (do it after changing the skin's look); otherwise a skin without one gets
// one built the first time it's packed.
//
// Each sprite's frames are read from art/renders/<name>/<facing>_<anim>_<nn>.png (with meta.json
// written by its Blender script); a backdrop ("type": "backdrop") is art/renders/<name>/backdrop.png.
// Every pixel is matched to the shared palette with a light ordered dither (the gritty D2 texture);
// soft sprite edges become solid pixels darkened by their coverage, like D2's renders over black.
// Output: packages/client/src/sprites/<name>.png and <name>.json.
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { readPng, writePng } from './png.mjs';

const ROOT = join(import.meta.dirname, '..', '..');
const SPRITES = JSON.parse(readFileSync(join(ROOT, 'art', 'sprites.json'), 'utf8'));
const PALETTE_FILE = join(ROOT, 'art', 'palette.json');
const OUT = join(ROOT, 'packages', 'client', 'src', 'sprites');
const ALPHA_CUT = 0.4;      // coverage below this is transparent
const DITHER = 10;          // ordered-dither strength, in 0-255 colour steps
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16 - 0.5);

const ACCENTS = 48;          // extra colours a skin may add to the shared palette
const PALETTES = join(ROOT, 'art', 'palettes');

const BACKDROP_WEIGHT = 0.15; // backdrops have far more pixels than sprites; don't let them take the palette

function framesOf(name) {
  const dir = join(ROOT, 'art', 'renders', name);
  if (SPRITES[name].type === 'backdrop') {
    const image = readPng(readFileSync(join(dir, 'backdrop.png')));
    return { meta: null, rows: [{ facing: 'all', anim: 'backdrop', frames: [image], weight: BACKDROP_WEIGHT, opaque: true }] };
  }
  const meta = JSON.parse(readFileSync(join(dir, 'meta.json'), 'utf8'));
  const rows = [];
  for (const facing of meta.facings) {
    for (const [anim, count] of Object.entries(meta.anims)) {
      const frames = [];
      for (let i = 0; i < count; i++) frames.push(readPng(readFileSync(join(dir, `${facing}_${anim}_${String(i).padStart(2, '0')}.png`))));
      rows.push({ facing, anim, frames });
    }
  }
  return { meta, rows };
}

/** The colour a pixel becomes before matching: straight colour darkened by its coverage. */
function shade(data, i, opaque = false) {
  if (opaque) return [data[i], data[i + 1], data[i + 2]];
  const a = data[i + 3] / 255;
  if (a < ALPHA_CUT) return null;
  const k = Math.min(1, a * 1.05);
  return [data[i] * k, data[i + 1] * k, data[i + 2] * k];
}

/** Median cut over every opaque pixel of every render: 255 colours plus transparent at index 0. */
function buildPalette(all) {
  const counts = new Map();
  for (const { rows } of all)
    for (const row of rows)
      for (const f of row.frames)
        for (let i = 0; i < f.data.length; i += 4) {
          const c = shade(f.data, i, row.opaque);
          if (!c) continue;
          const key = ((c[0] >> 2) << 12) | ((c[1] >> 2) << 6) | (c[2] >> 2);
          counts.set(key, (counts.get(key) ?? 0) + (row.weight ?? 1));
        }
  const colors = [...counts].map(([k, n]) => ({ c: [((k >> 12) & 63) * 4 + 2, ((k >> 6) & 63) * 4 + 2, (k & 63) * 4 + 2], n }));
  let boxes = [colors];
  while (boxes.length < 255) {
    // split the box with the widest weighted channel range
    let best = -1, bestScore = -1, bestCh = 0;
    boxes.forEach((box, bi) => {
      if (box.length < 2) return;
      for (let ch = 0; ch < 3; ch++) {
        let lo = 255, hi = 0, n = 0;
        for (const { c, n: w } of box) {
          lo = Math.min(lo, c[ch]);
          hi = Math.max(hi, c[ch]);
          n += w;
        }
        const score = (hi - lo) * Math.sqrt(n);
        if (score > bestScore) [bestScore, best, bestCh] = [score, bi, ch];
      }
    });
    if (best < 0) break;
    const box = boxes[best].sort((a, b) => a.c[bestCh] - b.c[bestCh]);
    const total = box.reduce((s, x) => s + x.n, 0);
    let acc = 0, cut = 1;
    for (let i = 0; i < box.length - 1; i++) {
      acc += box[i].n;
      if (acc >= total / 2) {
        cut = i + 1;
        break;
      }
    }
    boxes.splice(best, 1, box.slice(0, cut), box.slice(cut));
  }
  const palette = boxes.map((box) => {
    const n = box.reduce((s, x) => s + x.n, 0);
    return [0, 1, 2].map((ch) => Math.round(box.reduce((s, x) => s + x.c[ch] * x.n, 0) / n));
  });
  palette.sort((a, b) => a[0] + a[1] + a[2] - (b[0] + b[1] + b[2]));
  return [[0, 0, 0], ...palette];   // index 0 = transparent
}

const readHex = (list) => list.map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
const toHex = (c) => '#' + c.map((v) => v.toString(16).padStart(2, '0')).join('');

/** A skin's accent colours: median cut over the render pixels the shared palette matches worst. */
function buildAccents(skin, shared) {
  const dirs = readdirSync(join(ROOT, 'art', 'renders')).filter((d) => d.startsWith(`${skin}_`) && existsSync(join(ROOT, 'art', 'renders', d, 'meta.json')));
  const samples = [];
  let k = 0;
  for (const d of dirs) {
    const dir = join(ROOT, 'art', 'renders', d);
    for (const f of readdirSync(dir).filter((f) => f.endsWith('.png'))) {
      const img = readPng(readFileSync(join(dir, f)));
      for (let i = 0; i < img.data.length; i += 4) {
        const c = shade(img.data, i);
        if (c && (k++ % 7 === 0)) samples.push(c);
      }
    }
  }
  if (!samples.length) return [];
  const cache = new Map();
  const err = samples.map((c) => {
    const p = shared[nearest(shared, c[0], c[1], c[2], cache)];
    return 2 * (p[0] - c[0]) ** 2 + 4 * (p[1] - c[1]) ** 2 + 3 * (p[2] - c[2]) ** 2;
  });
  const cut = [...err].sort((a, b) => a - b)[Math.floor(err.length * 0.7)];
  const bad = samples.filter((_, i) => err[i] > cut);
  let boxes = [bad];
  while (boxes.length < ACCENTS) {
    let best = -1, bestScore = -1, bestCh = 0;
    boxes.forEach((box, bi) => {
      if (box.length < 2) return;
      for (let ch = 0; ch < 3; ch++) {
        let lo = 255, hi = 0;
        for (const c of box) [lo, hi] = [Math.min(lo, c[ch]), Math.max(hi, c[ch])];
        const score = (hi - lo) * Math.sqrt(box.length);
        if (score > bestScore) [bestScore, best, bestCh] = [score, bi, ch];
      }
    });
    if (best < 0) break;
    const box = boxes[best].sort((a, b) => a[bestCh] - b[bestCh]);
    const h = box.length >> 1;
    boxes.splice(best, 1, box.slice(0, h), box.slice(h));
  }
  return boxes.filter((b) => b.length).map((b) => [0, 1, 2].map((ch) => Math.round(b.reduce((s, c) => s + c[ch], 0) / b.length)));
}

function nearest(palette, r, g, b, cache) {
  const key = ((r >> 1) << 14) | ((g >> 1) << 7) | (b >> 1);
  const hit = cache.get(key);
  if (hit !== undefined) return hit;
  let best = 1, bestD = Infinity;
  for (let i = 1; i < palette.length; i++) {
    const p = palette[i];
    // weighted RGB distance (eyes are most sensitive to green)
    const d = 2 * (p[0] - r) ** 2 + 4 * (p[1] - g) ** 2 + 3 * (p[2] - b) ** 2;
    if (d < bestD) [bestD, best] = [d, i];
  }
  cache.set(key, best);
  return best;
}

// --only=a,b packs just those sprites (with the palette as it is), e.g. after a character re-render import.
const ONLY = process.argv.find((a) => a.startsWith('--only='))?.slice(7).split(',').filter(Boolean);
if (ONLY && process.argv.includes('--new-palette')) throw new Error('--new-palette reads every render: leave out --only');
for (const name of ONLY ?? []) if (!SPRITES[name]) throw new Error(`No sprite named ${name} in art/sprites.json`);
const all = Object.keys(SPRITES).filter((name) => !ONLY || ONLY.includes(name)).map((name) => ({ name, ...framesOf(name) }));
let palette;
if (process.argv.includes('--new-palette') || !existsSync(PALETTE_FILE)) {
  palette = buildPalette(all);
  writeFileSync(PALETTE_FILE, JSON.stringify({ note: 'Grimfall shared sprite palette. Index 0 is transparent. Built by tools/sprites/pack.mjs --new-palette.', colors: palette.map((c) => '#' + c.map((v) => v.toString(16).padStart(2, '0')).join('')) }, null, 1) + '\n');
  console.log(`palette rebuilt: ${palette.length} colours`);
} else {
  palette = JSON.parse(readFileSync(PALETTE_FILE, 'utf8')).colors.map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
}

mkdirSync(OUT, { recursive: true });
const shared = palette;
const palettes = new Map();   // skin id -> { palette, cache }
function paletteOf(name) {
  const skin = name.match(/^(skin_\d{3})_/)?.[1];
  if (!skin) return palettes.get('') ?? palettes.set('', { palette: shared, cache: new Map() }).get('');
  if (!palettes.has(skin)) {
    const file = join(PALETTES, `${skin}.json`);
    let accents;
    if (process.argv.includes('--skin-palette') || !existsSync(file)) {
      accents = buildAccents(skin, shared);
      mkdirSync(PALETTES, { recursive: true });
      writeFileSync(file, JSON.stringify({ note: `Accent colours of ${skin}, added to the shared palette for its sprites. Built by tools/sprites/pack.mjs from the skin's renders.`, colors: accents.map(toHex) }, null, 1) + '\n');
      console.log(`${skin}: ${accents.length} accent colours -> art/palettes/${skin}.json`);
    } else {
      accents = readHex(JSON.parse(readFileSync(file, 'utf8')).colors);
    }
    palettes.set(skin, { palette: [...shared, ...accents], cache: new Map() });
  }
  return palettes.get(skin);
}
let current = paletteOf('');

function quantize(c, x, y) {
  const t = BAYER[(y & 3) * 4 + (x & 3)] * DITHER;
  const clamp = (v) => Math.max(0, Math.min(255, Math.round(v + t)));
  return current.palette[nearest(current.palette, clamp(c[0]), clamp(c[1]), clamp(c[2]), current.cache)];
}

for (const { name, meta, rows } of all) {
  current = paletteOf(name);
  if (!meta) {
    const f = rows[0].frames[0];
    const img = { width: f.width, height: f.height, data: Buffer.alloc(f.width * f.height * 4) };
    for (let y = 0; y < f.height; y++)
      for (let x = 0; x < f.width; x++) {
        const i = (y * f.width + x) * 4;
        const p = quantize(shade(f.data, i, true), x, y);
        img.data[i] = p[0];
        img.data[i + 1] = p[1];
        img.data[i + 2] = p[2];
        img.data[i + 3] = 255;
      }
    writeFileSync(join(OUT, `${name}.png`), writePng(img));
    writeFileSync(join(OUT, `${name}.json`), JSON.stringify({ type: 'backdrop', width: f.width, height: f.height }, null, 2) + '\n');
    console.log(`${name}: backdrop ${f.width}×${f.height}`);
    continue;
  }
  const cell = meta.cell;
  const cols = Math.max(...rows.map((r) => r.frames.length));
  const sheet = { width: cols * cell, height: rows.length * cell, data: Buffer.alloc(cols * cell * rows.length * cell * 4) };
  const index = {};
  let top = cell;
  rows.forEach((row, ri) => {
    index[`${row.facing}:${row.anim}`] = { row: ri, frames: row.frames.length };
    row.frames.forEach((f, fi) => {
      for (let y = 0; y < cell; y++)
        for (let x = 0; x < cell; x++) {
          const si = (y * f.width + x) * 4;
          const c = shade(f.data, si);
          if (!c) continue;
          const p = quantize(c, x, y);
          if (row.anim === 'idle' && ri === 0) top = Math.min(top, y);
          const di = ((ri * cell + y) * sheet.width + fi * cell + x) * 4;
          sheet.data[di] = p[0];
          sheet.data[di + 1] = p[1];
          sheet.data[di + 2] = p[2];
          sheet.data[di + 3] = 255;
        }
    });
  });
  writeFileSync(join(OUT, `${name}.png`), writePng(sheet));
  // top: how far above the feet the idle figure reaches, for health bars and floating numbers
  // impact: the attack frame where the blow lands (the arena times swings so it meets the hit)
  const json = { cell, anchor: meta.anchor, top: Math.round(meta.anchor[1] - top), fps: SPRITES[name].fps, impact: SPRITES[name].impact ?? 0, rows: index };
  writeFileSync(join(OUT, `${name}.json`), JSON.stringify(json, null, 2) + '\n');
  console.log(`${name}: ${rows.length} rows × ${cols} frames → packages/client/src/sprites/${name}.png`);
}
