import { describe, expect, it } from 'vitest';
import { exampleBuild, monsterBuild, playerBuild } from '../src/content.js';
import { MAX_FIGHT_MS, SUDDEN_DEATH_MS, simulateFight } from '../src/sim.js';
import { emptyStats } from '../src/stats.js';
import type { Build } from '../src/types.js';

/** A plain dummy that hits back weakly and never dies quickly. */
function dummy(overrides: Partial<Build['base']> = {}): Build {
  return {
    name: 'Dummy',
    classId: 'test',
    level: 1,
    base: { ...emptyStats(), maxHp: 500, attackSpeed: 1, minDamage: 1, maxDamage: 1, critMultiplier: 150, ...overrides },
    items: [],
    relics: [],
  };
}

describe('determinism', () => {
  it('returns the identical fight for the same builds and seed', () => {
    const a = exampleBuild('bleed_reaver');
    const b = exampleBuild('thornwall_reaver');
    const first = simulateFight(a, b, 12345);
    const second = simulateFight(a, b, 12345);
    expect(second).toEqual(first);
  });

  it('can play out differently with a different seed', () => {
    const a = exampleBuild('bleed_reaver');
    const b = exampleBuild('pyre_reaver');
    const logs = new Set<string>();
    for (let seed = 1; seed <= 10; seed++) logs.add(JSON.stringify(simulateFight(a, b, seed).events));
    expect(logs.size).toBeGreaterThan(1);
  });
});

describe('fight rules', () => {
  it('always ends, and Sudden Death ends stalemates well before the safety stop', () => {
    const tankA = dummy({ maxHp: 5000, armor: 500 });
    const tankB = dummy({ maxHp: 5000, armor: 500 });
    const result = simulateFight(tankA, tankB, 7);
    expect(result.events.some((e) => e.kind === 'suddenDeath')).toBe(true);
    expect(result.durationMs).toBeGreaterThan(SUDDEN_DEATH_MS);
    expect(result.durationMs).toBeLessThan(MAX_FIGHT_MS);
  });

  it('a starter Reaver beats a Fallen Ghoul most of the time', () => {
    const reaver = exampleBuild('starter_reaver');
    const ghoul = monsterBuild('fallen_ghoul');
    let wins = 0;
    for (let seed = 1; seed <= 200; seed++) if (simulateFight(reaver, ghoul, seed).winner === 0) wins++;
    expect(wins).toBeGreaterThan(160);
  });

  it('thorns damage the attacker on every hit taken', () => {
    const thorny = dummy({ thorns: 5 });
    const result = simulateFight(dummy({ minDamage: 2, maxDamage: 2 }), thorny, 3);
    expect(result.summary[1].damageBySource['Thorns']).toBeGreaterThan(0);
  });
});

describe('triggers', () => {
  it('fires an every-3rd-hit trigger about a third as often as hits land', () => {
    const axe = playerBuild({ name: 'Axe', classId: 'reaver', level: 4, items: ['bloodletter_axe'], relics: [] });
    const result = simulateFight(axe, dummy({ maxHp: 2000 }), 11);
    const hits = result.events.filter((e) => e.kind === 'hit' && e.side === 0 && e.label === 'Attack').length;
    const fired = result.summary[0].triggersFired['Bloodletter Axe'] ?? 0;
    expect(fired).toBe(Math.floor(hits / 3));
  });

  it('on-block triggers fire when the shield blocks', () => {
    const shield = playerBuild({ name: 'Shield', classId: 'reaver', level: 3, items: ['spiked_kite_shield'], relics: [] });
    const result = simulateFight(dummy({ minDamage: 3, maxDamage: 3, attackSpeed: 2 }), shield, 5);
    const blocks = result.events.filter((e) => e.kind === 'block' && e.side === 1).length;
    expect(blocks).toBeGreaterThan(0);
    expect(result.summary[1].triggersFired['Spiked Kite Shield']).toBe(blocks);
  });
});

describe('relics', () => {
  it('Vial of Mending fires once, below 30% HP', () => {
    const reaver = playerBuild({ name: 'R', classId: 'reaver', level: 1, items: [], relics: ['vial_of_mending'] });
    const result = simulateFight(reaver, dummy({ minDamage: 8, maxDamage: 8, maxHp: 5000 }), 9);
    const relicEvents = result.events.filter((e) => e.kind === 'relic' && e.side === 0);
    expect(relicEvents).toHaveLength(1);
    expect(result.summary[0].relicsUsed).toEqual(['Vial of Mending']);
    const heal = result.events.find((e) => e.kind === 'heal' && e.side === 0);
    expect(heal?.amount).toBeGreaterThan(0);
  });

  it('Hex Bone cancels the enemy\'s first trigger, and only the first', () => {
    const axe = playerBuild({ name: 'Axe', classId: 'reaver', level: 4, items: ['bloodletter_axe'], relics: [] });
    const hexed = { ...dummy({ maxHp: 2000 }), relics: [exampleBuild('thornwall_reaver').relics[2]!] };
    const result = simulateFight(axe, hexed, 11);
    expect(result.events.filter((e) => e.kind === 'cancel')).toHaveLength(1);
    expect(result.summary[1].relicsUsed).toEqual(['Hex Bone']);
  });

  it('Frost Ward makes its holder immune to Burn after the first burn', () => {
    const pyre = exampleBuild('pyre_reaver');
    const warded = playerBuild({ name: 'Warded', classId: 'reaver', level: 10, items: ['chain_hauberk'], relics: ['frost_ward'] });
    const result = simulateFight(pyre, warded, 21);
    expect(result.summary[1].relicsUsed).toContain('Frost Ward');
    expect(result.events.some((e) => e.kind === 'immune' && e.side === 1 && e.status === 'burn')).toBe(true);
  });

  it('Purifying Salts clears Bleed at 5 stacks', () => {
    const bleeder = exampleBuild('bleed_reaver');
    const salted = playerBuild({ name: 'Salted', classId: 'reaver', level: 10, items: ['chain_hauberk', 'heavy_belt'], relics: ['purifying_salts'] });
    const result = simulateFight(bleeder, salted, 4);
    expect(result.summary[1].relicsUsed).toContain('Purifying Salts');
  });

  it('Mirror Shard reflects the first stun back to the attacker', () => {
    const maul = playerBuild({ name: 'Maul', classId: 'reaver', level: 6, items: ['skullcrusher_maul'], relics: [] });
    const mirrored = { ...dummy({ maxHp: 2000 }), relics: [exampleBuild('bleed_reaver').relics[2]!] };
    const result = simulateFight(maul, mirrored, 2);
    expect(result.summary[1].relicsUsed).toEqual(['Mirror Shard']);
    expect(result.events.some((e) => e.kind === 'status' && e.status === 'stun' && e.target === 0)).toBe(true);
  });
});

describe('content', () => {
  it('rejects items above the build\'s level', () => {
    expect(() => playerBuild({ name: 'Too low', classId: 'reaver', level: 1, items: ['amulet_of_the_butcher'], relics: [] })).toThrow(/needs level 10/);
  });

  it('every example build loads', () => {
    for (const id of ['starter_reaver', 'bleed_reaver', 'thornwall_reaver', 'pyre_reaver', 'maul_reaver']) {
      expect(() => exampleBuild(id)).not.toThrow();
    }
  });
});
