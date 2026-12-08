import { describe, expect, it } from 'vitest';
import { addToBackpack, canDualWield, emptyInventory, equip, slotsForGear } from '../src/inventory.js';
import { generateGear } from '../src/items.js';
import { Rng } from '../src/rng.js';
import { equipItem, newRun, runBuild } from '../src/run.js';
import { simulateFight } from '../src/sim.js';
import { computeStats, emptyStats, offHandSwing } from '../src/stats.js';
import type { Build, Item, Stats } from '../src/types.js';

// Dual wielding (2026-12-06): the bible gives the Reaver and the Shadowblade a second weapon as
// their off-hand. Swings alternate; each uses its own weapon's damage, speed and Enhanced Damage.

const white = (baseId: string, uid: string, seed = 1) => generateGear(new Rng(seed), { itemLevel: 5, rarity: 'common', baseIds: [baseId], uid });

describe('who can hold two weapons', () => {
  it('the Reaver and the Shadowblade, one-handed weapons only', () => {
    const sword = white('short_sword', 's');
    expect(canDualWield(sword, 'reaver')).toBe(true);
    expect(canDualWield(white('katar', 'k'), 'shadowblade')).toBe(true);
    expect(canDualWield(sword, 'templar')).toBe(false);
    expect(canDualWield(white('great_axe', 'g'), 'reaver')).toBe(false);
    expect(slotsForGear(sword, 'reaver')).toEqual(['mainHand', 'offHand']);
    expect(slotsForGear(sword, 'huntress')).toEqual(['mainHand']);
  });

  it('a second weapon fills an empty off-hand; a two-hander takes both hands back', () => {
    const inv = emptyInventory();
    for (const g of [white('short_sword', 'a'), white('hand_axe', 'b'), white('great_axe', 'c')]) addToBackpack(inv, g);
    expect(equip(inv, 'a', 20, undefined, 'reaver').ok).toBe(true);
    expect(equip(inv, 'b', 20, undefined, 'reaver').ok).toBe(true);
    expect(inv.equipped.mainHand?.uid).toBe('a');
    expect(inv.equipped.offHand?.uid).toBe('b');
    expect(equip(inv, 'c', 20, undefined, 'reaver').ok).toBe(true);
    expect(inv.equipped.mainHand?.uid).toBe('c');
    expect(inv.equipped.offHand).toBeUndefined();
  });

  it('other classes replace their weapon instead, and cannot put one in the off-hand', () => {
    const inv = emptyInventory();
    for (const g of [white('short_sword', 'a'), white('hand_axe', 'b')]) addToBackpack(inv, g);
    expect(equip(inv, 'a', 20, undefined, 'templar').ok).toBe(true);
    expect(equip(inv, 'b', 20, undefined, 'templar').ok).toBe(true);
    expect(inv.equipped.mainHand?.uid).toBe('b');
    expect(equip(inv, 'a', 20, 'offHand', 'templar').ok).toBe(false);
  });
});

describe('the off-hand weapon in a run build', () => {
  it('is marked, and its own damage stays out of the main stats', () => {
    const run = newRun(5, 'reaver');
    run.inventory = emptyInventory();
    for (const g of [white('short_sword', 'a'), white('hand_axe', 'b')]) addToBackpack(run.inventory, g);
    equipItem(run, 'a', 'mainHand');
    equipItem(run, 'b', 'offHand');
    const build = runBuild(run);
    const off = build.items.find((i) => i.offHandWeapon);
    expect(off?.baseId).toBe('hand_axe');
    const main = build.items.find((i) => i.slot === 'mainHand' && !i.offHandWeapon)!;
    const stats = computeStats(build);
    const base = computeStats({ ...build, items: build.items.filter((i) => i !== off) });
    expect(stats.minDamage).toBe(base.minDamage);
    expect(offHandSwing(build)?.maxDamage).toBe((off!.stats.maxDamage ?? 0) - (main.stats.maxDamage ?? 0));
  });

  it('a lone weapon in the off-hand is just the weapon', () => {
    const run = newRun(5, 'reaver');
    run.inventory = emptyInventory();
    addToBackpack(run.inventory, white('hand_axe', 'b'));
    equipItem(run, 'b', 'offHand');
    expect(runBuild(run).items.some((i) => i.offHandWeapon)).toBe(false);
  });
});

describe('swings alternate', () => {
  const weapon = (stats: Partial<Stats>, off = false): Item => ({
    id: off ? 'off' : 'main', name: off ? 'Off' : 'Main', slot: 'mainHand', rarity: 'common', levelReq: 0, tags: [], stats, ...(off ? { offHandWeapon: true } : {}),
  });
  const fighter = (items: Item[]): Build => ({ name: 'reaver', classId: 'reaver', level: 10, base: { ...emptyStats(), maxHp: 5000, attackSpeed: 1, critMultiplier: 150 }, items, relics: [] });
  const dummy: Build = { name: 'dummy', classId: 'monster', level: 10, base: { ...emptyStats(), maxHp: 100000, critMultiplier: 150 }, items: [], relics: [] };

  it('each swing deals its own weapon\'s damage, with its own Enhanced Damage', () => {
    const build = fighter([weapon({ minDamage: 10, maxDamage: 10 }), weapon({ minDamage: 30, maxDamage: 30, damageBonus: 50 }, true)]);
    const hits = simulateFight(build, dummy, 3).events.filter((e) => e.kind === 'hit' && e.side === 0).slice(0, 6).map((e) => e.amount);
    expect(hits).toEqual([10, 45, 10, 45, 10, 45]);
  });

  it('each swing waits as long as its own weapon is slow', () => {
    const build = fighter([weapon({ minDamage: 10, maxDamage: 10 }), weapon({ minDamage: 10, maxDamage: 10, attackSpeed: 1 }, true)]);
    const times = simulateFight(build, dummy, 3).events.filter((e) => e.kind === 'attack' && e.side === 0).slice(0, 5).map((e) => e.t);
    const gaps = times.slice(1).map((t, i) => t - times[i]!);
    // After a main swing (1 per second) the off-hand comes in 0.5 s; after an off-hand swing, the main in 1 s.
    expect(gaps[0]).toBeLessThan(gaps[1]!);
    expect(gaps[0]).toBe(gaps[2]);
  });

  it('one weapon fights exactly as before', () => {
    const one = fighter([weapon({ minDamage: 12, maxDamage: 20, damageBonus: 30 })]);
    expect(offHandSwing(one)).toBeUndefined();
    const r = simulateFight(one, dummy, 9);
    expect(r.events.filter((e) => e.kind === 'hit' && e.side === 0).every((e) => (e.amount ?? 0) >= 15.6 - 0.05)).toBe(true);
  });
});
