/**
 * Per-build damage per second (by source) and survivability against a neutral dummy,
 * measured over the first 60 s so Sudden Death does not skew it. Run with: npm run diag
 */
import { BUILD_DEFS, exampleBuild, computeStats, simulateFight, emptyStats } from '../src/index.js';
import type { Build, FightResult } from '../src/index.js';
const dummy = (o: any = {}): Build => ({ name: 'Dummy', classId: 't', level: 10, base: { ...emptyStats(), maxHp: 1e7, armor: 30, attackSpeed: 1, minDamage: 0, maxDamage: 0, critMultiplier: 150, ...o }, items: [], relics: [] });
const dealtBy = (r: FightResult, side: 0 | 1) => {
  const by: Record<string, number> = {};
  for (const e of r.events) if ((e.kind === 'hit' || e.kind === 'dot') && e.side === side && e.t < 60000) by[e.label ?? '?'] = (by[e.label ?? '?'] ?? 0) + (e.amount ?? 0);
  return by;
};
for (const id of Object.keys(BUILD_DEFS)) {
  const b = exampleBuild(id); const s = computeStats(b); const N = 40;
  const off: Record<string, number> = {}; let taken = 0;
  for (let seed = 1; seed <= N; seed++) {
    for (const [k, v] of Object.entries(dealtBy(simulateFight(b, dummy(), seed), 0))) off[k] = (off[k] ?? 0) + v / 60 / N;
    taken += Object.values(dealtBy(simulateFight(dummy({ minDamage: 12, maxDamage: 18, attackSpeed: 1.2 }), b, seed), 0)).reduce((a, c) => a + c, 0) / 60 / N;
  }
  const total = Object.values(off).reduce((a, c) => a + c, 0);
  console.log(id.padEnd(18), `HP ${s.maxHp}`, `dps ${total.toFixed(1)}`, `takenPerSec ${taken.toFixed(1)}`, `survives ${(s.maxHp / taken).toFixed(0)}s`, JSON.stringify(Object.fromEntries(Object.entries(off).map(([k, v]) => [k, +v.toFixed(1)]))));
}
