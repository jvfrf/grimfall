/**
 * Balance check: runs many fights between every pair of example builds (and
 * against the monsters) and prints win rates. Run with: npm run balance
 * Optional: npm run balance -- 2000   (fights per pairing, default 500)
 */
import { BUILD_DEFS, ENCOUNTERS, MONSTERS, encounter, exampleBuild, monsterBuild } from '../src/content.js';
import type { Team } from '../src/sim.js';
import { simulateFight } from '../src/sim.js';
import type { Build } from '../src/types.js';

const fights = Number(process.argv[2] ?? 500);

function winRate(a: Build, b: Team): { rate: number; avgSeconds: number } {
  let wins = 0;
  let draws = 0;
  let totalMs = 0;
  for (let seed = 1; seed <= fights; seed++) {
    // Alternate sides so neither build always acts as fighter 0.
    const swap = seed % 2 === 0;
    // Packs always stay on side 1; single builds alternate sides so neither always acts as side 0.
    const flip = swap && !Array.isArray(b);
    const result = flip ? simulateFight(b as Build, a, seed) : simulateFight(a, b, seed);
    totalMs += result.durationMs;
    if (result.winner === null) draws++;
    else if ((result.winner === 0) !== flip) wins++;
  }
  return { rate: (wins + draws / 2) / fights, avgSeconds: totalMs / fights / 1000 };
}

const players = Object.values(BUILD_DEFS)
  .filter((def) => def.level === 10)
  .map((def) => def.id);
console.log(`\nLevel-10 builds, ${fights} fights per pairing (row's win rate vs column, average fight length)\n`);
const header = ['', ...players].map((s) => s.padEnd(18)).join('');
console.log(header);
for (const rowId of players) {
  const cells = players.map((colId) => {
    if (rowId === colId) return '—'.padEnd(18);
    const { rate, avgSeconds } = winRate(exampleBuild(rowId), exampleBuild(colId));
    return `${(rate * 100).toFixed(0)}% (${avgSeconds.toFixed(0)}s)`.padEnd(18);
  });
  console.log(rowId.padEnd(18) + cells.join(''));
}

const opponents: [string, Team][] = [
  ...Object.values(MONSTERS)
    .filter((m) => m.kind !== 'summon')
    .map((m): [string, Team] => [m.id, monsterBuild(m.id)]),
  ...Object.keys(ENCOUNTERS).map((id): [string, Team] => [id, encounter(id)]),
];
const COL = Math.max(...opponents.map(([id]) => id.length)) + 1;
const ROW = Math.max(...Object.keys(BUILD_DEFS).map((id) => id.length)) + 1;
console.log(`\nAgainst monsters and packs (win rate, average fight length)\n`);
console.log(['build'.padEnd(ROW), ...opponents.map(([id]) => id.padEnd(COL))].join(''));
for (const buildId of Object.keys(BUILD_DEFS)) {
  const cells = opponents.map(([, team]) => {
    const { rate, avgSeconds } = winRate(exampleBuild(buildId), team);
    return `${(rate * 100).toFixed(0)}% ${avgSeconds.toFixed(0)}s`.padEnd(COL);
  });
  console.log(buildId.padEnd(ROW) + cells.join(''));
}
console.log('');
