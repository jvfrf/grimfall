// The item pictures as one sheet to edit by hand, and back again.
//
//   npm run items:sheet           packs packages/client/src/items/*.png into art/item-sheet/
//   npm run items:sheet -- --force   ... even over a sheet you have edited
//   npm run items:unpack          cuts art/item-sheet/items.png back into packages/client/src/items/
//   npm run items:import          brings re-rendered pictures (e.g. from an image generator) into the game
//
// Portraits work the same way with --kind=portraits (npm run portraits:sheet / portraits:unpack / portraits:import):
// packages/client/src/portraits/*.png <-> art/portrait-sheet/, keeping their own colours (no palette).
//
// A smaller sheet of just some items, kept apart from the main one (its own folder, layout and incoming/):
//   npm run items:sheet -- --set=class-weapons --only=short_bow,javelin,...   packs them into art/item-sheet/class-weapons/
//   npm run items:import -- --set=class-weapons                              imports re-renders of that sheet
//   npm run items:import -- --set=phase4 --tolerance=16                      ... on a near-black background behind dark items
//   npm run items:unpack -- --set=class-weapons
//
// art/item-sheet/ holds:
//   items.png        every item at its in-game size (40 px a grid cell), transparent background
//   items.json       where each item sits on the sheet: { "broadsword": { "x", "y", "w", "h" }, ... }
//   items_guide.png  the same layout with each item's box and its 40 px cells drawn, to paint against
//   items_reference.png  the items on plain black, no boxes: the picture to give an image generator
// The sheet is always exactly 3:2, the shape image generators make (1536 × 1024), so a re-rendered
// sheet lines up with the layout.
//
// Edit items.png in any paint program, keeping each item inside its box (items.json, or the guide)
// and the background transparent, then run items:unpack. It only writes items whose pixels changed.
//
// items:import takes PNGs dropped in art/item-sheet/incoming/, of any size:
//   <item>.png   one item, named as on the sheet (broadsword.png, rune_ash.png, scroll_protection_2.png)
//   any other    a whole re-rendered sheet, laid out like items.png (best effort: check the preview)
// For each item it removes the background (transparent already, or a flat colour such as black or
// magenta, found from the picture's border), trims it, fits it into its box keeping its shape, matches
// the colours to the game's palette with the same light dither as the sprites (-- --keep-colors to
// skip that), puts it on items.png and writes the game's item files. Done files move to incoming/done/,
// and art/item-sheet/import_preview.png shows the result on the guide.
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { readPng, writePng } from './png.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const KIND = process.argv.find((a) => a.startsWith('--kind='))?.slice(7) ?? 'items';
if (!['items', 'portraits', 'skills'].includes(KIND)) throw new Error(`Unknown --kind=${KIND} (items, portraits or skills)`);
const ITEMS = join(ROOT, 'packages', 'client', 'src', KIND);
const SET = process.argv.find((a) => a.startsWith('--set='))?.slice(6);
const ONLY = process.argv.find((a) => a.startsWith('--only='))?.slice(7).split(',').map((n) => n.trim()).filter(Boolean);
// How close to the background colour a pixel must be to count as background (default 48). Lower it
// for a near-black background behind dark items (dark wood and iron would be keyed away): 16 or so.
const TOLERANCE = Number(process.argv.find((a) => a.startsWith('--tolerance='))?.slice(12) ?? 48);
const SHEET_DIR = join(ROOT, 'art', { items: 'item-sheet', portraits: 'portrait-sheet', skills: 'skill-sheet' }[KIND]);
if (KIND === 'skills' && !SET) throw new Error('Skill icons go on one sheet per class: add --set=<class> (reaver, huntress, pyromancer, gravecaller, templar, shadowblade).');
/** Skill icons: each skill's tree and its place in the class's skill file, so a sheet reads one tree per row. */
const SKILL_ORDER = KIND === 'skills' ? Object.fromEntries(
  JSON.parse(readFileSync(join(ROOT, 'data', 'skills', `${SET}.json`), 'utf8')).skills.map((sk, i, all) => [
    `${SET}_${sk.id}`, { tree: [...new Set(all.map((x) => x.tree))].indexOf(sk.tree), i },
  ]),
) : {};
const OUT = SET ? join(SHEET_DIR, SET) : SHEET_DIR;
const SHEET = join(OUT, `${KIND}.png`);
const LAYOUT = join(OUT, `${KIND}.json`);
const GUIDE = join(OUT, `${KIND}_guide.png`);
const REFERENCE = join(OUT, `${KIND}_reference.png`);
const INCOMING = join(OUT, 'incoming');
const PREVIEW = join(OUT, 'import_preview.png');
const PALETTE_FILE = join(ROOT, 'art', 'palette.json');
let ONLY_SKILLS = null;
const CELL = 40;
const GAP = 16; // empty pixels between items, so a brush stroke (or a generator's drift) doesn't reach the neighbour
const ASPECT = 3 / 2; // width : height of the sheet

function blank(width, height) {
  return { width, height, data: Buffer.alloc(width * height * 4) };
}

function blit(src, dst, x0, y0) {
  for (let y = 0; y < src.height; y++) {
    src.data.copy(dst.data, ((y0 + y) * dst.width + x0) * 4, y * src.width * 4, (y + 1) * src.width * 4);
  }
}

function crop(src, x0, y0, w, h) {
  const out = blank(w, h);
  for (let y = 0; y < h; y++) src.data.copy(out.data, y * w * 4, ((y0 + y) * src.width + x0) * 4, ((y0 + y) * src.width + x0 + w) * 4);
  return out;
}

function pixel(img, x, y, rgba) {
  if (x < 0 || y < 0 || x >= img.width || y >= img.height) return;
  img.data.set(rgba, (y * img.width + x) * 4);
}

/** Groups items by kind so the sheet reads well: weapons, shields, armour, ..., runes, relics, scrolls. */
function order(name) {
  if (KIND === 'skills') return SKILL_ORDER[name]?.tree ?? 9;
  if (KIND === 'portraits') {
    // heroes by class (light, medium, heavy), then monsters, then the camp's people
    const classes = ['reaver', 'huntress', 'pyromancer', 'gravecaller', 'templar', 'shadowblade'];
    const c = classes.findIndex((k) => name.startsWith(k + '_'));
    if (c >= 0) return c;
    return name.startsWith('camp_') ? 7 : 6;
  }
  const groups = [
    /dagger|sword|axe|maul|bow|javelin|staff|rod$|wand|scepter|katar|talon/, /buckler|shield|targe|orb$|_head$/, /cap|helm|visage/, /armor|mail/, /gloves|gauntlets/,
    /sash|belt/, /boots|greaves/, /^ring|amulet|pyre_heart/, /charm/, /^rune_/, /^relic_/, /^scroll_/,
  ];
  const i = groups.findIndex((g) => g.test(name));
  return i < 0 ? groups.length : i;
}

/** The sheet on a dark ground with each item's gold box and faint 40 px cell lines, to paint against. */
function drawGuide(sheet, layout) {
  const guide = blank(sheet.width, sheet.height);
  for (let i = 0; i < guide.data.length; i += 4) guide.data.set([16, 13, 11, 255], i);
  for (const r of Object.values(layout)) {
    for (let cy = 0; cy <= r.h; cy += CELL) for (let px = 0; px < r.w; px++) pixel(guide, r.x + px, r.y + Math.min(cy, r.h - 1), [60, 50, 38, 255]);
    for (let cx = 0; cx <= r.w; cx += CELL) for (let py = 0; py < r.h; py++) pixel(guide, r.x + Math.min(cx, r.w - 1), r.y + py, [60, 50, 38, 255]);
    for (let px = -1; px <= r.w; px++) { pixel(guide, r.x + px, r.y - 1, [201, 162, 74, 255]); pixel(guide, r.x + px, r.y + r.h, [201, 162, 74, 255]); }
    for (let py = -1; py <= r.h; py++) { pixel(guide, r.x - 1, r.y + py, [201, 162, 74, 255]); pixel(guide, r.x + r.w, r.y + py, [201, 162, 74, 255]); }
  }
  for (let i = 0; i < sheet.data.length; i += 4) if (sheet.data[i + 3] > 0) guide.data.set(sheet.data.subarray(i, i + 4), i);
  return guide;
}

function pack() {
  if (existsSync(SHEET) && !process.argv.includes('--force')) {
    console.error(`${SHEET} already exists, and may hold your edits.\nRun ${KIND}:unpack first to keep them, or add -- --force to overwrite it.`);
    process.exit(1);
  }
  const all = readdirSync(ITEMS).filter((f) => f.endsWith('.png')).map((f) => f.slice(0, -4));
  if (KIND === 'skills' && !ONLY) ONLY_SKILLS = all.filter((n) => SKILL_ORDER[n]);
  if (SET && !ONLY && !ONLY_SKILLS) {
    console.error('A --set sheet needs --only=item,item,... to say which items go on it.');
    process.exit(1);
  }
  const missing = (ONLY ?? []).filter((n) => !all.includes(n));
  if (missing.length) {
    console.error(`No such item pictures: ${missing.join(', ')}`);
    process.exit(1);
  }
  const names = ONLY ? all.filter((n) => ONLY.includes(n)) : ONLY_SKILLS ?? all;
  const tierRank = (n) => ['_light', '_medium', '_heavy'].findIndex((t) => n.endsWith(t));
  names.sort((a, b) => order(a) - order(b) || (KIND === 'portraits' ? tierRank(a) - tierRank(b) : 0) || (SKILL_ORDER[a]?.i ?? 0) - (SKILL_ORDER[b]?.i ?? 0) || a.localeCompare(b));
  const imgs = names.map((name) => ({ name, img: readPng(readFileSync(join(ITEMS, name + '.png'))) }));
  // shelves: items left to right, a new row when the next one doesn't fit or the kind changes
  const shelve = (width) => {
    const layout = {};
    let x = GAP, y = GAP, rowH = 0, lastGroup = -1;
    for (const { name, img } of imgs) {
      const group = order(name);
      const newGroup = group !== lastGroup && lastGroup >= 0 && (KIND === 'skills' || (KIND === 'portraits' ? group >= 6 : group > 7));
      if (x + img.width + GAP > width || newGroup) {
        x = GAP;
        y += rowH + GAP;
        rowH = 0;
      }
      layout[name] = { x, y, w: img.width, h: img.height };
      x += img.width + GAP;
      rowH = Math.max(rowH, img.height);
      lastGroup = group;
    }
    return { layout, height: y + rowH + GAP };
  };
  // the narrowest sheet whose items fit within a 3:2 shape; the bottom is padded to exactly 3:2
  // skill sheets: one tree per row, so start wide enough for a whole tree
  let WIDTH = KIND === 'skills' ? 10 * (imgs[0].img.width + GAP) + GAP : ONLY ? 240 : 480, layout, height;
  for (;; WIDTH += 8) {
    ({ layout, height } = shelve(WIDTH));
    if (height <= WIDTH / ASPECT) break;
  }
  height = Math.round(WIDTH / ASPECT);
  const sheet = blank(WIDTH, height);
  for (const { name, img } of imgs) blit(img, sheet, layout[name].x, layout[name].y);
  const guide = drawGuide(sheet, layout);
  mkdirSync(OUT, { recursive: true });
  writeFileSync(SHEET, writePng(sheet));
  writeFileSync(GUIDE, writePng(guide));
  const reference = blank(WIDTH, height);
  for (let i = 0; i < reference.data.length; i += 4) reference.data.set(sheet.data[i + 3] > 0 ? sheet.data.subarray(i, i + 4) : [0, 0, 0, 255], i);
  writeFileSync(REFERENCE, writePng(reference));
  writeFileSync(LAYOUT, JSON.stringify({ cell: CELL, width: WIDTH, height, items: layout }, null, 2) + '\n');
  console.log(`Packed ${names.length} ${KIND} into ${SHEET} (${WIDTH} × ${height}, 3:2), with ${KIND}.json, ${KIND}_guide.png and ${KIND}_reference.png.`);
}

function unpack() {
  if (!existsSync(SHEET) || !existsSync(LAYOUT)) {
    console.error(`No sheet yet: run npm run ${KIND}:sheet first.`);
    process.exit(1);
  }
  const { width, height, items } = JSON.parse(readFileSync(LAYOUT, 'utf8'));
  const sheet = readPng(readFileSync(SHEET));
  if (sheet.width !== width || sheet.height !== height) {
    console.error(`items.png is ${sheet.width} × ${sheet.height} but its layout says ${width} × ${height}. Keep the sheet's size when editing.`);
    process.exit(1);
  }
  const changed = [];
  for (const [name, r] of Object.entries(items)) {
    const img = crop(sheet, r.x, r.y, r.w, r.h);
    const file = join(ITEMS, name + '.png');
    const old = existsSync(file) ? readPng(readFileSync(file)) : null;
    if (old && old.width === img.width && old.height === img.height && old.data.equals(img.data)) continue;
    writeFileSync(file, writePng(img));
    changed.push(name);
  }
  console.log(changed.length ? `Updated ${changed.length}: ${changed.join(', ')}` : 'No item changed.');
}


// ---------------------------------------------------------------- import

const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16 - 0.5);
const DITHER = 8;

function loadPalette() {
  return JSON.parse(readFileSync(PALETTE_FILE, 'utf8')).colors.slice(1).map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
}

function nearest(palette, r, g, b, cache) {
  const key = ((r >> 1) << 14) | ((g >> 1) << 7) | (b >> 1);
  const hit = cache.get(key);
  if (hit) return hit;
  let best = palette[0], bestD = Infinity;
  for (const p of palette) {
    const d = 2 * (p[0] - r) ** 2 + 4 * (p[1] - g) ** 2 + 3 * (p[2] - b) ** 2;
    if (d < bestD) [bestD, best] = [d, p];
  }
  cache.set(key, best);
  return best;
}

/**
 * The background: transparent already, or else the flat colour around the border. A dark or grey
 * background is flooded away from the edges (so dark items keep their dark parts); a strongly
 * coloured one (magenta, green: a chroma key) is keyed out everywhere, holes inside items included,
 * with each edge pixel's own colour recovered from the background mixed into it (JPEG and soft edges).
 */
function removeBackground(img, tolerance = 48) {
  const { width: w, height: h, data } = img;
  let transparent = 0;
  for (let i = 3; i < data.length; i += 4) if (data[i] < 250) transparent++;
  if (transparent > data.length / 4 * 0.05) return img; // it came with its own transparency
  const border = [];
  for (let x = 0; x < w; x++) border.push(x, (h - 1) * w + x);
  for (let y = 0; y < h; y++) border.push(y * w, y * w + w - 1);
  const median = (k) => border.map((p) => data[p * 4 + k]).sort((a, b) => a - b)[border.length >> 1];
  const bg = [median(0), median(1), median(2)];
  const chroma = Math.max(...bg) - Math.min(...bg) > 100;
  const dist = (p) => Math.sqrt((data[p * 4] - bg[0]) ** 2 + (data[p * 4 + 1] - bg[1]) ** 2 + (data[p * 4 + 2] - bg[2]) ** 2);
  const fade = (p, d) => { data[p * 4 + 3] = Math.min(data[p * 4 + 3], Math.round(255 * (d - tolerance) / tolerance)); };
  if (chroma) {
    // A chroma key, as in film: how far each pixel leans toward the key's hue says how much of it is
    // background. Its alpha comes from that, and its own colour is recovered by taking the
    // background's share back out (so an edge half mixed with magenta becomes the item's colour,
    // not a pale or pink rim).
    const mean = (bg[0] + bg[1] + bg[2]) / 3;
    const e = bg.map((v) => v - mean);
    const kBg = Math.hypot(...e);
    const n = e.map((v) => v / kBg);
    const k0 = kBg * 0.12, k1 = kBg * 0.8;
    const alpha = new Float32Array(w * h);
    for (let p = 0; p < w * h; p++) {
      const c = [data[p * 4], data[p * 4 + 1], data[p * 4 + 2]];
      const g = (c[0] + c[1] + c[2]) / 3;
      const k = (c[0] - g) * n[0] + (c[1] - g) * n[1] + (c[2] - g) * n[2];
      alpha[p] = dist(p) < tolerance ? 0 : 1 - Math.max(0, Math.min(1, (k - k0) / (k1 - k0)));
    }
    // shave the outermost rim: no pixel is more opaque than its neighbourhood's average
    const shaved = new Float32Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let sum = 0, cnt = 0;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const nx = x + dx, ny = y + dy;
        if (nx >= 0 && ny >= 0 && nx < w && ny < h) { sum += alpha[ny * w + nx]; cnt++; }
      }
      shaved[y * w + x] = Math.min(alpha[y * w + x], sum / cnt);
    }
    for (let p = 0; p < w * h; p++) {
      const a = shaved[p];
      if (a <= 0.02) { data[p * 4 + 3] = 0; continue; }
      if (a < 1) {
        // un-mix: pixel = a × item + (1 − a) × background
        const raw = alpha[p] > 0.02 ? alpha[p] : a;
        for (let k = 0; k < 3; k++) data[p * 4 + k] = Math.max(0, Math.min(255, Math.round((data[p * 4 + k] - (1 - raw) * bg[k]) / raw)));
      }
      data[p * 4 + 3] = Math.round(255 * a);
    }
  } else {
    const seen = new Uint8Array(w * h);
    const stack = border.filter((p) => dist(p) < tolerance);
    for (const p of stack) seen[p] = 1;
    while (stack.length) {
      const p = stack.pop();
      data[p * 4 + 3] = 0;
      const x = p % w, y = (p / w) | 0;
      for (const q of [x > 0 ? p - 1 : -1, x < w - 1 ? p + 1 : -1, y > 0 ? p - w : -1, y < h - 1 ? p + w : -1]) {
        if (q >= 0 && !seen[q]) {
          seen[q] = 1;
          const d = dist(q);
          if (d < tolerance) stack.push(q);
          // the anti-aliased rim against the background fades out instead of keeping a halo
          else if (d < tolerance * 2) fade(q, d);
        }
      }
    }
  }
  return img;
}

/** The smallest box around everything that isn't (nearly) transparent. */
/** Runs of indices where `on(i)` holds, at least `min` long: [start, end] inclusive. */
function runs(n, on, min) {
  const out = [];
  let start = -1;
  for (let i = 0; i <= n; i++) {
    if (i < n && on(i)) { if (start < 0) start = i; }
    else if (start >= 0) { if (i - start >= min) out.push([start, i - 1]); start = -1; }
  }
  return out;
}

/**
 * A skill sheet is always a grid: one row per tree, the tree's icons left to right. Read it as that grid,
 * whatever size the painter made the icons and however thin the gaps between them: find the bands of
 * rows that hold paint, then within each band the columns that do (splitting any run that holds several
 * touching icons). Gives up (false) unless it finds as many rows as trees and as many icons as skills.
 */
function gridImport(original, keyed, names, place, notes, file) {
  const { width: W, height: H } = keyed;
  const solid = (x, y) => keyed.data[(y * W + x) * 4 + 3] > 128;
  const order = [...names].sort((a, b) => SKILL_ORDER[a].tree - SKILL_ORDER[b].tree || SKILL_ORDER[a].i - SKILL_ORDER[b].i);
  const trees = [...new Set(order.map((n) => SKILL_ORDER[n].tree))];
  const rowFill = (y) => { let c = 0; for (let x = 0; x < W; x++) c += solid(x, y); return c / W; };
  let bands = runs(H, (y) => rowFill(y) > 0.12, Math.round(H * 0.03));
  if (bands.length > trees.length) bands = bands.sort((a, b) => b[1] - b[0] - (a[1] - a[0])).slice(0, trees.length).sort((a, b) => a[0] - b[0]);
  if (bands.length !== trees.length) return false;
  const cells = [];
  for (const [t, [y0, y1]] of bands.entries()) {
    const want = order.filter((n) => SKILL_ORDER[n].tree === trees[t]);
    const colFill = (x) => { let c = 0; for (let y = y0; y <= y1; y++) c += solid(x, y); return c / (y1 - y0 + 1); };
    let cols = runs(W, (x) => colFill(x) > 0.5, Math.round((y1 - y0) * 0.3));
    // touching icons: split a run by the typical icon width (about the band's height)
    const size = y1 - y0 + 1;
    cols = cols.flatMap(([a, b]) => {
      const k = Math.max(1, Math.round((b - a + 1) / size));
      return Array.from({ length: k }, (_, j) => [Math.round(a + ((b - a + 1) * j) / k), Math.round(a + ((b - a + 1) * (j + 1)) / k) - 1]);
    });
    if (cols.length !== want.length) return false;
    cols.forEach(([x0, x1], i) => cells.push({ name: want[i], x0, y0, x1, y1 }));
  }
  for (const c of cells) place(c.name, insetOpaque(crop(original, c.x0, c.y0, c.x1 - c.x0 + 1, c.y1 - c.y0 + 1)));
  notes.push(`${file}: read as a grid of ${bands.length} rows`);
  return true;
}

/** A square cut from the original painting inside the keyed shape's bounds, a pixel in from its edge, fully opaque. */
function insetOpaque(img) {
  const k = Math.max(1, Math.round(Math.min(img.width, img.height) * 0.02));
  const out = crop(img, k, k, Math.max(1, img.width - 2 * k), Math.max(1, img.height - 2 * k));
  for (let i = 3; i < out.data.length; i += 4) out.data[i] = 255;
  return out;
}

/** One skill icon dropped in on its own: find it on its background, then keep its own pixels. */
function solidSquare(original, keyed) {
  let x0 = keyed.width, y0 = keyed.height, x1 = -1, y1 = -1;
  for (let y = 0; y < keyed.height; y++) for (let x = 0; x < keyed.width; x++) {
    if (keyed.data[(y * keyed.width + x) * 4 + 3] > 128) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  }
  return x1 < 0 ? keyed : insetOpaque(crop(original, x0, y0, x1 - x0 + 1, y1 - y0 + 1));
}

function trim(img) {
  const { width: w, height: h, data } = img;
  let x0 = w, y0 = h, x1 = -1, y1 = -1;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (data[(y * w + x) * 4 + 3] > 24) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  return x1 < 0 ? null : crop(img, x0, y0, x1 - x0 + 1, y1 - y0 + 1);
}

/** Resizes by averaging every source pixel under each target pixel (colour weighted by coverage). */
function resize(src, w, h) {
  const out = blank(w, h);
  const sx = src.width / w, sy = src.height / h;
  for (let y = 0; y < h; y++) {
    const ya = Math.floor(y * sy), yb = Math.max(ya + 1, Math.ceil((y + 1) * sy));
    for (let x = 0; x < w; x++) {
      const xa = Math.floor(x * sx), xb = Math.max(xa + 1, Math.ceil((x + 1) * sx));
      let r = 0, g = 0, b = 0, a = 0, n = 0;
      for (let yy = ya; yy < Math.min(yb, src.height); yy++) {
        for (let xx = xa; xx < Math.min(xb, src.width); xx++) {
          const i = (yy * src.width + xx) * 4, al = src.data[i + 3];
          r += src.data[i] * al; g += src.data[i + 1] * al; b += src.data[i + 2] * al; a += al; n++;
        }
      }
      const o = (y * w + x) * 4;
      if (a > 0) out.data.set([Math.round(r / a), Math.round(g / a), Math.round(b / a), Math.round(a / n)], o);
    }
  }
  return out;
}

/** Fits a picture into a w × h box, keeping its shape, centred; then hard edges and the palette, like the sprites. */
function fitToBox(img, w, h, palette, cache) {
  // A portrait is a bust: it fills the frame's width and stands on its bottom edge (a tall one loses some chest).
  const bust = KIND === 'portraits';
  // a skill icon is a painted square: it covers its box completely, trimmed evenly if its shape differs
  const cover = KIND === 'skills';
  const scale = bust ? w / img.width : cover ? Math.max(w / img.width, h / img.height) : Math.min(w / img.width, h / img.height);
  const fw = Math.max(1, Math.round(img.width * scale)), fh = Math.max(1, Math.round(img.height * scale));
  let fitted = resize(img, fw, fh);
  if (cover) fitted = crop(fitted, (fw - w) >> 1, (fh - h) >> 1, w, h);
  else if (fitted.height > h) fitted = crop(fitted, 0, 0, fw, h);
  const out = blank(w, h);
  blit(fitted, out, cover ? 0 : (w - fw) >> 1, bust ? h - fitted.height : cover ? 0 : (h - fh) >> 1);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      const a = out.data[i + 3] / 255;
      if (a < 0.45) { out.data.fill(0, i, i + 4); continue; }
      // soft edges become solid pixels darkened by their coverage, as in the renders
      let c = [0, 1, 2].map((k) => out.data[i + k] * Math.min(1, a * 1.05));
      if (palette) {
        const t = BAYER[(y & 3) * 4 + (x & 3)] * DITHER;
        c = nearest(palette, ...c.map((v) => Math.max(0, Math.min(255, Math.round(v + t)))), cache);
      }
      out.data.set([...c.map(Math.round), 255], i);
    }
  }
  return { img: out, fill: Math.max(fw / w, fh / h) };
}

/** The separate shapes on a picture: connected visible pixels (specks of a few pixels are dropped). */
function shapes(img) {
  const { width: w, height: h, data } = img;
  const seen = new Uint8Array(w * h);
  const out = [];
  for (let start = 0; start < w * h; start++) {
    if (seen[start] || data[start * 4 + 3] <= 24) continue;
    const pixels = [], stack = [start];
    seen[start] = 1;
    let x0 = w, y0 = h, x1 = 0, y1 = 0;
    while (stack.length) {
      const p = stack.pop();
      pixels.push(p);
      const x = p % w, y = (p / w) | 0;
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const nx = x + dx, ny = y + dy;
        if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
        const q = ny * w + nx;
        if (!seen[q] && data[q * 4 + 3] > 24) { seen[q] = 1; stack.push(q); }
      }
    }
    if (pixels.length >= 6) out.push({ x0, y0, x1, y1, pixels });
  }
  return out;
}

function importIncoming() {
  if (!existsSync(SHEET) || !existsSync(LAYOUT)) {
    console.error(`No sheet yet: run npm run ${KIND}:sheet first.`);
    process.exit(1);
  }
  mkdirSync(INCOMING, { recursive: true });
  const files = readdirSync(INCOMING).filter((f) => /\.png$/i.test(f));
  const others = readdirSync(INCOMING).filter((f) => /\.(jpe?g|webp|gif|bmp)$/i.test(f));
  if (others.length) console.warn(`Skipped (save these as PNG): ${others.join(', ')}`);
  if (!files.length) {
    console.log(`Nothing to import. Put PNGs in ${INCOMING}`);
    return;
  }
  const { width, height, items } = JSON.parse(readFileSync(LAYOUT, 'utf8'));
  const itemKey = (file) => file.slice(0, -4).toLowerCase().trim().replace(/[\s-]+/g, '_');
  // whole sheets first, so a single-item picture dropped in alongside wins over the sheet's version
  files.sort((a, b) => Number(!!items[itemKey(a)]) - Number(!!items[itemKey(b)]) || a.localeCompare(b));
  const sheet = readPng(readFileSync(SHEET));
  const palette = process.argv.includes('--keep-colors') || KIND !== 'items' ? null : loadPalette();
  const cache = new Map();
  const placed = [], notes = [];
  const place = (name, picture) => {
    const r = items[name];
    const trimmed = trim(picture);
    if (!trimmed) return notes.push(`${name}: nothing left after removing the background`);
    const { img, fill } = fitToBox(trimmed, r.w, r.h, palette, cache);
    for (let y = 0; y < r.h; y++) sheet.data.fill(0, ((r.y + y) * width + r.x) * 4, ((r.y + y) * width + r.x + r.w) * 4);
    blit(img, sheet, r.x, r.y);
    placed.push(name);
    if (fill < 0.75) notes.push(`${name}: its shape fills only ${Math.round(fill * 100)}% of its box (a wide picture in a tall box?)`);
  };
  for (const file of files) {
    const key = itemKey(file);
    const original = readPng(readFileSync(join(INCOMING, file)));
    const picture = removeBackground(original, TOLERANCE);
    if (items[key]) {
      place(key, KIND === 'skills' ? solidSquare(original, picture) : picture);
    } else if (KIND === 'skills' && gridImport(original, picture, Object.keys(items), place, notes, file)) {
      // done: a skill sheet read as its grid of trees and icons
    } else {
      // a whole sheet: scale it to the layout (generators keep 3:2), then take what lies in and around each box
      const ratio = picture.width / picture.height / (width / height);
      const scaled = Math.abs(ratio - 1) <= 0.05 ? resize(picture, width, height) : resize(picture, width, Math.round(picture.height * width / picture.width));
      const raw = KIND === 'skills' ? resize(original, scaled.width, scaled.height) : null;
      if (Math.abs(ratio - 1) > 0.05) notes.push(`${file}: it is ${picture.width} × ${picture.height}, not 3:2 like items.png; items may be cut wrongly`);
      // Find every separate shape and hand it to the nearest box, so items that drifted still land right.
      const fy = scaled.height / height;
      const boxes = Object.entries(items).map(([name, r]) => ({ name, x0: r.x, y0: r.y * fy, x1: r.x + r.w, y1: (r.y + r.h) * fy, parts: [] }));
      for (const blob of shapes(scaled)) {
        const cx = (blob.x0 + blob.x1) / 2, cy = (blob.y0 + blob.y1) / 2;
        let best = null, bestD = Infinity;
        for (const b of boxes) {
          const d = Math.hypot(Math.max(b.x0 - cx, 0, cx - b.x1), Math.max(b.y0 - cy, 0, cy - b.y1));
          if (d < bestD) [bestD, best] = [d, b];
        }
        if (best && bestD < GAP * 2) best.parts.push(blob);
        else notes.push(`${file}: a shape at ${Math.round(cx)}, ${Math.round(cy / fy)} is near no item's box and was left out`);
      }
      for (const b of boxes) {
        if (!b.parts.length) { notes.push(`${b.name}: nothing found on ${file}; kept as it was`); continue; }
        const x0 = Math.min(...b.parts.map((p) => p.x0)), y0 = Math.min(...b.parts.map((p) => p.y0));
        const x1 = Math.max(...b.parts.map((p) => p.x1)), y1 = Math.max(...b.parts.map((p) => p.y1));
        // only this item's own shapes: anything else in the rectangle is cleared
        if (raw) {
          // the painted square as painted: no keying inside it (a violet curse icon keeps its violet)
          place(b.name, insetOpaque(crop(raw, x0, y0, x1 - x0 + 1, y1 - y0 + 1)));
          continue;
        }
        const piece = crop(scaled, x0, y0, x1 - x0 + 1, y1 - y0 + 1);
        const mine = new Uint8Array(piece.width * piece.height);
        for (const part of b.parts) for (const p of part.pixels) mine[((p / scaled.width | 0) - y0) * piece.width + (p % scaled.width) - x0] = 1;
        for (let i = 0; i < mine.length; i++) if (!mine[i]) piece.data[i * 4 + 3] = 0;
        place(b.name, piece);
      }
    }
    mkdirSync(join(INCOMING, 'done'), { recursive: true });
    renameSync(join(INCOMING, file), join(INCOMING, 'done', file));
  }
  writeFileSync(SHEET, writePng(sheet));
  writeFileSync(PREVIEW, writePng(drawGuide(sheet, items)));
  console.log(`Imported ${placed.length}: ${placed.join(', ')}`);
  for (const n of notes) console.warn('  note: ' + n);
  unpack();
  console.log(`Preview: ${PREVIEW}`);
}

if (process.argv.includes('unpack')) unpack();
else if (process.argv.includes('import')) importIncoming();
else pack();
