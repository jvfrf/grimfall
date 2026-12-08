import { describe, expect, it } from 'vitest';
import { CLASS_RESIST_MAX, classStats } from '../src/content.js';
import { simulateFight } from '../src/sim.js';
import { CAPS, emptyStats } from '../src/stats.js';
import type { Build, Stats } from '../src/types.js';

// Player vs player balance (2026-12-06): every class resists the elements a little more each level,
// and the Reaver's and the Huntress's physical damage ignores part of the target's armor.

function dummy(stats: Partial<Stats>, classId = 'monster'): Build {
  return { name: classId, classId, level: 10, base: { ...emptyStats(), critMultiplier: 150, ...stats }, items: [], relics: [] };
}

describe('class resistance', () => {
  it('grows 1.5% a level, rounded down, to at most 30%', () => {
    expect(classStats('pyromancer', 1).coldResist).toBe(1);
    expect(classStats('pyromancer', 1).fireResist).toBe(11); // her own 10% plus the class's 1%
    expect(classStats('templar', 10).coldResist).toBe(15);
    expect(classStats('reaver', 10).poisonResist).toBe(15);
    expect(classStats('shadowblade', 40).lightningResist).toBe(CLASS_RESIST_MAX);
  });
});

describe('armor pierce', () => {
  it('is the Reaver\'s and the Huntress\'s trait: 5% a level, capped at 50%', () => {
    expect(classStats('reaver', 1).armorPierce).toBe(5);
    expect(classStats('huntress', 6).armorPierce).toBe(30);
    expect(classStats('reaver', 14).armorPierce).toBe(70);
    expect(CAPS.armorPierce).toBe(50);
    expect(classStats('pyromancer', 10).armorPierce).toBe(0);
  });

  it('lets physical hits ignore that share of the target\'s armor', () => {
    const target = dummy({ maxHp: 100000, armor: 100 });
    const hitter = (pierce: number): Build => dummy({ maxHp: 1000, minDamage: 50, maxDamage: 50, attackSpeed: 1, armorPierce: pierce }, 'reaver');
    const dealt = (pierce: number): number => {
      const r = simulateFight(hitter(pierce), target, 7);
      return r.events.filter((e) => e.kind === 'hit' && e.side === 0).slice(0, 5).reduce((t, e) => t + (e.amount ?? 0), 0);
    };
    // 100 armor halves a hit; ignoring half of it leaves 50 armor, so two thirds get through.
    expect(dealt(0) / 5).toBeCloseTo(25, 0);
    expect(dealt(50) / 5).toBeCloseTo(33.3, 0);
    // Capped: 80% acts as 50%.
    expect(dealt(80)).toBeCloseTo(dealt(50), 5);
  });
});

describe('maces', () => {
  it('are one-handed weapons anyone can use that ignore part of the target\'s armor', async () => {
    const { BASES } = await import('../src/items.js');
    const pierce = ['mace', 'morning_star', 'flail'].map((id) => {
      const b = BASES[id]!;
      expect(b.slot).toBe('mainHand');
      expect(b.twoHanded ?? false).toBe(false);
      expect(b.classes ?? []).toEqual([]);
      expect(b.look).toBe('mace');
      return b.stats.armorPierce;
    });
    expect(pierce).toEqual([10, 12, 15]);
  });
});
