// Brings re-rendered skin sheets into the game:
//
//   npm run skins:import                   everything in every art/skins/<skin>/rendered/
//   npm run skins:import -- --tolerance=40 if a background came back blotchy and specks remain
//
// Each file in rendered/ named like its sheet (skin_000_reaver_heavy.png, .jpg or .webp) goes through the
// sheet importer (it cuts the frames out and packs them into the game's sprites), then moves to
// rendered/done/. A skin's sheets that aren't re-rendered yet fall back to the class's own in the game.
// When every sheet of a skin is in, set its forSale to true in data/skins.json.
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readdirSync, renameSync, rmSync } from 'node:fs';
import { join } from 'node:path';

const ROOT = join(import.meta.dirname, '..', '..');
const KITS = join(ROOT, 'art', 'character-sheet');
const OUT = join(ROOT, 'art', 'skins');
const pass = process.argv.filter((a) => a.startsWith('--tolerance='));

if (!existsSync(OUT)) {
  console.error('No art/skins/ yet: npm run skins:export first.');
  process.exit(1);
}
let ok = 0;
const failed = [];
for (const folder of readdirSync(OUT).sort()) {
  const rendered = join(OUT, folder, 'rendered');
  if (!existsSync(rendered)) continue;
  for (const file of readdirSync(rendered).filter((f) => /\.(png|jpe?g|webp)$/i.test(f)).sort()) {
    const kit = file.replace(/\.(png|jpe?g|webp)$/i, '');
    const kd = join(KITS, kit);
    if (!existsSync(join(kd, 'layout.json'))) {
      failed.push(`${folder}/rendered/${file}: no sheet called ${kit} (keep the file name of the sheet you re-rendered)`);
      continue;
    }
    // the importer reads the one file in the kit's incoming/
    const incoming = join(kd, 'incoming');
    mkdirSync(incoming, { recursive: true });
    for (const f of readdirSync(incoming).filter((f) => /\.(png|jpe?g|webp)$/i.test(f))) rmSync(join(incoming, f));
    copyFileSync(join(rendered, file), join(incoming, file));
    const run = spawnSync(process.execPath, [join(ROOT, 'tools', 'sprites', 'characters-sheet.mjs'), 'import', `--set=${kit}`, ...pass], { stdio: 'inherit' });
    if (run.status !== 0) {
      failed.push(`${folder}/rendered/${file}: the import stopped (see above)`);
      continue;
    }
    mkdirSync(join(rendered, 'done'), { recursive: true });
    renameSync(join(rendered, file), join(rendered, 'done', file));
    ok++;
  }
}
console.log(`\n${ok} sheet(s) imported.`);
if (failed.length) {
  console.log(`${failed.length} not imported:`);
  for (const f of failed) console.log(`  ${f}`);
  process.exitCode = 1;
}
if (ok) console.log('npm run skins:status shows what each skin still needs.');
