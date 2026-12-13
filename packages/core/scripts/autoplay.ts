/**
 * Plays many complete (endless) runs with the bot (scripts/bot.ts) and reports how far they get.
 * Run with: npm run autoplay                       (the Reaver, 300 runs per strategy)
 *           npm run autoplay -- 1000
 *           npm run autoplay -- 300 pyromancer     (one class; "all" for every class)
 *           npm run autoplay -- 300 all hardcore   (Hardcore runs: one soul stone)
 */
import { ROUNDS } from '../src/run.js';
import { CLASS_PLANS, play } from './bot.js';

const RUNS = Number(process.argv[2] ?? 300);
const which = process.argv[3] ?? 'reaver';
const HARDCORE = process.argv[4] === 'hardcore';
// experiments: --stones=2 --fortune=0.2 --rerolls=2
const flag = (k: string): number | undefined => { const a = process.argv.find((x) => x.startsWith(`--${k}=`)); return a ? Number(a.split('=')[1]) : undefined; };
const EXTRA = { stones: flag('stones'), fortune: flag('fortune'), rerolls: flag('rerolls') };
// --ward=K: a second stone that only protects rounds 1..K (it fades after round K if unbroken)
const WARD = flag('ward');
if (WARD) EXTRA.stones = 2;
const wardHook = WARD ? (run: { round: number; soulStones: number }): void => { if (run.round > WARD && run.soulStones > 1) run.soulStones = 1; } : undefined;
const classes = which === 'all' ? Object.keys(CLASS_PLANS) : [which];
const PLANS: Record<string, string[]> = {};
const CLASS_OF: Record<string, string> = {};
for (const c of classes) {
  for (const [name, plan] of Object.entries(CLASS_PLANS[c] ?? {})) {
    const key = classes.length > 1 ? `${c.slice(0, 5)}:${name}` : name;
    PLANS[key] = plan;
    CLASS_OF[key] = c;
  }
}
if (Object.keys(PLANS).length === 0) throw new Error(`No bot plans for ${which}`);

const pct = (n: number, of: number): string => `${((n / of) * 100).toFixed(0)}%`.padStart(5);
console.log(`\n${RUNS} runs per strategy${HARDCORE ? ', Hardcore (one soul stone)' : ''}.`);
console.log('Cycle 1: % of runs that won each round (of runs that got there), then % that beat the first King.\n');
console.log('plan               ' + Array.from({ length: ROUNDS }, (_, i) => `r${i + 1}`.padStart(5)).join('') + '  King 1');
const all: Record<string, ReturnType<typeof play>[]> = {};
for (const [name, plan] of Object.entries(PLANS)) {
  const outcomes = Array.from({ length: RUNS }, (_, i) => play(i + 1, plan, CLASS_OF[name], wardHook as never, { hardcore: HARDCORE, ...EXTRA }));
  all[name] = outcomes;
  const cells = Array.from({ length: ROUNDS }, (_, r) => {
    const reached = outcomes.filter((o) => o.reached >= r + 1).length;
    const won = outcomes.filter((o) => o.wins[r]).length;
    return reached ? pct(won, reached) : '    -';
  });
  console.log(name.padEnd(19) + cells.join('') + '  ' + pct(outcomes.filter((o) => o.crowned).length, RUNS));
}
console.log('\nHow far runs go (rounds reached). Targets: a strong run ends around 15, none past 20.\n');
console.log('plan                median   p90   best  past King  reach 16  reach 20  past 20');
for (const [name, outcomes] of Object.entries(all)) {
  const reached = outcomes.map((o) => o.reached).sort((a, b) => a - b);
  const at = (q: number): number => reached[Math.min(reached.length - 1, Math.floor(q * reached.length))]!;
  const atLeast = (r: number): number => outcomes.filter((o) => o.reached >= r).length;
  console.log(
    name.padEnd(19) +
      String(at(0.5)).padStart(7) +
      String(at(0.9)).padStart(6) +
      String(reached[reached.length - 1]).padStart(7) +
      pct(atLeast(ROUNDS + 1), RUNS).padStart(11) +
      pct(atLeast(16), RUNS).padStart(10) +
      pct(atLeast(20), RUNS).padStart(10) +
      pct(atLeast(21), RUNS).padStart(9),
  );
}

// Per zone, over every strategy: how often its rounds are won (of runs that got there), and the first King.
// Outer zones hold rounds 1-5 (5 is the boss); depths zones hold rounds 6-9 (9 is the elite).
console.log('By zone, all strategies together: mob rounds won, boss/elite won, then first King.\n');
console.log('zone                 runs   mobs   boss   King 1');
const every = Object.values(all).flat();
const zoneIds = [...new Set(every.flatMap((o) => [o.zones.outer, o.zones.depths]))];
for (const z of zoneIds) {
  const outer = every.some((o) => o.zones.outer === z);
  const runs = every.filter((o) => (outer ? o.zones.outer : o.zones.depths) === z);
  const [first, last] = outer ? [1, 5] : [6, 9];
  let mobReached = 0;
  let mobWon = 0;
  for (const o of runs)
    for (let r = first; r < last; r++) if (o.reached >= r) (mobReached++, o.wins[r - 1] && mobWon++);
  const bossReached = runs.filter((o) => o.reached >= last).length;
  const bossWon = runs.filter((o) => o.wins[last - 1]).length;
  console.log(
    z.padEnd(19) + String(runs.length).padStart(6) + pct(mobWon, mobReached).padStart(7) + pct(bossWon, bossReached).padStart(7) +
      pct(runs.filter((o) => o.crowned).length, runs.length).padStart(9),
  );
}
console.log('');
