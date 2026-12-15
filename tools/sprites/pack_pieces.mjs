// Packs layered hero pieces (art/blender/pieces.py) for the game, D2-style: the game stacks a hero from
// pieces (head, helm, torso, arms, hands, legs, feet, belt, main, off) instead of loading one whole sheet
// per combination of gear.
//
//   node tools/sprites/pack_pieces.mjs                 every pose in art/renders/pieces/
//   node tools/sprites/pack_pieces.mjs --only=reaver_1h,reaver_1h_camp
//   node tools/sprites/pack_pieces.mjs --src=art/renders/pieces_painted        the painted pieces (tools/skins/gen/detail_pieces.py)
//
// For each pose folder art/renders/pieces/<class>_<pose>[_camp]/ (meta.json, <piece>_<look>/<facing>_<anim>_<nn>.png
// and _d.png) it writes packages/client/src/pieces/<pose>/:
//   <piece>_<look>.png    colour sheet: the straight colour matched to the shared palette with the light ordered
//                         dither (as pack.mjs), alpha = the render's coverage, kept soft (the game darkens the edge
//                         by the coverage of all pieces together, after stacking, the way pack.mjs does one figure)
//   <piece>_<look>_d.png  depth sheet: red and green = distance from the camera, high and low byte (0 = nearest),
//                         alpha 255 where the piece covers the pixel's centre
//   index.json            cell, anchor, top, fps, impact, rows (as the whole sheets) and the pieces packed
// and packages/client/src/pieces/palette.json (the shared palette, for the game's edge darkening).
// Portrait poses (<pose>_portrait: one big frame, art/blender/pieces.py --portrait) keep their full colour: no
// palette, no dither; the game uses the stacked coverage as a soft alpha for them.
import { existsSync, mkdirSync, readdirSync, readFileSync, unlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { readPng, writePng } from './png.mjs';

const ROOT = join(import.meta.dirname, '..', '..');
const SRC_ARG = process.argv.find((a) => a.startsWith('--src='))?.slice(6);
// --src=art/renders/pieces_painted: pack the detail pass's painted copies instead of the plain renders
const SRC = SRC_ARG ? join(ROOT, SRC_ARG) : join(ROOT, 'art', 'renders', 'pieces');
const OUT = join(ROOT, 'packages', 'client', 'src', 'pieces');
const SPRITES = JSON.parse(readFileSync(join(ROOT, 'art', 'sprites.json'), 'utf8'));
const PLAN = JSON.parse(readFileSync(join(ROOT, 'art', 'pieces.json'), 'utf8'));
const PALETTE = JSON.parse(readFileSync(join(ROOT, 'art', 'palette.json'), 'utf8')).colors.map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
const ALPHA_CUT = 0.4;      // as pack.mjs: the game drops stacked coverage below this
const MIN_ALPHA = 8;        // a piece's coverage below this (of 255) is left out
const DITHER = 10;
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16 - 0.5);

const cache = new Map();
function nearest(r, g, b) {
  const key = ((r >> 1) << 14) | ((g >> 1) << 7) | (b >> 1);
  const hit = cache.get(key);
  if (hit !== undefined) return hit;
  let best = 1, bestD = Infinity;
  for (let i = 1; i < PALETTE.length; i++) {
    const p = PALETTE[i];
    const d = 2 * (p[0] - r) ** 2 + 4 * (p[1] - g) ** 2 + 3 * (p[2] - b) ** 2;
    if (d < bestD) [bestD, best] = [d, i];
  }
  cache.set(key, best);
  return best;
}
function quantize(r, g, b, x, y) {
  const t = BAYER[(y & 3) * 4 + (x & 3)] * DITHER;
  const c = (v) => Math.max(0, Math.min(255, Math.round(v + t)));
  return PALETTE[nearest(c(r), c(g), c(b))];
}

function poseInfo(pose) {
  if (pose.endsWith('_portrait')) return { fps: { idle: 1 }, impact: 0 };
  const camp = pose.endsWith('_camp');
  const base = (camp ? pose.slice(0, -5) : pose).replace(/^skin_\d+_/, '');   // a skin's pieces time like the class's own
  const [cls, ...rest] = base.split('_');
  const spec = PLAN[cls]?.poses?.[rest.join('_')];
  const sheet = spec?.sheet && SPRITES[camp ? `${spec.sheet}_camp` : spec.sheet];
  return { fps: sheet?.fps ?? (camp ? { idle: 6 } : { idle: 6, attack: 20, hit: 14, death: 11 }), impact: camp ? 0 : sheet?.impact ?? 0 };
}

const ONLY = process.argv.find((a) => a.startsWith('--only='))?.slice(7).split(',').filter(Boolean);
mkdirSync(OUT, { recursive: true });
writeFileSync(join(OUT, 'palette.json'), JSON.stringify(PALETTE) + '\n');
for (const pose of readdirSync(SRC)) {
  if (ONLY && !ONLY.includes(pose)) continue;
  const dir = join(SRC, pose);
  if (!existsSync(join(dir, 'meta.json'))) continue;
  const meta = JSON.parse(readFileSync(join(dir, 'meta.json'), 'utf8'));
  const cell = meta.cell;
  const portrait = pose.endsWith('_portrait');
  const rows = [];
  for (const facing of meta.facings) for (const [anim, count] of Object.entries(meta.anims)) rows.push({ facing, anim, count });
  const cols = Math.max(...rows.map((r) => r.count));
  const W = cols * cell, H = rows.length * cell;
  const out = join(OUT, pose);
  mkdirSync(out, { recursive: true });
  // a piece counts once every frame and its depth are there (a render still running is left out)
  const last = rows[rows.length - 1];
  const stemOf = (r, i) => `${r.facing}_${r.anim}_${String(i).padStart(2, '0')}`;
  const pieces = readdirSync(dir)
    .filter((n) => !n.startsWith('_') && existsSync(join(dir, n, `${stemOf(rows[0], 0)}.png`)) && existsSync(join(dir, n, `${stemOf(last, last.count - 1)}_d.png`)))
    .sort();
  let top = cell;
  const empty = new Set();
  for (const piece of pieces) {
    const col = { width: W, height: H, data: Buffer.alloc(W * H * 4) };
    const dep = { width: W, height: H, data: Buffer.alloc(W * H * 4) };
    rows.forEach((row, ri) => {
      for (let fi = 0; fi < row.count; fi++) {
        const stem = join(dir, piece, `${row.facing}_${row.anim}_${String(fi).padStart(2, '0')}`);
        const c = readPng(readFileSync(stem + '.png'));
        const d = readPng(readFileSync(stem + '_d.png'));
        for (let y = 0; y < cell; y++)
          for (let x = 0; x < cell; x++) {
            const si = (y * cell + x) * 4;
            const di = ((ri * cell + y) * W + fi * cell + x) * 4;
            const a = c.data[si + 3];
            if (a >= MIN_ALPHA) {
              const p = portrait ? [c.data[si], c.data[si + 1], c.data[si + 2]] : quantize(c.data[si], c.data[si + 1], c.data[si + 2], x, y);
              col.data[di] = p[0]; col.data[di + 1] = p[1]; col.data[di + 2] = p[2]; col.data[di + 3] = a;
              if (ri === 0 && row.anim === 'idle' && a / 255 >= ALPHA_CUT) top = Math.min(top, y);
            }
            if (d.data16[si + 3] > 32768) {
              const z = d.data16[si];
              dep.data[di] = z >> 8; dep.data[di + 1] = z & 255; dep.data[di + 3] = 255;
            }
          }
      }
    });
    if (!col.data.some((v, i) => (i & 3) === 3 && v)) {         // nothing in frame (a sword below a portrait)
      empty.add(piece);
      continue;
    }
    writeFileSync(join(out, `${piece}.png`), writePng(col));
    writeFileSync(join(out, `${piece}_d.png`), writePng(dep));
  }
  const kept = pieces.filter((p) => !empty.has(p));
  for (const f of readdirSync(out)) {      // pieces packed before that aren't in this pose any more (or are empty now)
    if (f.endsWith('.png') && !kept.includes(f.replace(/(_d)?\.png$/, ''))) unlinkSync(join(out, f));
  }
  const index = {};
  rows.forEach((r, ri) => (index[`${r.facing}:${r.anim}`] = { row: ri, frames: r.count }));
  const { fps, impact } = poseInfo(pose);
  const json = { cell, anchor: meta.anchor, top: Math.round(meta.anchor[1] - top), fps, impact, rows: index, pieces: kept };
  writeFileSync(join(out, 'index.json'), JSON.stringify(json, null, 1) + '\n');
  console.log(`${pose}: ${kept.length} pieces${empty.size ? ` (${empty.size} empty, left out)` : ''}, ${rows.length} rows × ${cols} frames -> packages/client/src/pieces/${pose}/`);
}
