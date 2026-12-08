/**
 * The offline throne's Kings, made by the bot (2026-12-06): it plays runs for every skill tree and keeps
 * each build as it stood at the throne (first cycle), the way online Kings will be real players' builds:
 * Pretenders and Challengers as they reached round 10, Kings as they reached round 11 (having beaten a
 * Pretender). A Challenger fights at level 11 and a King at 12 (poolKing spends the extra skill points).
 * Tested 2026-12-06: Kings saved at the round they guard (10, 11, 12) made the last two fights coin flips
 * (first King 6–21% of runs); all saved at round 10 made the final King too easy (won 67–96%).
 * Writes data/kings_pool.json.
 * Run with: npm run kings:pool              (3 builds per tree and tier, from up to 80 runs per tree)
 *           npm run kings:pool -- 4 120
 */
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { CLASSES, SKILL_TREES } from '../src/content.js';
import { partsOf, type BuildParts } from '../src/run.js';
import { CLASS_PLANS, play } from './bot.js';

const PER = Number(process.argv[2] ?? 3);
const RUNS = Number(process.argv[3] ?? 80);

interface PoolEntry extends BuildParts {
  id: string;
  /** Shown as "King: <name>": the tree most of its points went into, and the class. */
  name: string;
  tree: string;
}

/** The tree the build put most points into. */
function mainTree(classId: string, skills: Record<string, number>): { id: string; name: string } {
  const def = SKILL_TREES[classId]!;
  const points: Record<string, number> = {};
  for (const [id, rank] of Object.entries(skills)) {
    const tree = def.skills.find((s) => s.id === id)?.tree;
    if (tree) points[tree] = (points[tree] ?? 0) + rank;
  }
  const best = Object.entries(points).sort((a, b) => b[1] - a[1])[0]?.[0] ?? def.trees[0]!.id;
  return def.trees.find((t) => t.id === best) ?? def.trees[0]!;
}

/** Only what the build needs: gear is identified (a King knows its own items) and nothing else is kept. */
function trimmed(parts: BuildParts): BuildParts {
  const gear = (g: NonNullable<BuildParts['equipped'][keyof BuildParts['equipped']]>) => ({ ...g, identified: true });
  return {
    classId: parts.classId,
    level: parts.level,
    skills: parts.skills,
    equipped: Object.fromEntries(Object.entries(parts.equipped).map(([slot, g]) => [slot, gear(g!)])),
    charms: parts.charms.map(gear),
    relics: parts.relics,
  };
}

const pool: Record<string, PoolEntry[]> = { pretender: [], challenger: [], king: [] };
for (const [classId, plans] of Object.entries(CLASS_PLANS)) {
  for (const [plan, order] of Object.entries(plans)) {
    // Different builds for each tier: the first runs to reach round 10 give the Pretenders, the next the
    // Challengers; the first to reach round 11 give the Kings.
    const got: Record<string, number> = { pretender: 0, challenger: 0, king: 0 };
    for (let seed = 1; seed <= RUNS && Object.values(got).some((n) => n < PER); seed++) {
      const seen = new Set<number>();
      play(seed, order, classId, (run) => {
        if (run.crowns !== 0 || seen.has(run.round)) return;
        const tier = run.round === 11 && got.king! < PER ? 'king'
          : run.round === 10 && got.pretender! < PER ? 'pretender'
          : run.round === 10 && got.challenger! < PER ? 'challenger' : undefined;
        if (!tier) return;
        seen.add(run.round);
        const parts = trimmed(partsOf(run, true));
        const tree = mainTree(classId, parts.skills);
        pool[tier]!.push({ id: `${classId}_${plan}_${tier}_${seed}`, name: `${tree.name} ${CLASSES[classId]?.name ?? classId}`, tree: tree.id, ...parts });
        got[tier]!++;
      });
    }
    console.log(`${classId}:${plan}`.padEnd(26), Object.entries(got).map(([t, n]) => `${t} ${n}`).join(', '));
  }
}

const out = join(import.meta.dirname, '..', '..', '..', 'data', 'kings_pool.json');
const note = 'The offline throne: builds the bot made in real runs (scripts/kings-pool.ts), as they stood at the throne: Pretenders and Challengers on reaching round 10, Kings on reaching round 11. Each tier draws one at random; a Challenger fights at level 11 and a King at 12. Regenerate with npm run kings:pool.';
writeFileSync(out, JSON.stringify({ note, ...pool }) + '\n');
console.log(`\n${Object.values(pool).reduce((n, l) => n + l.length, 0)} Kings written to data/kings_pool.json`);
