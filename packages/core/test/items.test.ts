import { describe, expect, it } from 'vitest';
import { AFFIXES, BASES, fromFixed, gearStats, gearToItem, generateGear } from '../src/items.js';
import { ITEMS } from '../src/content.js';
import { Rng } from '../src/rng.js';

describe('item generation', () => {
  it('is deterministic for the same seed', () => {
    const a = generateGear(new Rng(7), { itemLevel: 8, rarity: 'rare', uid: 'a' });
    const b = generateGear(new Rng(7), { itemLevel: 8, rarity: 'rare', uid: 'a' });
    expect(b).toEqual(a);
  });

  it('gives each rarity the right number of affixes', () => {
    const rng = new Rng(11);
    for (let i = 0; i < 200; i++) {
      const common = generateGear(rng, { itemLevel: 10, rarity: 'common', uid: 'c' });
      const magic = generateGear(rng, { itemLevel: 10, rarity: 'magic', uid: 'm' });
      const rare = generateGear(rng, { itemLevel: 10, rarity: 'rare', uid: 'r' });
      if (common.slot === 'charm' || magic.slot === 'charm' || rare.slot === 'charm') continue; // charms: own test
      expect(common.affixes).toHaveLength(0);
      expect(magic.affixes.length).toBeGreaterThanOrEqual(1);
      expect(magic.affixes.length).toBeLessThanOrEqual(2);
      expect(magic.affixes.filter((a) => a.kind === 'prefix').length).toBeLessThanOrEqual(1);
      expect(magic.affixes.filter((a) => a.kind === 'suffix').length).toBeLessThanOrEqual(1);
      expect(rare.affixes.length).toBeLessThanOrEqual(5);
      expect(rare.affixes.filter((a) => a.kind === 'prefix').length).toBeLessThanOrEqual(3);
      expect(new Set(rare.affixes.map((a) => a.id)).size).toBe(rare.affixes.length);
    }
  });

  it('never rolls a base or affix above the item level, and the level requirement covers both', () => {
    const rng = new Rng(3);
    for (let i = 0; i < 300; i++) {
      const itemLevel = 1 + (i % 12);
      const item = generateGear(rng, { itemLevel, rarity: i % 2 ? 'rare' : 'magic', uid: 'x' });
      expect(item.levelReq).toBeLessThanOrEqual(itemLevel);
      expect(item.levelReq).toBeGreaterThanOrEqual(BASES[item.baseId!]!.levelReq);
      for (const affix of item.affixes) {
        const def = AFFIXES.find((a) => a.id === affix.id)!;
        expect(def.levelReq).toBeLessThanOrEqual(item.levelReq);
        expect(def.slots).toContain(item.slot);
      }
    }
  });

  it('rolls stats inside the affix ranges', () => {
    const rng = new Rng(5);
    for (let i = 0; i < 300; i++) {
      const item = generateGear(rng, { itemLevel: 12, rarity: 'rare', uid: 'x' });
      if (item.slot === 'charm') continue; // charms roll scaled-down values: own test
      for (const affix of item.affixes) {
        const def = AFFIXES.find((a) => a.id === affix.id)!;
        for (const [key, value] of Object.entries(affix.stats)) {
          const [min, max] = (def.stats as Record<string, [number, number]>)[key]!;
          expect(value).toBeGreaterThanOrEqual(min);
          expect(value).toBeLessThanOrEqual(max);
        }
      }
    }
  });

  it('a slot can be forced (for the guaranteed starter weapon)', () => {
    const rng = new Rng(9);
    for (let i = 0; i < 50; i++) expect(generateGear(rng, { itemLevel: 1, rarity: 'common', slot: 'mainHand', uid: 'w' }).slot).toBe('mainHand');
  });

  it('uniques come from the fixed designs, and fall back to rare when none fit', () => {
    const unique = generateGear(new Rng(1), { itemLevel: 12, rarity: 'unique', uid: 'u' });
    expect(unique.fixedId && ITEMS[unique.fixedId]?.rarity).toBe('unique');
    const tooLow = generateGear(new Rng(1), { itemLevel: 1, rarity: 'unique', uid: 'u' });
    expect(tooLow.rarity).toBe('rare');
  });

  it('rare and better drop unidentified, and their affixes do nothing until identified', () => {
    const rare = generateGear(new Rng(2), { itemLevel: 10, rarity: 'rare', uid: 'r' });
    expect(rare.identified).toBe(false);
    const hidden = gearStats(rare);
    rare.identified = true;
    const shown = gearStats(rare);
    expect(Object.keys(shown).length).toBeGreaterThanOrEqual(Object.keys(hidden).length);
    expect(gearToItem({ ...rare, identified: false }).triggers).toEqual([]);
  });

  it('Empower adds +1 to each of the item\'s stats per rank', () => {
    const butcher = fromFixed(ITEMS.amulet_of_the_butcher!, 'b');
    butcher.identified = true;
    const before = gearStats(butcher);
    butcher.empower = 2;
    const after = gearStats(butcher);
    expect(after.lifeSteal).toBe((before.lifeSteal ?? 0) + 2);
    expect(after.bleedChance).toBe((before.bleedChance ?? 0) + 2);
  });
});

describe('charms', () => {
  it('are always magic, take one square whatever their kind, and roll smaller values when smaller', () => {
    const rng = new Rng(21);
    const smallLife: number[] = [];
    const grandLife: number[] = [];
    for (let i = 0; i < 400; i++) {
      const charm = generateGear(rng, { itemLevel: 12, rarity: 'rare', slot: 'charm', uid: 'c' });
      expect(charm.rarity).toBe('magic');
      expect(charm.size).toEqual([1, 1]);
      const life = charm.affixes.find((a) => a.id === 'vital')?.stats.maxHp;
      if (life !== undefined) (charm.baseId === 'small_charm' ? smallLife : charm.baseId === 'grand_charm' ? grandLife : []).push(life);
    }
    const avg = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;
    expect(smallLife.length).toBeGreaterThan(0);
    expect(grandLife.length).toBeGreaterThan(0);
    expect(avg(smallLife)).toBeLessThan(avg(grandLife));
  });
});
