import { describe, expect, it } from 'vitest';
import { MONSTERS, MONSTER_LEVEL_SCALING, MONSTER_POWER, MONSTER_POWER_FROM, encounter, exampleBuild, monsterBuild, monsterTraits, playerBuild } from '../src/content.js';
import { simulateFight } from '../src/sim.js';
import { emptyStats } from '../src/stats.js';
import type { Build } from '../src/types.js';

function mob(name: string, overrides: Partial<Build['base']> = {}): Build {
  return {
    name,
    classId: 'test',
    level: 1,
    base: { ...emptyStats(), maxHp: 100, attackSpeed: 1, minDamage: 1, maxDamage: 1, critMultiplier: 150, ...overrides },
    items: [],
    relics: [],
  };
}

describe('packs', () => {
  it('a pack is one side with several units, and its summary adds them up', () => {
    const pack = encounter('runt_pack');
    const result = simulateFight(exampleBuild('starter_reaver'), pack, 1);
    expect(result.summary[1].units).toBe(3);
    expect(result.summary[1].name).toBe('Fallen Runt ×3');
    expect(result.summary[1].maxHp).toBe(3 * 70);
    expect(result.events[0]?.unitHp[1]).toHaveLength(3);
  });

  it('the player hits the front unit until it dies, then moves to the next', () => {
    const result = simulateFight(exampleBuild('starter_reaver'), encounter('runt_pack'), 2);
    const playerAttacks = result.events.filter((e) => e.kind === 'attack' && e.side === 0).map((e) => e.targetUnit);
    const firstDeath = result.events.find((e) => e.kind === 'death' && e.side === 1);
    const before = result.events.filter((e) => e.kind === 'attack' && e.side === 0 && e.t < (firstDeath?.t ?? 0));
    expect(before.every((e) => e.targetUnit === 0)).toBe(true);
    expect(playerAttacks).toContain(1);
  });

  it('every unit in a pack attacks', () => {
    const result = simulateFight(exampleBuild('starter_reaver'), encounter('rat_swarm'), 3);
    const attackers = new Set(result.events.filter((e) => e.kind === 'attack' && e.side === 1).map((e) => e.unit));
    expect(attackers.size).toBe(4);
  });

  it('the fight ends only when the whole pack is dead', () => {
    const result = simulateFight(exampleBuild('bleed_reaver'), encounter('runt_pack'), 4);
    expect(result.winner).toBe(0);
    expect(result.events.filter((e) => e.kind === 'death' && e.side === 1)).toHaveLength(3);
  });

  it('cleave splashes damage onto the other enemies', () => {
    const axe = playerBuild({ name: 'Axe', classId: 'reaver', level: 3, items: ['cleaving_greataxe'], relics: [] });
    const result = simulateFight(axe, [mob('A', { maxHp: 500 }), mob('B', { maxHp: 500 })], 5);
    const cleaveHits = result.events.filter((e) => e.kind === 'hit' && e.label === 'Cleave');
    expect(cleaveHits.length).toBeGreaterThan(0);
    expect(cleaveHits.every((e) => e.targetUnit === 1)).toBe(true);
  });

  it('area skills hit every enemy (Whirling Blades)', () => {
    const spinner = playerBuild({ name: 'Spinner', classId: 'reaver', level: 6, items: [], relics: [], skills: { frenzy: 1, whirling_blades: 1 } });
    const result = simulateFight(spinner, [mob('A', { maxHp: 800 }), mob('B', { maxHp: 800 }), mob('C', { maxHp: 800 })], 6);
    const firstSpin = result.events.find((e) => e.kind === 'hit' && e.label === 'Whirling Blades');
    const sameMoment = result.events.filter((e) => e.kind === 'hit' && e.label === 'Whirling Blades' && e.t === firstSpin?.t);
    expect(new Set(sameMoment.map((e) => e.targetUnit))).toEqual(new Set([0, 1, 2]));
  });

  it('a pack can be any mix of monsters', () => {
    const result = simulateFight(exampleBuild('starter_reaver'), [monsterBuild('fallen_runt'), monsterBuild('plague_rat')], 7);
    expect(result.summary[1].name).toBe('Fallen Runt + Plague Rat');
  });
});

describe('boss phases', () => {
  it('the Bonelord summons 2 Skeleton Guards at 50% HP', () => {
    const result = simulateFight(exampleBuild('midway_reaver'), monsterBuild('the_bonelord'), 8);
    const summons = result.events.filter((e) => e.kind === 'summon');
    expect(summons).toHaveLength(2);
    expect(summons.every((e) => e.label === 'Skeleton Guard')).toBe(true);
    const bossHpAtSummon = summons[0]?.unitHp[1][0] ?? 0;
    expect(bossHpAtSummon).toBeLessThan(730 * 0.5);
    expect(result.summary[1].units).toBe(3);
  });

  it('summoned guards fight: they attack after appearing', () => {
    const result = simulateFight(exampleBuild('midway_reaver'), monsterBuild('the_bonelord'), 8);
    expect(result.events.some((e) => e.kind === 'attack' && e.side === 1 && (e.unit ?? 0) > 0)).toBe(true);
  });

  it('the Gravewarden has two phases and enrages after 45 seconds', () => {
    // A tank that survives long enough to see the enrage.
    const tank = mob('Tank', { maxHp: 60_000, armor: 300, minDamage: 30, maxDamage: 30, attackSpeed: 1 });
    const result = simulateFight(tank, monsterBuild('gravewarden'), 9);
    const labels = result.events.filter((e) => e.kind === 'trigger' && e.side === 1).map((e) => e.label ?? '');
    expect(labels.some((l) => l.includes('summon 2 Skeleton Guards'))).toBe(true);
    expect(labels.some((l) => l.includes('+0.5 attacks per second'))).toBe(true);
    const enrages = result.events.filter((e) => e.kind === 'trigger' && e.label?.includes('Enraged'));
    expect(enrages.length).toBeGreaterThan(0);
    expect(enrages[0]?.t).toBe(48_000);
  });

  it('boss traits are available for the preview', () => {
    expect(monsterTraits('the_bonelord').length).toBeGreaterThan(0);
    expect(monsterTraits('fallen_ghoul')).toEqual([]);
  });

});

describe('monster power', () => {
  const levelFactor = (def: { level: number }, at: number): number => (1 + MONSTER_LEVEL_SCALING * (at - 1)) / (1 + MONSTER_LEVEL_SCALING * (def.level - 1));

  it(`ordinary monsters get ×${MONSTER_POWER} life from level ${MONSTER_POWER_FROM}, not before`, () => {
    const def = MONSTERS.fallen_ghoul!;
    const hp = def.stats.maxHp ?? 0;
    expect(monsterBuild('fallen_ghoul', [], MONSTER_POWER_FROM).base.maxHp).toBeCloseTo(hp * levelFactor(def, MONSTER_POWER_FROM) * MONSTER_POWER, 0);
    expect(monsterBuild('fallen_ghoul', [], MONSTER_POWER_FROM - 1).base.maxHp).toBeCloseTo(hp * levelFactor(def, MONSTER_POWER_FROM - 1), 0);
  });

  it('bosses and the elite are left as tuned', () => {
    const boss = MONSTERS.the_bonelord!;
    expect(monsterBuild('the_bonelord', [], 9).base.maxHp).toBeCloseTo((boss.stats.maxHp ?? 0) * levelFactor(boss, 9), 0);
    expect(monsterBuild('gravewarden').base.maxHp).toBe(MONSTERS.gravewarden!.stats.maxHp);
  });
});
