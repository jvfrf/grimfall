// Imports skins rendered in Blender (art/blender/render_skin.py) into the game, and says what each skin
// still lacks. (Skins re-rendered from their kits are imported one sheet at a time with
// npm run characters:import -- --set=skin_NNN_<sheet>.)
//
//   npm run skins:add                    every skin that has Blender renders in art/renders/skin_NNN_*/
//   npm run skins:add -- skin_000        just these skins
//   npm run skins:add -- skin_000 --skin-palette   also rebuild the skin's accent colours (after a look change)
//   npm run skins:status                 only the list of what each skin still lacks
//
// For each render folder art/renders/skin_NNN_<sprite>/ it adds skin_NNN_<sprite> to art/sprites.json
// (with the same frame rates as <sprite>) and packs it with the shared palette into
// packages/client/src/sprites/, with the skin's accent colours (art/palettes/skin_NNN.json). Afterwards it lists which sprites of each skin are still missing:
// a skin should have all of them before it's put up for sale (forSale in data/skins.json).
import { execFileSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const ROOT = join(import.meta.dirname, '..', '..');
const RENDERS = join(ROOT, 'art', 'renders');
const SPRITES_FILE = join(ROOT, 'art', 'sprites.json');
const SHEETS = join(ROOT, 'packages', 'client', 'src', 'sprites');
const skins = JSON.parse(readFileSync(join(ROOT, 'data', 'skins.json'), 'utf8'));
const sprites = JSON.parse(readFileSync(SPRITES_FILE, 'utf8'));

/** art/sprites.json's own layout: one sprite per line. */
function compact(all) {
  const line = (v) => JSON.stringify(v).replace(/":/g, '": ').replace(/,"/g, ', "');
  return `{\n${Object.entries(all).map(([k, v]) => `  ${JSON.stringify(k)}: ${line(v)}`).join(',\n')}\n}\n`;
}

const STATUS = process.argv.includes('--status');
const asked = process.argv.slice(2).filter((a) => !a.startsWith('--'));
const wanted = asked.length ? asked : Object.keys(skins).filter((k) => k !== '_doc');
const rendered = existsSync(RENDERS) ? readdirSync(RENDERS) : [];
const toPack = [];
for (const id of wanted) {
  if (!skins[id]) {
    console.error(`${id} isn't in data/skins.json`);
    process.exit(1);
  }
  for (const dir of STATUS ? [] : rendered.filter((d) => d.startsWith(`${id}_`))) {
    if (!existsSync(join(RENDERS, dir, 'meta.json'))) continue;
    const base = dir.slice(id.length + 1);
    if (!sprites[base]) {
      console.warn(`skipping ${dir}: no sprite called ${base}`);
      continue;
    }
    sprites[dir] = { ...sprites[base] };
    toPack.push(dir);
  }
}
if (toPack.length) {
  writeFileSync(SPRITES_FILE, compact(sprites));
  const extra = process.argv.includes('--skin-palette') ? ['--skin-palette'] : [];
  execFileSync(process.execPath, [join(ROOT, 'tools', 'sprites', 'pack.mjs'), `--only=${toPack.join(',')}`, ...extra], { stdio: 'inherit' });
} else if (!STATUS) {
  console.log('No Blender renders of skins to import (art/renders/skin_NNN_*/).');
}

// What each skin still lacks: every body sprite of its class (off-hand layers are shared, not skinned).
for (const id of wanted) {
  const cls = skins[id].class;
  const needed = Object.entries(sprites).filter(([n, def]) => n.startsWith(`${cls}_`) && !n.includes('_off_') && def.type !== 'backdrop').map(([n]) => n);
  const missing = needed.filter((n) => !existsSync(join(SHEETS, `${id}_${n}.png`)));
  console.log(missing.length ? `${id} (${skins[id].name}): ${missing.length} of ${needed.length} sprites still missing, e.g. ${missing.slice(0, 4).join(', ')}` : `${id} (${skins[id].name}): complete`);
}
