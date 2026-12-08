// Mechanics added for the Phase 4 classes: range, holy damage, elemental bonus, barriers, curses, drain.
import { describe, expect, it } from 'vitest';
import { HOLY_VS_UNDEAD, simulateFight } from '../src/sim.js';
import { emptyStats } from '../src/stats.js';
import type { Build, Trigger } from '../src/types.js';

function fighter(name: string, base: Partial<Build['base']> = {}, triggers: Trigger[] = [], extra: Partial<Build> = {}): Build {
  return {
    name,
    classId: 'test',
    level: 1,
    base: { ...emptyStats(), maxHp: 1000, attackSpeed: 1, minDamage: 10, maxDamage: 10, critMultiplier: 150, ...base },
    items: triggers.length ? [{ id: 'kit', name: 'Kit', slot: 'skill', rarity: 'common', levelReq: 1, tags: [], stats: {}, triggers }] : [],
    relics: [],
    ...extra,
  };
}

const firstAttack = (r: ReturnType<typeof simulateFight>, side: 0 | 1) => r.events.find((e) => e.kind === 'attack' && e.side === side)?.t;

describe('range', () => {
  it('lets a ranged fighter shoot while a melee enemy closes in', () => {
    const r = simulateFight(fighter('Archer', { distance: 2 }), fighter('Brute'), 1);
    expect(firstAttack(r, 0)).toBe(1000);
    expect(firstAttack(r, 1)).toBe(3000);
  });

  it('gives no head start when both sides fight at range', () => {
    const r = simulateFight(fighter('Archer', { distance: 2 }), fighter('Mage', { distance: 3 }), 1);
    expect(firstAttack(r, 0)).toBe(1000);
    expect(firstAttack(r, 1)).toBe(1000);
  });
});

describe('holy damage', () => {
  const hits = (undead: boolean) => {
    const r = simulateFight(fighter('Templar', { minDamage: 0, maxDamage: 0, holyDamage: 20, fireResist: 0 }), fighter('Foe', { coldResist: 75, armor: 900 }, [], { undead }), 3);
    return r.events.find((e) => e.kind === 'hit' && e.side === 0 && e.damageType === 'holy')?.amount;
  };
  it('ignores armour and resistances, and sears the undead', () => {
    expect(hits(false)).toBe(20);
    expect(hits(true)).toBe(20 * HOLY_VS_UNDEAD);
  });
});

describe('elemental bonus', () => {
  it('raises added fire damage on hits and fire damage from triggers', () => {
    const hitTrigger: Trigger = { when: { on: 'hit', every: 1 }, effect: { do: 'damage', type: 'fire', amount: 10 }, text: 'Bolt' };
    const plain = simulateFight(fighter('Mage', { fireDamage: 10 }, [hitTrigger]), fighter('Foe'), 5);
    const boosted = simulateFight(fighter('Mage', { fireDamage: 10, elementalBonus: 50 }, [hitTrigger]), fighter('Foe'), 5);
    const fire = (r: ReturnType<typeof simulateFight>, label: string) => r.events.find((e) => e.kind === 'hit' && e.label === label)?.amount;
    expect(fire(plain, 'Fire damage')).toBe(10);
    expect(fire(boosted, 'Fire damage')).toBe(15);
    expect(fire(boosted, 'Kit')).toBe(15);
  });
});

describe('barrier', () => {
  it('soaks damage before life does', () => {
    const shield: Trigger = { when: { on: 'fightStart' }, effect: { do: 'barrier', percent: 3 }, text: 'Mana Shield' };
    const r = simulateFight(fighter('Mage', { maxHp: 1000 }, [shield]), fighter('Foe', { minDamage: 20, maxDamage: 20 }), 2);
    expect(r.events.find((e) => e.kind === 'barrier')?.amount).toBe(30);
    const firstHit = r.events.find((e) => e.kind === 'hit' && e.side === 1)!;
    // 30 shield: the first 20-damage hit is soaked completely, so the first wound is the second hit's leftover 10
    expect(firstHit.amount).toBe(10);
    expect(r.events.filter((e) => e.kind === 'absorb').map((e) => e.amount)).toEqual([20, 10]);
  });
});

describe('curses', () => {
  it('lower the enemy stat for a while', () => {
    const curse: Trigger = { when: { on: 'fightStart' }, effect: { do: 'curse', stat: 'armor', amount: 100, seconds: 30 }, text: 'Weaken' };
    const plain = simulateFight(fighter('Caller'), fighter('Foe', { armor: 100 }), 4);
    const cursed = simulateFight(fighter('Caller', {}, [curse]), fighter('Foe', { armor: 100 }), 4);
    const first = (r: ReturnType<typeof simulateFight>) => r.events.find((e) => e.kind === 'hit' && e.side === 0)?.amount;
    expect(first(plain)).toBe(5);
    expect(first(cursed)).toBe(10);
    expect(cursed.events.some((e) => e.kind === 'curse')).toBe(true);
  });
});

describe('drain', () => {
  it('heals the fighter by a share of the damage dealt', () => {
    const drain: Trigger = { when: { on: 'hit', every: 1 }, effect: { do: 'damage', type: 'poison', amount: 40, drain: 50 }, text: 'Life Tap' };
    const r = simulateFight(fighter('Caller', { maxHp: 1000 }, [drain]), fighter('Foe', { minDamage: 50, maxDamage: 50 }), 9);
    const heals = r.events.filter((e) => e.kind === 'heal' && e.side === 0 && e.label === 'Kit');
    expect(heals.length).toBeGreaterThan(0);
    expect(heals[0]!.amount).toBe(20);
  });
});
