// Gathers each skin into one folder to re-render by hand:
//
//   npm run skins:export                 every skin in data/skins.json
//   npm run skins:export -- skin_006     just these
//
// art/skins/skin_NNN_<name>/
//   skin_NNN_<sheet>.png         every sprite sheet of the skin's class, named with the skin's id
//   skin_NNN_<sheet>_guide.png   the same, each frame outlined by animation (green idle, red attack, yellow hit, grey death)
//   PROMPTS.md                   the prompt for every sheet, with this skin's look written in (from data/skins.json)
//   rendered/                    put each re-render here under the same file name, then: npm run skins:import
//
// The sheets come from the skin's kits (art/character-sheet/skin_NNN_<sheet>/), which this makes first
// if they're missing, and rewrites the prompts of (the look in data/skins.json may have changed). Kits
// and these folders are built from the game's own sprites, so they're not kept in git.
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const ROOT = join(import.meta.dirname, '..', '..');
const KITS = join(ROOT, 'art', 'character-sheet');
const OUT = join(ROOT, 'art', 'skins');
const SKINS = JSON.parse(readFileSync(join(ROOT, 'data', 'skins.json'), 'utf8'));
const SPRITES = JSON.parse(readFileSync(join(ROOT, 'art', 'sprites.json'), 'utf8'));

const asked = process.argv.slice(2).filter((a) => !a.startsWith('--'));
const ids = Object.keys(SKINS).filter((k) => /^skin_\d{3}$/.test(k) && (!asked.length || asked.includes(k)));
if (asked.length && ids.length !== asked.length) {
  console.error(`Unknown skin(s): ${asked.filter((a) => !ids.includes(a)).join(', ')}`);
  process.exit(1);
}

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
/** The class's sheets a skin re-renders (every armour tier, weapon and camp pose; not off-hand layers). */
const sheetsOf = (cls) =>
  Object.entries(SPRITES)
    .filter(([n, def]) => n.startsWith(`${cls}_`) && !n.includes('_off_') && def.type !== 'backdrop')
    .map(([n]) => n)
    .sort();

for (const id of ids) {
  const skin = SKINS[id];
  const kits = sheetsOf(skin.class).map((s) => `${id}_${s}`);
  // (re)write the kits: the reference and guide pictures, and the prompts with the current look
  const run = spawnSync(process.execPath, [join(ROOT, 'tools', 'sprites', 'characters-sheet.mjs'), 'pack', `--set=${kits.join(',')}`, '--force'], {
    stdio: ['ignore', 'ignore', 'inherit'],
  });
  if (run.status !== 0) process.exit(run.status ?? 1);

  const dir = join(OUT, `${id}_${slug(skin.name)}`);
  mkdirSync(join(dir, 'rendered'), { recursive: true });
  const prompts = [
    `# ${skin.name} (${id})`,
    '',
    `${skin.class[0].toUpperCase()}${skin.class.slice(1)} skin, ${skin.price} Ash${skin.needs ? ` (needs ${skin.needs === 'crown' ? 'a crown online' : 'a Hardcore crown'})` : ''}.`,
    '',
    `**The look:** ${skin.look ?? '(not written yet: add "look" in data/skins.json)'}.`,
    skin.light ? `- Light armour: ${skin.light}` : '',
    skin.medium ? `- Medium armour: ${skin.medium}` : '',
    skin.heavy ? `- Heavy armour: ${skin.heavy}` : '',
    skin.weapon ? `- Weapon: ${skin.weapon}` : '',
    skin.palette?.length ? `- Main colours: ${skin.palette.join(', ')}` : '',
    '',
    `For each sheet below: give the image generator \`<sheet>.png\` (and \`<sheet>_guide.png\` if it takes a second image) with its prompt, ` +
      'save the result in `rendered/` under the same name as the sheet, then run `npm run skins:import`.',
    '',
  ].filter((l, i, a) => l !== '' || a[i - 1] !== '');
  let done = 0;
  for (const kit of kits) {
    const kd = join(KITS, kit);
    copyFileSync(join(kd, `${kit}_reference.png`), join(dir, `${kit}.png`));
    copyFileSync(join(kd, `${kit}_guide.png`), join(dir, `${kit}_guide.png`));
    const prompt = readFileSync(join(kd, 'prompt.txt'), 'utf8')
      .replace(/\n\nSave the result[\s\S]*$/, '');
    prompts.push(`## ${kit}.png`, '', '```', prompt.trim(), '```', '');
    if (readdirSync(join(dir, 'rendered')).some((f) => f.startsWith(`${kit}.`))) done++;
  }
  writeFileSync(join(dir, 'PROMPTS.md'), prompts.join('\n'));
  console.log(`${id} ${skin.name}: ${kits.length} sheets in art/skins/${id}_${slug(skin.name)}/ (${done} already in rendered/)`);
}
