/**
 * Player vs player with builds players really make: the bot plays runs for every skill tree and
 * keeps each build that reaches the throne (round 10, level 10, first cycle), then those builds
 * fight each other, tree against tree. This is what online Kings will look like.
 * Run with: npm run pvp                 (60 runs per tree, 200 fights per pairing)
 *           npm run pvp -- 100 400
 */
import { simulateFight } from '../src/sim.js';
import { computeStats } from '../src/stats.js';
import type { Build } from '../src/types.js';
import { CLASS_PLANS, play } from './bot.js';
import { runBuild } from '../src/run.js';

const RUNS = Number(process.argv[2] ?? 60);
const FIGHTS = Number(process.argv[3] ?? 200);
const ROUND = 10;

const pools: Record<string, Build[]> = {};
for (const [classId, plans] of Object.entries(CLASS_PLANS)) {
  for (const [plan, order] of Object.entries(plans)) {
    const key = `${classId.slice(0, 5)}:${plan}`;
    const pool: Build[] = [];
    for (let seed = 1; seed <= RUNS; seed++) {
      let taken = false;
      play(seed, order, classId, (run) => {
        if (!taken && run.crowns === 0 && run.round === ROUND) {
          pool.push(structuredClone(runBuild(run)));
          taken = true;
        }
      });
    }
    pools[key] = pool;
  }
}

const keys = Object.keys(pools).filter((k) => pools[k]!.length > 0);
console.log(`\nBuilds that reached round ${ROUND} (of ${RUNS} runs per tree):`);
console.log(keys.map((k) => `${k} ${pools[k]!.length}`).join(', '));

const dealt: Record<string, Record<string, number>> = {};
const secs: Record<string, number> = {};
const DOT_TYPE: Record<string, string> = { bleed: 'physical', burn: 'fire', poison: 'poison' };

function rate(a: Build[], b: Build[], ka: string, kb: string): number {
  let wins = 0;
  for (let i = 0; i < FIGHTS; i++) {
    const x = a[i % a.length]!;
    const y = b[(i * 7 + 3) % b.length]!;
    const flip = i % 2 === 1;
    const r = flip ? simulateFight(y, x, 1000 + i) : simulateFight(x, y, 1000 + i);
    secs[ka] = (secs[ka] ?? 0) + r.durationMs / 1000;
    secs[kb] = (secs[kb] ?? 0) + r.durationMs / 1000;
    for (const e of r.events) {
      if ((e.kind !== 'hit' && e.kind !== 'dot') || !e.amount) continue;
      const type = e.kind === 'dot' ? DOT_TYPE[e.status ?? ''] ?? 'physical' : e.damageType ?? 'physical';
      const who = (e.side === 0) !== flip ? ka : kb;
      const d = (dealt[who] ??= {});
      d[type] = (d[type] ?? 0) + e.amount;
    }
    if (r.winner === null) wins += 0.5;
    else if ((r.winner === 0) !== flip) wins++;
  }
  return wins / FIGHTS;
}

const W = 8;
console.log(`\nRow's win rate against column, ${FIGHTS} fights per pairing; last column: average against the field.\n`);
console.log('tree'.padEnd(20) + keys.map((k) => k.slice(0, W - 1).padEnd(W)).join('') + 'field');
const field: Record<string, number> = {};
const matrix: Record<string, Record<string, number>> = {};
for (const a of keys) {
  matrix[a] = {};
  for (const b of keys) {
    if (a === b) continue;
    if (matrix[b]?.[a] !== undefined) matrix[a]![b] = 1 - matrix[b]![a]!;
    else matrix[a]![b] = rate(pools[a]!, pools[b]!, a, b);
  }
}
for (const a of keys) {
  const cells = keys.map((b) => (a === b ? '—' : `${Math.round(matrix[a]![b]! * 100)}`).padEnd(W));
  const others = keys.filter((b) => b !== a).map((b) => matrix[a]![b]!);
  field[a] = others.reduce((s, v) => s + v, 0) / others.length;
  console.log(a.padEnd(20) + cells.join('') + `${Math.round(field[a] * 100)}%`);
}
const sorted = Object.values(field).sort((x, y) => x - y);
console.log(`\nField averages: lowest ${Math.round(sorted[0]! * 100)}%, highest ${Math.round(sorted[sorted.length - 1]! * 100)}%.`);
const lopsided = keys.flatMap((a) => keys.filter((b) => b !== a && matrix[a]![b]! >= 0.9).map((b) => `${a} > ${b}`));
console.log(`Pairings won 90%+ of the time: ${lopsided.length} of ${(keys.length * (keys.length - 1)) / 2}.`);

console.log('Defences at round 10 (averages) and the share of damage each tree deals, by type.\n');
const TYPES = ['physical', 'fire', 'cold', 'lightning', 'poison', 'holy'];
console.log('tree'.padEnd(20) + ['dps', 'life', 'armor', 'phys', 'fire', 'cold', 'light', 'pois'].map((h) => h.padStart(6)).join('') + '   ' + TYPES.map((t) => t.slice(0, 5).padStart(6)).join(''));
for (const k of keys) {
  const st = pools[k]!.map(computeStats);
  const avg = (f: (s: (typeof st)[number]) => number): number => st.reduce((t, s) => t + f(s), 0) / st.length;
  const armor = avg((s) => s.armor);
  const physCut = 100 - avg((s) => 10000 / (100 + Math.max(0, s.armor)));
  const total = Object.values(dealt[k] ?? {}).reduce((t, v) => t + v, 0) || 1;
  console.log(
    k.padEnd(20) +
      [total / (secs[k] ?? 1), avg((s) => s.maxHp), armor, physCut, avg((s) => s.fireResist), avg((s) => s.coldResist), avg((s) => s.lightningResist), avg((s) => s.poisonResist)]
        .map((v) => Math.round(v).toString().padStart(6)).join('') + '   ' +
      TYPES.map((t) => `${Math.round(((dealt[k]?.[t] ?? 0) / total) * 100)}%`.padStart(6)).join(''),
  );
}
console.log('');
