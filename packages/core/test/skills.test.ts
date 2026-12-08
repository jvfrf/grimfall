import { describe, expect, it } from 'vitest';
import { SKILL_TREES, playerBuild } from '../src/content.js';
import { DOT_FROM_HIT, simulateFight } from '../src/sim.js';
import { compileSkills, scaleTrigger, validateSkills } from '../src/skills.js';
import { emptyStats } from '../src/stats.js';
import type { Build } from '../src/types.js';

const reaver = SKILL_TREES.reaver!;

function dummy(overrides: Partial<Build['base']> = {}): Build {
  return {
    name: 'Dummy',
    classId: 'test',
    level: 1,
    base: { ...emptyStats(), maxHp: 3000, attackSpeed: 1, minDamage: 1, maxDamage: 1, critMultiplier: 150, ...overrides },
    items: [],
    relics: [],
  };
}

describe('Reaver skill tree data', () => {
  it('has 3 trees of 10 skills each', () => {
    expect(reaver.trees).toHaveLength(3);
    for (const tree of reaver.trees) {
      expect(reaver.skills.filter((s) => s.tree === tree.id)).toHaveLength(10);
    }
  });

  it('every prerequisite and synergy points at a real skill', () => {
    const ids = new Set(reaver.skills.map((s) => s.id));
    for (const skill of reaver.skills) {
      for (const req of skill.requires ?? []) expect(ids.has(req), `${skill.id} requires ${req}`).toBe(true);
      for (const syn of skill.synergies ?? []) expect(ids.has(syn.from), `${skill.id} synergy ${syn.from}`).toBe(true);
    }
  });

  it('every skill can be learned by level 12', () => {
    for (const skill of reaver.skills) expect(skill.levelReq).toBeLessThanOrEqual(12);
  });
});

describe('skill rules', () => {
  it('accepts a legal allocation', () => {
    expect(validateSkills(reaver, { rend: 2, lacerate: 1 }, 3)).toEqual([]);
  });

  it('rejects spending more points than the level gives', () => {
    expect(validateSkills(reaver, { rend: 3 }, 2).join()).toMatch(/3 skill points spent/);
  });

  it('rejects a skill above the character level', () => {
    expect(validateSkills(reaver, { rend: 1, hemorrhage: 1, lacerate: 1 }, 5).join()).toMatch(/Hemorrhage needs level 6/);
  });

  it('rejects a skill without its prerequisite', () => {
    expect(validateSkills(reaver, { lacerate: 1 }, 5).join()).toMatch(/needs a point in Rend/);
  });

  it('rejects ranks above the maximum', () => {
    expect(validateSkills(reaver, { rend: 6 }, 10).join()).toMatch(/above its maximum/);
  });
});

describe('skill scaling', () => {
  it('passive stats grow per rank', () => {
    const [item] = compileSkills(reaver, { frenzy: 4 }, 4);
    expect(item?.stats.attackSpeed).toBeCloseTo(0.2);
  });

  it('trigger numbers grow per rank and fill in the tooltip', () => {
    const def = reaver.skills.find((s) => s.id === 'crushing_blow')!.trigger!;
    const rank3 = scaleTrigger(def, 3);
    expect(rank3.effect).toMatchObject({ do: 'damage', amount: 16 });
    expect(rank3.text).toBe('On crit: deal 16 damage');
  });

  it('synergies boost the skill they feed', () => {
    const plain = compileSkills(reaver, { brute_force: 1, crushing_blow: 1 }, 3);
    const boosted = compileSkills(reaver, { brute_force: 2, crushing_blow: 1 }, 3);
    const amount = (items: typeof plain) => {
      const effect = items.find((i) => i.name === 'Crushing Blow')?.triggers?.[0]?.effect;
      return effect?.do === 'damage' ? effect.amount : 0;
    };
    expect(amount(boosted)).toBeGreaterThan(amount(plain));
  });

  it('"every Nth hit" gets more frequent with Earthshaker ranks, but never below every 2nd hit', () => {
    const def = reaver.skills.find((s) => s.id === 'earthshaker')!.trigger!;
    const every = (rank: number) => {
      const when = scaleTrigger(def, rank).when;
      return when.on === 'hit' ? when.every : 0;
    };
    expect(every(5)).toBeLessThan(every(1));
    expect(every(5)).toBeGreaterThanOrEqual(2);
  });
});

describe('skills in combat', () => {
  it('timed skills fire on schedule (Shout every 10 seconds)', () => {
    const shouter = playerBuild({ name: 'Shouter', classId: 'reaver', level: 3, items: [], relics: [], skills: { shout: 1 } });
    const result = simulateFight(shouter, dummy({ maxHp: 5000 }), 1);
    const shoutTimes = result.events.filter((e) => e.kind === 'trigger' && e.label?.startsWith('Shout')).map((e) => e.t);
    expect(shoutTimes.slice(0, 3)).toEqual([10_000, 20_000, 30_000]);
  });

  it('Unbreakable makes stuns fail early in the fight', () => {
    const maul = playerBuild({ name: 'Maul', classId: 'reaver', level: 6, items: ['skullcrusher_maul'], relics: [] });
    const tank = playerBuild({
      name: 'Tank',
      classId: 'reaver',
      level: 9,
      items: ['spiked_kite_shield'],
      relics: [],
      skills: { shield_mastery: 1, retaliate: 1, bulwark: 1, unbreakable: 1 },
    });
    const result = simulateFight(maul, tank, 3);
    const early = result.events.filter((e) => e.t < 10_000);
    expect(early.some((e) => e.kind === 'immune' && e.side === 1 && e.status === 'stun')).toBe(true);
    expect(early.some((e) => e.kind === 'status' && e.status === 'stun' && e.target === 1)).toBe(false);
  });

  it('Brute Force raises attack damage', () => {
    const total = (ranks: number) => {
      const b = playerBuild({ name: 'B', classId: 'reaver', level: 5, items: [], relics: [], skills: ranks ? { brute_force: ranks } : {} });
      const r = simulateFight(b, dummy(), 4);
      return r.summary[0].damageBySource['Attack'] ?? 0;
    };
    expect(total(5)).toBeGreaterThan(total(0) * 1.2);
  });

  it('Burn from a hit is scaled by that hit\'s fire damage', () => {
    const fighter = (fire: number): Build => ({ ...dummy({ minDamage: 0, maxDamage: 0, fireDamage: fire }), name: `Fire ${fire}` });
    const burn = (fire: number) => simulateFight(fighter(fire), dummy(), 6).summary[0].damageBySource['Burn'] ?? 0;
    expect(DOT_FROM_HIT).toBeGreaterThan(0);
    // 5× the fire damage gives about 5× the Burn (a little less, since the fight ends sooner).
    const ratio = burn(10) / burn(2);
    expect(ratio).toBeGreaterThan(4.5);
    expect(ratio).toBeLessThanOrEqual(5.01);
  });
});
