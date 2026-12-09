// Makes new skins: copies of a class's character sprite sheets to re-render with a different look.
//
//   npm run skins:new -- all                  one new skin for each of the six classes
//   npm run skins:new -- reaver templar       one new skin for each class named
//   npm run skins:new -- reaver --blender     also copy the class's Blender figures (to re-render in Blender)
//
// A skin is one class's whole look: every armour tier and weapon it can show, in the arena and in camp.
// Each new skin takes the next free number (skin_000, skin_001, …) and gets:
//   art/character-sheet/skin_NNN_<sheet>/     a re-render kit for every sheet of the class (reaver_light,
//                                             reaver_heavy_maul, reaver_light_camp, …): reference, guide,
//                                             prompt.txt (asking for the skin's new look) and incoming/
//   an entry in data/skins.json               its name, class, price in Ash, and forSale: false
//   with --blender: art/blender/skins/skin_NNN_<figure>.blend, copies of every <class>_*.blend
// Then re-render each sheet (an image generator, from the kit's reference and prompt), drop it in the
// kit's incoming/ and import it: npm run characters:import -- --set=skin_NNN_<sheet> (or, for Blender
// copies, art/blender/render_skin.py then npm run skins:add). npm run skins:status lists what each skin
// still lacks. When it's complete, set forSale to true in data/skins.json and deploy.
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const ROOT = join(import.meta.dirname, '..', '..');
const BLENDS = join(ROOT, 'art', 'blender');
const OUT = join(BLENDS, 'skins');
const DATA = join(ROOT, 'data', 'skins.json');
const CLASSES = ['reaver', 'huntress', 'pyromancer', 'gravecaller', 'templar', 'shadowblade'];
const DEFAULT_NAMES = {
  reaver: 'Bloodforged Reaver',
  huntress: 'Wildwood Huntress',
  pyromancer: 'Emberveil Pyromancer',
  gravecaller: 'Bone-white Gravecaller',
  templar: 'Gilded Templar',
  shadowblade: 'Nightshroud Shadowblade',
};
const DEFAULT_PRICE = 300;

const BLENDER = process.argv.includes('--blender');
const SPRITES = JSON.parse(readFileSync(join(ROOT, 'art', 'sprites.json'), 'utf8'));
const asked = process.argv.slice(2).filter((a) => !a.startsWith('--'));
const classes = asked.includes('all') ? CLASSES : asked;
if (!classes.length || classes.some((c) => !CLASSES.includes(c))) {
  console.error(`Name classes (${CLASSES.join(', ')}) or "all".`);
  process.exit(1);
}

const data = existsSync(DATA) ? JSON.parse(readFileSync(DATA, 'utf8')) : {};
data._doc ??=
  'Skins (Ash shop). One entry per skin: name (shown in the shop), class, price (Ash), forSale (true once its sprites are rendered and imported). ' +
  'Edit names, prices and forSale by hand; new entries are added by tools/skins/new-skin.mjs.';
const taken = Object.keys(data).filter((k) => /^skin_\d{3}$/.test(k)).map((k) => Number(k.slice(5)));
let next = taken.length ? Math.max(...taken) + 1 : 0;
const made = [];
for (const cls of classes) {
  const id = `skin_${String(next++).padStart(3, '0')}`;
  data[id] = { name: DEFAULT_NAMES[cls], class: cls, price: DEFAULT_PRICE, forSale: false };
  made.push([id, cls]);
  if (BLENDER) {
    mkdirSync(OUT, { recursive: true });
    const figures = readdirSync(BLENDS).filter((f) => f.startsWith(`${cls}_`) && f.endsWith('.blend'));
    for (const f of figures) {
      const to = join(OUT, `${id}_${f}`);
      if (!existsSync(to)) copyFileSync(join(BLENDS, f), to);
    }
    console.log(`${id}: ${figures.length} Blender figures copied to art/blender/skins/`);
  }
}

// _doc first, then skins in number order.
const ordered = { _doc: data._doc };
for (const k of Object.keys(data).filter((k) => k !== '_doc').sort()) ordered[k] = data[k];
writeFileSync(DATA, JSON.stringify(ordered, null, 2) + '\n');

// The re-render kits (after skins.json, which the kit maker reads for the skin's name).
for (const [id, cls] of made) {
  const sheets = Object.entries(SPRITES).filter(([n, def]) => n.startsWith(`${cls}_`) && !n.includes('_off_') && def.type !== 'backdrop').map(([n]) => `${id}_${n}`);
  const run = spawnSync(process.execPath, [join(ROOT, 'tools', 'sprites', 'characters-sheet.mjs'), 'pack', `--set=${sheets.join(',')}`], { stdio: 'inherit' });
  if (run.status !== 0) process.exit(run.status ?? 1);
  console.log(`${id} (${data[id].name}): ${sheets.length} kits in art/character-sheet/${id}_${cls}_*/`);
}
console.log('data/skins.json updated: edit names, prices and forSale there.');
