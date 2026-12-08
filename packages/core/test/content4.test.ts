import { describe, expect, it } from 'vitest';
import { CLASSES, ITEMS, RELICS, SETS, SKILL_TREES, fixedItem, playerBuild, setBonusItems, skillBonuses } from '../src/content.js';
import { addToBackpack, emptyInventory, equip } from '../src/inventory.js';
import { AFFIXES, BASES, RUNES, RUNEWORDS, fixedFitsClass, fromFixed, gearToItem, generateGear, socketCategory } from '../src/items.js';
import { Rng } from '../src/rng.js';
import { simulateFight } from '../src/sim.js';
import { computeStats, emptyStats } from '../src/stats.js';
import type { Build, Item, Stats } from '../src/types.js';

/** A plain fighter: no class, no skills, just stats and items. */
function fighter(stats: Partial<Stats>, items: Item[] = []): Build {
  return { name: 'Test', classId: 'test', level: 10, items, relics: [], base: { ...emptyStats(), maxHp: 500, attackSpeed: 1, minDamage: 10, maxDamage: 10, critMultiplier: 150, ...stats } };
}
const item = (over: Partial<Item>): Item => ({ id: 'x', name: 'X', slot: 'ring', rarity: 'unique', levelReq: 1, tags: [], stats: {}, ...over });

describe('content targets (bible: launch content)', () => {
  const fixed = Object.values(ITEMS);
  it('has about 70 bases, 90 affixes (a third with triggers), 60 uniques, 12 sets, 30 Corrupted, 25 runes, 30 runewords, 30 relics', () => {
    expect(Object.keys(BASES).length).toBeGreaterThanOrEqual(70);
    expect(AFFIXES.length).toBeGreaterThanOrEqual(90);
    expect(AFFIXES.filter((a) => a.trigger).length).toBeGreaterThanOrEqual(30);
    expect(fixed.filter((i) => i.rarity === 'unique').length).toBeGreaterThanOrEqual(60);
    expect(Object.keys(SETS).length).toBe(12);
    expect(fixed.filter((i) => i.rarity === 'corrupted').length).toBeGreaterThanOrEqual(30);
    expect(Object.keys(RUNES).length).toBeGreaterThanOrEqual(25);
    expect(Object.keys(RUNEWORDS).length).toBeGreaterThanOrEqual(30);
    expect(Object.keys(RELICS).length).toBeGreaterThanOrEqual(30);
  });

  it('about 6 uniques per class and 2 sets per class', () => {
    for (const classId of Object.keys(CLASSES)) {
      const own = fixed.filter((i) => i.rarity === 'unique' && fixedFitsClass(i, classId) && !fixedFitsClass(i, 'nobody'));
      expect(own.length, classId).toBeGreaterThanOrEqual(6);
      expect(Object.values(SETS).filter((s) => s.classId === classId), classId).toHaveLength(2);
    }
  });

  it('every fixed design sits on a real base of its slot, at or above the base level', () => {
    for (const i of fixed) {
      if (!i.base) continue;
      const base = BASES[i.base];
      expect(base, `${i.id}: base ${i.base}`).toBeDefined();
      expect(base!.slot, i.id).toBe(i.slot);
      expect(i.levelReq, i.id).toBeGreaterThanOrEqual(base!.levelReq);
    }
  });

  it('every set lists its pieces, each piece names its set, and a set has 3 or 4 pieces with bonuses at 2+', () => {
    for (const set of Object.values(SETS)) {
      expect(set.pieces.length, set.id).toBeGreaterThanOrEqual(3);
      expect(set.pieces.length, set.id).toBeLessThanOrEqual(4);
      for (const id of set.pieces) expect(ITEMS[id]?.set, `${set.id}: ${id}`).toBe(set.id);
      expect(Math.min(...set.bonuses.map((b) => b.pieces))).toBe(2);
      expect(Math.max(...set.bonuses.map((b) => b.pieces))).toBe(set.pieces.length);
    }
    for (const i of fixed.filter((x) => x.rarity === 'set')) expect(SETS[i.set!]?.pieces, i.id).toContain(i.id);
  });

  it('skill bonuses name real trees of the class (or all)', () => {
    const trees = new Set(Object.values(SKILL_TREES).flatMap((t) => t.trees.map((tr) => tr.id)));
    const plus = [...fixed.map((i) => i.plusSkills ?? {}), ...Object.values(SETS).flatMap((s) => s.bonuses.map((b) => b.plusSkills ?? {}))];
    for (const p of plus) for (const tree of Object.keys(p)) expect(tree === 'all' || trees.has(tree), tree).toBe(true);
  });

  it('every Corrupted item carries a drawback', () => {
    for (const i of fixed.filter((x) => x.rarity === 'corrupted')) {
      const bad = Object.entries(i.stats).some(([k, v]) => (k === 'damageTaken' ? v > 0 : v < 0)) || (i.rules ?? []).some((r) => r.startsWith('no'));
      expect(bad, i.id).toBe(true);
    }
  });

  it('runewords use real runes and fit a base with enough sockets', () => {
    for (const w of Object.values(RUNEWORDS)) {
      for (const r of w.runes) expect(RUNES[r], `${w.id}: ${r}`).toBeDefined();
      const fits = Object.values(BASES).some((b) => socketCategory(b.slot) === w.category && b.maxSockets >= w.runes.length);
      expect(fits, w.id).toBe(true);
    }
  });

  it('every rune appears in at least one runeword', () => {
    const used = new Set(Object.values(RUNEWORDS).flatMap((w) => w.runes));
    for (const id of Object.keys(RUNES)) expect(used.has(id), id).toBe(true);
  });
});

describe('rules that items bend', () => {
  it('no healing: life steal and heals do nothing', () => {
    const vamp = fighter({ lifeSteal: 50 });
    const cursed = fighter({ lifeSteal: 50 }, [item({ rules: ['noHealing'] })]);
    const foe = fighter({ minDamage: 15, maxDamage: 15 });
    const healed = (b: Build) => simulateFight(b, foe, 3).events.filter((e) => e.kind === 'heal' && e.side === 0).length;
    expect(healed(vamp)).toBeGreaterThan(0);
    expect(healed(cursed)).toBe(0);
  });

  it('no block and no dodge', () => {
    const wall = fighter({ blockChance: 50, dodgeChance: 40 }, [item({ rules: ['noBlock', 'noDodge'] })]);
    const events = simulateFight(fighter({}), wall, 5).events;
    expect(events.some((e) => e.kind === 'block' || e.kind === 'dodge')).toBe(false);
  });

  it('no crit: attacks never crit', () => {
    const b = fighter({ critChance: 90 }, [item({ rules: ['noCrit'] })]);
    expect(simulateFight(b, fighter({}), 2).events.some((e) => e.side === 0 && e.crit)).toBe(false);
  });

  it('conversion: attacks land as the element and bring its status', () => {
    const b = fighter({}, [item({ rules: ['convertFire'] })]);
    const events = simulateFight(b, fighter({}), 4).events;
    const attacks = events.filter((e) => e.kind === 'hit' && e.side === 0 && e.label === 'Attack');
    expect(attacks.length).toBeGreaterThan(0);
    expect(attacks.every((e) => e.damageType === 'fire')).toBe(true);
    expect(events.some((e) => e.kind === 'status' && e.side === 0 && e.status === 'burn')).toBe(true);
  });

  it('ignore armor: hits land in full through armor', () => {
    const tank = fighter({ armor: 300 });
    const hit = (b: Build) => simulateFight(b, tank, 1).events.find((e) => e.kind === 'hit' && e.side === 0 && e.label === 'Attack')!.amount!;
    expect(hit(fighter({}, [item({ rules: ['ignoreArmor'] })]))).toBeCloseTo(10, 0);
    expect(hit(fighter({}))).toBeLessThan(5);
  });
});

describe('new stats', () => {
  it('life bonus raises max life by a percentage', () => {
    expect(computeStats(fighter({ maxHp: 400, lifeBonus: 25 })).maxHp).toBe(500);
    expect(computeStats(fighter({ maxHp: 400 })).maxHp).toBe(400);
  });

  it('damage taken scales every hit, and is cut by at most 40%', () => {
    const hitOn = (stats: Partial<Stats>) => simulateFight(fighter({}), fighter(stats), 1).events.find((e) => e.kind === 'hit' && e.side === 0)!.amount!;
    expect(hitOn({ damageTaken: 50 })).toBeCloseTo(15, 0);
    expect(hitOn({ damageTaken: -90 })).toBeCloseTo(6, 0);
  });

  it('negative life regeneration drains life each second; positive heals', () => {
    const idle = { minDamage: 0, maxDamage: 0, attackSpeed: 0.2 };
    const drained = simulateFight(fighter({ ...idle, lifeRegen: -2 }), fighter(idle), 1);
    const drains = drained.events.filter((e) => e.label === 'Life drain' && e.target === 0);
    expect(drains.length).toBeGreaterThan(10);
    expect(drains[0]!.amount).toBeCloseTo(10, 0);
    const regen = simulateFight(fighter({ lifeRegen: 1 }), fighter({ minDamage: 20, maxDamage: 20 }), 1);
    expect(regen.events.some((e) => e.label === 'Regeneration' && e.side === 0)).toBe(true);
  });
});

describe('sets and skill bonuses', () => {
  const set = SETS.bloodmoon_raiment!;
  const pieces = set.pieces.map((id) => ITEMS[id]!);

  it('bonuses switch on at 2 and 3 worn pieces', () => {
    expect(setBonusItems(pieces.slice(0, 1))).toHaveLength(0);
    expect(setBonusItems(pieces.slice(0, 2)).map((i) => i.name)).toEqual(['Bloodmoon Raiment (2 pieces)']);
    expect(setBonusItems(pieces)).toHaveLength(2);
    // The same piece twice counts once.
    expect(setBonusItems([pieces[0]!, pieces[0]!])).toHaveLength(0);
  });

  it('a full set raises its tree by its bonus, for learned skills only', () => {
    const level = 5;
    const skills = { [SKILL_TREES.reaver!.skills.find((s) => s.tree === 'bloodlust' && s.levelReq === 1)!.id]: 1 };
    const plain = playerBuild({ name: 'R', classId: 'reaver', level, items: [], relics: [], skills });
    const worn = playerBuild({ name: 'R', classId: 'reaver', level, items: set.pieces, relics: [], skills });
    expect(skillBonuses(worn.items)).toMatchObject({ bloodlust: 1 });
    const id = Object.keys(skills)[0]!;
    const rankOf = (b: Build) => b.items.find((i) => i.id === `skill_${id}`)!;
    expect(JSON.stringify(rankOf(worn))).not.toBe(JSON.stringify(rankOf(plain)));
  });

  it('pieces are made on their base: base damage or armor, size and look', () => {
    const g = fromFixed(ITEMS.legion_plate!, 'u1');
    expect(g.baseId).toBe('plate_mail');
    expect(g.size).toEqual(BASES.plate_mail!.size);
    expect(g.baseStats.armor).toBe(BASES.plate_mail!.stats.armor);
    expect(fixedItem('legion_plate')!.stats.armor).toBe(BASES.plate_mail!.stats.armor! + ITEMS.legion_plate!.stats.armor!);
  });

  it('class designs drop only for their class', () => {
    for (let i = 0; i < 200; i++) {
      const g = generateGear(new Rng(i), { itemLevel: 12, rarity: 'set', classId: 'pyromancer', uid: `s${i}` });
      if (g.rarity === 'set') expect(SETS[ITEMS[g.fixedId!]!.set!]!.classId).toBe('pyromancer');
      const u = generateGear(new Rng(i + 999), { itemLevel: 12, rarity: 'unique', classId: 'pyromancer', uid: `u${i}` });
      if (u.rarity === 'unique') expect(fixedFitsClass(ITEMS[u.fixedId!]!, 'pyromancer'), u.name).toBe(true);
    }
  });

  it("a fixed design's rules and skill bonuses work once identified", () => {
    const g = fromFixed(ITEMS.the_ashen_cleaver!, 'u2');
    expect(gearToItem(g).rules).toBeUndefined();
    g.identified = true;
    expect(gearToItem(g).rules).toEqual(['convertFire']);
  });
});

describe('quivers', () => {
  it('a quiver fits beside a bow; a shield does not', () => {
    const inv = emptyInventory();
    const bow = fromFixed(ITEMS.heartseeker!, 'bow');
    const quiver = generateGear(new Rng(1), { itemLevel: 5, rarity: 'magic', baseIds: ['quiver'], classId: 'huntress', uid: 'q' });
    const shield = generateGear(new Rng(2), { itemLevel: 5, rarity: 'magic', slot: 'offHand', baseIds: ['buckler'], uid: 'sh' });
    for (const g of [bow, quiver, shield]) addToBackpack(inv, g);
    expect(equip(inv, 'bow', 20).ok).toBe(true);
    expect(equip(inv, 'q', 20).ok).toBe(true);
    expect(inv.equipped.mainHand?.uid).toBe('bow');
    expect(inv.equipped.offHand?.uid).toBe('q');
    expect(equip(inv, 'sh', 20).ok).toBe(true);
    expect(inv.equipped.mainHand).toBeUndefined();
  });
});
