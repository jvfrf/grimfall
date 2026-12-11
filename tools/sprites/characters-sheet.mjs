// A re-render kit for each character's sprite sheet, and the way back in (user's request, 2026-12-06).
//
//   npm run characters:sheet                         a kit for every character sheet (skips kits that exist)
//   npm run characters:sheet -- --set=templar_medium,rotwood_wolf    just these
//   npm run characters:sheet -- --set=templar_medium --force          rewrite a kit (never touches incoming/)
//   npm run characters:import -- --set=templar_medium                 bring a re-render back into the game
//   npm run characters:import -- --set=templar_medium --tolerance=40  ... if the background came back blotchy, not flat
//   npm run characters:revert -- --set=templar_medium                 undo an import (back to the Blender frames)
//
// A character sheet is one sprite in art/sprites.json (a class in one armour tier and weapon, its camp
// pose, a monster, a camp person); shield and second-weapon layers are drawn over a body, so they have
// no kit. Each kit is art/character-sheet/<name>/:
//   <name>_reference.png  every frame of the sheet on plain black, 1536 x 1024 (the shape image
//                         generators make), each in its own square: the picture to re-render
//   <name>_guide.png      the same with each square outlined by animation: green idle, red attack,
//                         yellow hit, grey death; each facing starts a new row
//   layout.json           where every frame sits, for the import
//   prompt.txt            what to ask the image generator, with who the character is (characters.json)
//   incoming/             drop the re-render here (PNG, or JPEG/WebP: python3 with Pillow converts those)
//
// Skins (data/skins.json, tools/skins/new-skin.mjs) have kits too: skin_NNN_<sheet>, made from the
// class's own sheet, with the skin's name in the prompt. A skin's import needs no Blender frames: the
// re-render becomes all of its frames (art/renders/skin_NNN_<sheet>/), and the skin is added to
// art/sprites.json.
//
// The kit is made from the packed sheets in packages/client/src/sprites/, so it works anywhere the
// game does. The import needs the Blender frames in art/renders/<name>/ (the cloud session has them):
// it cuts each square out of the re-render, removes the background (a flat colour found at the picture's
// border, flood-filled in from each square's edge so dark armour inside the figure stays), shrinks it
// back to the frame's exact cell so the feet stay where they were, writes it over the frame (the
// originals are kept once in art/renders/<name>/_before_rerender/), repacks that one sheet with the
// shared palette (pack.mjs --only=<name>) and writes import_preview.png, before and after. Running the
// sheet's Blender script again replaces an imported re-render; characters:revert brings the
// originals back.
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { dirname, extname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { readPng, writePng } from './png.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const MODE = process.argv[2];
const SET = process.argv.find((a) => a.startsWith('--set='))?.slice(6).split(',').map((s) => s.trim()).filter(Boolean);
const FORCE = process.argv.includes('--force');
// How close to the background a pixel must be to be cut away. 16 keeps dark fur and armour on black
// (tested on the Rotwood Wolf); raise it (32-48) for a re-render whose background isn't quite flat.
const TOLERANCE = Number(process.argv.find((a) => a.startsWith('--tolerance='))?.slice(12) ?? 16);
const KITS = join(ROOT, 'art', 'character-sheet');
const SPRITES_DIR = join(ROOT, 'packages', 'client', 'src', 'sprites');
const RENDERS = join(ROOT, 'art', 'renders');
const SPRITES = JSON.parse(readFileSync(join(ROOT, 'art', 'sprites.json'), 'utf8'));
const WHO = JSON.parse(readFileSync(join(KITS, 'characters.json'), 'utf8'));
const SKINS = JSON.parse(readFileSync(join(ROOT, 'data', 'skins.json'), 'utf8'));

/** A skin's sheet (skin_NNN_<sheet>): its skin id and the class's own sheet it copies. */
function skinOf(name) {
  const m = /^(skin_\d{3})_(.+)$/.exec(name);
  return m ? { skin: m[1], base: m[2] } : null;
}

/** The packed sheet a kit is drawn from: a skin's own once imported, else the class's. */
function sourceSheet(name) {
  const k = skinOf(name);
  return k && !existsSync(join(SPRITES_DIR, `${name}.png`)) ? k.base : name;
}

const W = 1536;
const H = 1024;
const GAP = 8; // empty pixels around each square, so a generator's drift doesn't reach the neighbour
const MAX_SCALE = 4;
const ANIM_COLOUR = { idle: [80, 170, 90], attack: [200, 70, 60], hit: [210, 190, 60], death: [140, 140, 140] };
const FACING_WORDS = { dl: 'facing down-left, towards the viewer', ur: 'facing up-right, away from the viewer', front: 'facing the viewer' };

/** The character sheets: every sprite but backdrops and the layers drawn over a body. */
function characterSheets() {
  return Object.entries(SPRITES).filter(([name, def]) => def.type !== 'backdrop' && !name.includes('_off_')).map(([name]) => name);
}

function blank(width, height, rgba = [0, 0, 0, 0]) {
  const data = Buffer.alloc(width * height * 4);
  for (let i = 0; i < width * height; i++) data.set(rgba, i * 4);
  return { width, height, data };
}

/** The frames of a packed sheet, in order: facing by facing, animation by animation. */
function framesOf(name) {
  const json = JSON.parse(readFileSync(join(SPRITES_DIR, `${name}.json`), 'utf8'));
  const frames = [];
  for (const [key, { row, frames: count }] of Object.entries(json.rows)) {
    const [facing, anim] = key.split(':');
    for (let i = 0; i < count; i++) frames.push({ facing, anim, i, sx: i * json.cell, sy: row * json.cell });
  }
  return { json, frames };
}

/** The biggest square pitch at which the frames fit the 3:2 sheet with each facing starting a new row. */
function layoutFor(frames, cell) {
  const byFacing = [];
  for (const f of frames) {
    if (!byFacing.length || byFacing[byFacing.length - 1][0].facing !== f.facing) byFacing.push([]);
    byFacing[byFacing.length - 1].push(f);
  }
  for (let pitch = Math.min(512, cell * MAX_SCALE + 2 * GAP); pitch >= 24; pitch--) {
    const cols = Math.floor(W / pitch);
    const rows = byFacing.reduce((n, group) => n + Math.ceil(group.length / cols), 0);
    if (rows * pitch > H) continue;
    const size = pitch - 2 * GAP;
    const offX = Math.floor((W - cols * pitch) / 2);
    const offY = Math.floor((H - rows * pitch) / 2);
    const placed = [];
    let r = 0;
    for (const group of byFacing) {
      group.forEach((f, k) => placed.push({ ...f, x: offX + (k % cols) * pitch + GAP, y: offY + (r + Math.floor(k / cols)) * pitch + GAP, size }));
      r += Math.ceil(group.length / cols);
    }
    return { pitch, cols, rows, size, frames: placed };
  }
  throw new Error('Too many frames for one sheet');
}

/** Bilinear sample of a straight-alpha RGBA image, premultiplied, at (x, y) in its pixel space. */
function sample(img, x, y) {
  const x0 = Math.max(0, Math.min(img.width - 1, Math.floor(x)));
  const y0 = Math.max(0, Math.min(img.height - 1, Math.floor(y)));
  const x1 = Math.min(img.width - 1, x0 + 1);
  const y1 = Math.min(img.height - 1, y0 + 1);
  const fx = Math.max(0, Math.min(1, x - x0));
  const fy = Math.max(0, Math.min(1, y - y0));
  const out = [0, 0, 0, 0];
  for (const [px, py, w] of [[x0, y0, (1 - fx) * (1 - fy)], [x1, y0, fx * (1 - fy)], [x0, y1, (1 - fx) * fy], [x1, y1, fx * fy]]) {
    const i = (py * img.width + px) * 4;
    const a = img.data[i + 3] / 255;
    out[0] += img.data[i] * a * w;
    out[1] += img.data[i + 1] * a * w;
    out[2] += img.data[i + 2] * a * w;
    out[3] += a * w;
  }
  return out;
}

/** Who the sheet shows, for the prompt. */
function describe(name) {
  const k = skinOf(name);
  if (k) {
    const skin = SKINS[k.skin];
    const camp = k.base.endsWith('_camp');
    const [cls, tier, ...rest] = (camp ? k.base.slice(0, -5) : k.base).split('_');
    const c = WHO.classes[cls];
    if (!skin?.look || !c || !['light', 'medium', 'heavy'].includes(tier)) {
      return `${describe(k.base)}. Give this character a new look, "${skin?.name ?? k.skin}": new colours, materials and armour details, but the same build, silhouette, weapon and poses, so it still reads as the same class`;
    }
    // data/skins.json: the skin's look, this armour tier's, and the weapon's
    const weapon = rest.join('_');
    const hold = weapon ? WHO.weapons[weapon] ?? `holding a ${weapon.replace('_', ' ')}` : c.default;
    const palette = skin.palette?.length ? ` Main colours: ${skin.palette.join(', ')}.` : '';
    return (
      `${c.base}, ${hold}${camp ? `; ${WHO.camp}` : ''}. ` +
      `Re-skin this character as "${skin.name}": ${skin.look}. In this armour: ${skin[tier] ?? c[tier]}. ${weapon ? `The ${weapon.replace('_', ' ')} in this skin's colours and materials.` : skin.weapon ? `Weapon: ${skin.weapon}.` : ''}${palette} ` +
      'Change only colours, materials, trims and glows: keep the same build, silhouette, weapon shape and poses as the input, so it still reads as the same class'
    );
  }
  const camp = name.endsWith('_camp');
  const core = camp ? name.slice(0, -5) : name;
  const [cls, tier, ...rest] = core.split('_');
  const c = WHO.classes[cls];
  if (c && ['light', 'medium', 'heavy'].includes(tier)) {
    const weapon = rest.join('_');
    const hold = weapon ? WHO.weapons[weapon] ?? `holding a ${weapon.replace('_', ' ')}` : c.default;
    return `${c.base}, ${c[tier]}, ${hold}${camp ? `; ${WHO.camp}` : ''}`;
  }
  return WHO.others[core] ?? WHO.others[name] ?? core.replace(/_/g, ' ');
}

function makeKit(name) {
  const dir = join(KITS, name);
  if (existsSync(join(dir, 'layout.json')) && !FORCE) return false;
  mkdirSync(join(dir, 'incoming', 'done'), { recursive: true });
  const source = sourceSheet(name);
  const { json, frames } = framesOf(source);
  const sheet = readPng(readFileSync(join(SPRITES_DIR, `${source}.png`)));
  const lay = layoutFor(frames, json.cell);
  const ref = blank(W, H, [0, 0, 0, 255]);
  const guide = blank(W, H, [0, 0, 0, 255]);
  const scale = lay.size / json.cell;
  for (const f of lay.frames) {
    for (let y = 0; y < lay.size; y++) {
      for (let x = 0; x < lay.size; x++) {
        const [r, g, b, a] = sample(sheet, f.sx + (x + 0.5) / scale - 0.5, f.sy + (y + 0.5) / scale - 0.5);
        if (a <= 0) continue;
        const i = ((f.y + y) * W + f.x + x) * 4;
        // over black: premultiplied colour is the result
        for (const img of [ref, guide]) img.data.set([Math.round(r), Math.round(g), Math.round(b), 255], i);
      }
    }
    // the guide's outline, one pixel outside the square, in the animation's colour
    const col = ANIM_COLOUR[f.anim] ?? [200, 200, 200];
    for (let k = -1; k <= lay.size; k++) {
      for (const [x, y] of [[f.x + k, f.y - 1], [f.x + k, f.y + lay.size], [f.x - 1, f.y + k], [f.x + lay.size, f.y + k]]) {
        if (x >= 0 && y >= 0 && x < W && y < H) guide.data.set([...col, 255], (y * W + x) * 4);
      }
    }
  }
  writeFileSync(join(dir, `${name}_reference.png`), writePng(ref));
  writeFileSync(join(dir, `${name}_guide.png`), writePng(guide));
  writeFileSync(join(dir, 'layout.json'), JSON.stringify({ sheet: name, width: W, height: H, cell: json.cell, size: lay.size, frames: lay.frames.map(({ facing, anim, i, x, y }) => ({ facing, anim, i, x, y })) }, null, 1) + '\n');

  // the prompt: who it is, and the rows facing by facing
  const rows = [];
  let row = 1;
  for (const facing of [...new Set(lay.frames.map((f) => f.facing))]) {
    const fs = lay.frames.filter((f) => f.facing === facing);
    const n = Math.ceil(fs.length / lay.cols);
    const anims = [...new Set(fs.map((f) => f.anim))].map((a) => `${a} (${fs.filter((f) => f.anim === a).length})`).join(', ');
    rows.push(`Row${n > 1 ? `s ${row}–${row + n - 1}` : ` ${row}`}: ${FACING_WORDS[facing] ?? facing}: ${anims}, left to right.`);
    row += n;
  }
  const total = lay.frames.length;
  writeFileSync(join(dir, 'prompt.txt'), `Re-render this sprite sheet of ${total} animation frames of one character for a dark-fantasy action RPG in the style of
Diablo II (1999/2000): painterly, gritty, low-key lighting from the upper left, muted earthy colours with small glowing
accents. The character: ${describe(name)}.

Every square holds one frame of the same character, from the same camera, in animation order:
${rows.join('\n')}
Keep the exact layout: one figure per square, the same pose, size and place as in the input (the feet on the same
spot in every square), clear gaps between squares, on the same plain pure-black background. Keep the character
identical in every frame (same armour, colours and weapon). No ground, no shadows, no text, no frames, no borders.
${name}_guide.png outlines each square: green idle, red attack, yellow hit, grey death.

Save the result as a PNG (or JPEG) in art/character-sheet/${name}/incoming/, then:
npm run characters:import -- --set=${name}
(if the background came back blotchy rather than flat and specks remain, add --tolerance=40)
`);
  return true;
}

/** The re-render, read as RGBA (JPEG and WebP through Pillow). */
function readPicture(file) {
  if (extname(file).toLowerCase() === '.png') return readPng(readFileSync(file));
  const tmp = join(tmpdir(), `character-import-${process.pid}.png`);
  const run = spawnSync('python3', ['-c', 'import sys; from PIL import Image; Image.open(sys.argv[1]).convert("RGBA").save(sys.argv[2])', file, tmp]);
  if (run.status !== 0) throw new Error(`Couldn't read ${file}: save it as a PNG (or install Pillow for python3)`);
  const img = readPng(readFileSync(tmp));
  rmSync(tmp);
  return img;
}

/** The background colour: the median of the picture's border. */
function borderColour(img) {
  const rs = [], gs = [], bs = [];
  const take = (x, y) => {
    const i = (y * img.width + x) * 4;
    rs.push(img.data[i]); gs.push(img.data[i + 1]); bs.push(img.data[i + 2]);
  };
  for (let x = 0; x < img.width; x += 2) { take(x, 0); take(x, img.height - 1); }
  for (let y = 0; y < img.height; y += 2) { take(0, y); take(img.width - 1, y); }
  const med = (a) => a.sort((p, q) => p - q)[a.length >> 1];
  return [med(rs), med(gs), med(bs)];
}

function importKit(name) {
  const dir = join(KITS, name);
  if (!existsSync(join(dir, 'layout.json'))) throw new Error(`No kit for ${name}: npm run characters:sheet -- --set=${name}`);
  const renders = join(RENDERS, name);
  if (skinOf(name)) prepareSkin(name);
  else if (!existsSync(join(renders, 'meta.json'))) throw new Error(`The Blender frames for ${name} aren't here (art/renders/${name}/): run the import where they are.`);
  const incoming = join(dir, 'incoming');
  const files = readdirSync(incoming).filter((f) => /\.(png|jpe?g|webp)$/i.test(f));
  if (!files.length) throw new Error(`Nothing in art/character-sheet/${name}/incoming/`);
  const lay = JSON.parse(readFileSync(join(dir, 'layout.json'), 'utf8'));
  const pic = readPicture(join(incoming, files[0]));
  const sx = pic.width / lay.width;
  const sy = pic.height / lay.height;
  const bg = borderColour(pic);
  const near = (i) => Math.hypot(pic.data[i] - bg[0], pic.data[i + 1] - bg[1], pic.data[i + 2] - bg[2]) <= TOLERANCE;

  // keep the Blender frames once, so an import can be undone
  const keep = join(renders, '_before_rerender');
  if (!existsSync(keep)) {
    mkdirSync(keep);
    for (const f of readdirSync(renders).filter((f) => f.endsWith('.png'))) copyFileSync(join(renders, f), join(keep, f));
  }
  const before = readPng(readFileSync(join(SPRITES_DIR, `${sourceSheet(name)}.png`)));
  const cell = lay.cell;
  for (const f of lay.frames) {
    // the square in the re-render
    const x0 = Math.round(f.x * sx), y0 = Math.round(f.y * sy);
    const w = Math.max(1, Math.round(lay.size * sx)), h = Math.max(1, Math.round(lay.size * sy));
    // background: flood-filled in from the square's edge through pixels near the border colour
    const bgMask = new Uint8Array(w * h);
    const stack = [];
    const push = (x, y) => {
      if (x < 0 || y < 0 || x >= w || y >= h) return;
      const k = y * w + x;
      if (bgMask[k]) return;
      const px = Math.min(pic.width - 1, x0 + x), py = Math.min(pic.height - 1, y0 + y);
      if (!near((py * pic.width + px) * 4)) return;
      bgMask[k] = 1;
      stack.push(x, y);
    };
    for (let x = 0; x < w; x++) { push(x, 0); push(x, h - 1); }
    for (let y = 0; y < h; y++) { push(0, y); push(w - 1, y); }
    while (stack.length) {
      const y = stack.pop(), x = stack.pop();
      push(x + 1, y); push(x - 1, y); push(x, y + 1); push(x, y - 1);
    }
    // shrink the square to the cell by averaging (premultiplied), keeping its place
    const out = blank(cell, cell);
    for (let cy = 0; cy < cell; cy++) {
      for (let cx = 0; cx < cell; cx++) {
        const ax = Math.floor((cx * w) / cell), bx = Math.max(ax + 1, Math.floor(((cx + 1) * w) / cell));
        const ay = Math.floor((cy * h) / cell), by = Math.max(ay + 1, Math.floor(((cy + 1) * h) / cell));
        let r = 0, g = 0, b = 0, a = 0, n = 0;
        for (let y = ay; y < by && y < h; y++) {
          for (let x = ax; x < bx && x < w; x++) {
            n++;
            if (bgMask[y * w + x]) continue;
            const i = ((Math.min(pic.height - 1, y0 + y)) * pic.width + Math.min(pic.width - 1, x0 + x)) * 4;
            r += pic.data[i]; g += pic.data[i + 1]; b += pic.data[i + 2]; a++;
          }
        }
        if (!a) continue;
        out.data.set([Math.round(r / a), Math.round(g / a), Math.round(b / a), Math.round((255 * a) / n)], (cy * cell + cx) * 4);
      }
    }
    writeFileSync(join(renders, `${f.facing}_${f.anim}_${String(f.i).padStart(2, '0')}.png`), writePng(out));
  }
  const pack = spawnSync('node', [join(ROOT, 'tools', 'sprites', 'pack.mjs'), `--only=${name}`], { stdio: 'inherit' });
  if (pack.status !== 0) throw new Error('Packing failed');
  // before and after, side by side
  const after = readPng(readFileSync(join(SPRITES_DIR, `${name}.png`)));
  const prev = blank(before.width * 2 + 16, Math.max(before.height, after.height), [24, 20, 18, 255]);
  for (const [img, ox] of [[before, 0], [after, before.width + 16]]) {
    for (let y = 0; y < img.height; y++) {
      for (let x = 0; x < img.width; x++) {
        const i = (y * img.width + x) * 4;
        const a = img.data[i + 3] / 255;
        if (!a) continue;
        const o = (y * prev.width + ox + x) * 4;
        for (let k = 0; k < 3; k++) prev.data[o + k] = Math.round(img.data[i + k] * a + prev.data[o + k] * (1 - a));
      }
    }
  }
  writeFileSync(join(dir, 'import_preview.png'), writePng(prev));
  mkdirSync(join(incoming, 'done'), { recursive: true });
  renameSync(join(incoming, files[0]), join(incoming, 'done', files[0]));
  console.log(`${name}: imported ${lay.frames.length} frames from ${files[0]} (background ${bg.join(',')}, tolerance ${TOLERANCE}); before and after in art/character-sheet/${name}/import_preview.png`);
}

/** A skin's first import: its frames folder (meta.json from the class's own sheet) and its art/sprites.json entry. */
function prepareSkin(name) {
  const { base } = skinOf(name);
  const renders = join(RENDERS, name);
  if (!existsSync(join(renders, 'meta.json'))) {
    const json = JSON.parse(readFileSync(join(SPRITES_DIR, `${base}.json`), 'utf8'));
    const facings = [], anims = {};
    for (const [key, { frames }] of Object.entries(json.rows)) {
      const [facing, anim] = key.split(':');
      if (!facings.includes(facing)) facings.push(facing);
      anims[anim] = frames;
    }
    mkdirSync(renders, { recursive: true });
    writeFileSync(join(renders, 'meta.json'), JSON.stringify({ cell: json.cell, anchor: json.anchor, facings, anims }, null, 1));
  }
  if (!SPRITES[name]) {
    SPRITES[name] = { ...SPRITES[base] };
    const line = (v) => JSON.stringify(v).replace(/":/g, '": ').replace(/,"/g, ', "');
    writeFileSync(join(ROOT, 'art', 'sprites.json'), `{\n${Object.entries(SPRITES).map(([k, v]) => `  ${JSON.stringify(k)}: ${line(v)}`).join(',\n')}\n}\n`);
  }
}

function revert(name) {
  const renders = join(RENDERS, name);
  const keep = join(renders, '_before_rerender');
  if (!existsSync(keep)) throw new Error(`${name} has no import to undo`);
  for (const f of readdirSync(keep)) copyFileSync(join(keep, f), join(renders, f));
  rmSync(keep, { recursive: true });
  const pack = spawnSync('node', [join(ROOT, 'tools', 'sprites', 'pack.mjs'), `--only=${name}`], { stdio: 'inherit' });
  if (pack.status !== 0) throw new Error('Packing failed');
  console.log(`${name}: back to the Blender frames`);
}

const names = SET ?? characterSheets();
for (const name of names) {
  const k = skinOf(name);
  if (k ? !SKINS[k.skin] || !SPRITES[k.base] : !SPRITES[name]) throw new Error(`No sprite named ${name} in art/sprites.json${k ? ` (or no ${k.skin} in data/skins.json)` : ''}`);
}
if (MODE === 'pack') {
  let made = 0;
  for (const name of names) if (existsSync(join(SPRITES_DIR, `${sourceSheet(name)}.png`)) && makeKit(name)) made++;
  console.log(`${made} kit${made === 1 ? '' : 's'} written to art/character-sheet/ (${names.length - made} already there or not packed yet; --force rewrites)`);
} else if (MODE === 'import') {
  if (!SET) throw new Error('Name the sheet: npm run characters:import -- --set=<name>');
  for (const name of names) importKit(name);
} else if (MODE === 'revert') {
  if (!SET) throw new Error('Name the sheet: npm run characters:revert -- --set=<name>');
  for (const name of names) revert(name);
} else {
  throw new Error('Use pack, import or revert');
}
