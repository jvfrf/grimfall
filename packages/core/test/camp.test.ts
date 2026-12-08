import { describe, expect, it } from 'vitest';
import { MAX_AFFIXES, MAX_SOCKETS, absorb, applyScroll, scrollPreview, socketRoom, buy, buyBack, buyPrice, gamble, gamblePrice, gambleRune, gambleRunePool, gambleRunePrice, identify, identifyPrice, merchant, sell, sellPrice } from '../src/camp.js';
import { addToBackpack, equip } from '../src/inventory.js';
import { AFFIXES, RUNES, SOCKET_CHANCE, gearToItem, empowerChance, gearStats, generateGear, makeScroll, scrollFamilyFor, type GearInstance, type ScrollFamily } from '../src/items.js';
import { Rng } from '../src/rng.js';
import { fightRound, loadRun, newRun, openChest, saveRun, type RunState } from '../src/run.js';
import type { Slot } from '../src/types.js';

function campRun(gold = 500): RunState {
  const run = newRun(1, 'reaver');
  openChest(run, 0);
  run.gold = gold;
  return run;
}

function give(run: RunState, slot: Slot, opts: Partial<GearInstance> = {}, rarity: 'common' | 'magic' | 'rare' = 'magic'): GearInstance {
  const gear = { ...generateGear(new Rng(run.nextUid), { itemLevel: 5, rarity, slot, uid: `g${run.nextUid++}` }), ...opts };
  addToBackpack(run.inventory, gear);
  return gear;
}

/** Gives a sacrifice's affixes ids no target has, so Absorb adds one rather than growing a shared one. */
function solo(gear: GearInstance): GearInstance {
  gear.affixes = gear.affixes.map((a, i) => ({ ...a, id: `solo_${gear.uid}_${i}` }));
  return gear;
}

describe('merchant', () => {
  it('has gear, relics and a rune, and the same stock all round long', () => {
    const run = campRun();
    const stock = merchant(run).stock;
    expect(stock.filter((l) => l.kind === 'gear')).toHaveLength(4);
    expect(stock.filter((l) => l.kind === 'relic')).toHaveLength(2);
    expect(stock.some((l) => l.kind === 'rune')).toBe(true);
    expect(merchant(run).stock).toBe(stock);
  });

  it('refreshes its stock every round', () => {
    const run = campRun();
    const first = merchant(run).stock.map((l) => l.uid);
    fightRound(run);
    openChest(run, 0);
    expect(merchant(run).stock.map((l) => l.uid)).not.toEqual(first);
  });

  it('buying costs 3× what selling pays', () => {
    const run = campRun();
    const item = merchant(run).stock[0]!;
    expect(buyPrice(item)).toBe(sellPrice(item) * 3);
    const gold = run.gold;
    expect(buy(run, item.uid).ok).toBe(true);
    expect(run.gold).toBe(gold - buyPrice(item));
    expect(run.inventory.backpack.some((p) => p.loot.uid === item.uid)).toBe(true);
  });

  it('refuses a purchase you can\'t afford', () => {
    const run = campRun(0);
    expect(buy(run, merchant(run).stock[0]!.uid).ok).toBe(false);
  });

  it('sold items can be bought back at the price you got, until the next fight', () => {
    const run = campRun(0);
    const ring = give(run, 'ring');
    expect(sell(run, ring.uid).ok).toBe(true);
    expect(run.gold).toBe(ring.value);
    expect(buyBack(run, ring.uid).ok).toBe(true);
    expect(run.gold).toBe(0);
    sell(run, ring.uid);
    fightRound(run);
    expect(merchant(run).buyback).toEqual([]);
  });

  it('only sells from the backpack, not worn gear', () => {
    const run = campRun();
    expect(sell(run, run.inventory.equipped.mainHand!.uid).ok).toBe(false);
  });
});

describe('gambler', () => {
  it('sells unknown runes, up to two levels above the player', () => {
    const run = campRun();
    run.gold = 10_000;
    const seen = new Set<string>();
    for (let i = 0; i < 30; i++) {
      const gold = run.gold;
      const result = gambleRune(run);
      expect(result.ok).toBe(true);
      expect(run.gold).toBe(gold - gambleRunePrice(run.level));
      seen.add(result.loot!.runeId);
      run.inventory.backpack = run.inventory.backpack.filter((p) => p.loot.kind !== 'rune');
    }
    expect(seen.size).toBeGreaterThan(1);
    for (const id of seen) expect(gambleRunePool(run.level)).toContain(id);
    expect(gambleRunePool(1).every((id) => id !== 'morv')).toBe(true);
  });

  it('sells an unknown item of the chosen type for a level-based price', () => {
    const run = campRun();
    const gold = run.gold;
    const result = gamble(run, 'helm');
    expect(result.ok).toBe(true);
    expect(result.loot?.slot).toBe('helm');
    expect(run.gold).toBe(gold - gamblePrice(run.level));
  });

  it('is usually magic but sometimes better', () => {
    const run = campRun(100_000);
    const rarities: Record<string, number> = {};
    for (let i = 0; i < 300; i++) {
      const result = gamble(run, 'ring');
      if (result.loot) rarities[result.loot.rarity] = (rarities[result.loot.rarity] ?? 0) + 1;
      run.inventory.backpack = []; // keep room
    }
    expect(rarities.magic ?? 0).toBeGreaterThan(150);
    expect((rarities.rare ?? 0) + (rarities.unique ?? 0) + (rarities.corrupted ?? 0)).toBeGreaterThan(20);
  });

  it('takes no gold when the item would not fit', () => {
    const run = campRun();
    while (addToBackpack(run.inventory, generateGear(new Rng(run.nextUid), { itemLevel: 1, rarity: 'common', slot: 'ring', uid: `f${run.nextUid++}` })));
    const gold = run.gold;
    expect(gamble(run, 'armor').ok).toBe(false);
    expect(run.gold).toBe(gold);
  });
});

describe('the Seer', () => {
  it('identifies for gold, which turns on the affixes', () => {
    const run = campRun();
    const rare = give(run, 'ring', {}, 'rare');
    expect(rare.identified).toBe(false);
    const gold = run.gold;
    expect(identify(run, rare.uid).ok).toBe(true);
    expect(rare.identified).toBe(true);
    expect(run.gold).toBe(gold - identifyPrice(rare));
    expect(identify(run, rare.uid).ok).toBe(false);
  });

  it('Absorb moves one random affix from a backpack item onto the target', () => {
    const run = campRun();
    const ring = solo(give(run, 'amulet', {}, 'rare'));
    const amulet = give(run, 'amulet', {}, 'magic');
    equip(run.inventory, amulet.uid, 12);
    const count = amulet.affixes.length;
    const result = absorb(run, ring.uid, amulet.uid);
    expect(result.ok).toBe(true);
    expect(run.inventory.backpack.some((p) => p.loot.uid === ring.uid)).toBe(false);
    expect(amulet.affixes).toHaveLength(count + 1);
    expect(ring.affixes.map((a) => a.id)).toContain(result.gained?.id);
  });

  it('Absorb works blind from an unidentified sacrifice, but not into an unidentified target or from an item with no affixes', () => {
    const run = campRun();
    const hidden = give(run, 'amulet', {}, 'rare');
    const plain = give(run, 'amulet', { sockets: 0 }, 'common');
    const target = give(run, 'amulet');
    const hiddenTarget = give(run, 'amulet', {}, 'rare');
    expect(hidden.identified).toBe(false);
    expect(absorb(run, plain.uid, target.uid).ok).toBe(false);
    expect(absorb(run, target.uid, hiddenTarget.uid).ok).toBe(false);
    expect(absorb(run, hidden.uid, target.uid).ok).toBe(true);
  });

  it('a white item that absorbs an affix becomes magic, and a magic one with three becomes rare', () => {
    const run = campRun();
    const white = give(run, 'helm', {}, 'common');
    const source = give(run, 'helm', {}, 'magic');
    expect(absorb(run, source.uid, white.uid).ok).toBe(true);
    expect(white.rarity).toBe('magic');
    const magic = give(run, 'gloves', {}, 'magic');
    while (magic.affixes.length < 2) magic.affixes.push({ ...structuredClone(magic.affixes[0]!), id: 'second' });
    const another = solo(give(run, 'gloves', {}, 'magic'));
    expect(absorb(run, another.uid, magic.uid).ok).toBe(true);
    expect(magic.rarity).toBe('rare');
  });
});

describe('Absorb joins only items of the same kind', () => {
  it('a helm into a helm, any weapon into any weapon; a ring into an amulet is refused', () => {
    const run = campRun();
    const helm = give(run, 'helm', { identified: true }, 'magic');
    const ring = give(run, 'ring', {}, 'magic');
    const refused = absorb(run, ring.uid, helm.uid);
    expect(refused).toMatchObject({ ok: false, reason: 'Only a helm can be absorbed into a helm' });
    expect(run.inventory.backpack.some((p) => p.loot.uid === ring.uid)).toBe(true);
    expect(absorb(run, give(run, 'helm', {}, 'magic').uid, helm.uid).ok).toBe(true);
    const axe = give(run, 'mainHand', { baseId: 'war_axe', identified: true }, 'magic');
    expect(absorb(run, give(run, 'mainHand', { baseId: 'dagger' }, 'magic').uid, axe.uid).ok).toBe(true);
    const amulet = give(run, 'amulet', { identified: true }, 'magic');
    expect(absorb(run, give(run, 'ring', {}, 'magic').uid, amulet.uid)).toMatchObject({ ok: false, reason: 'Only an amulet can be absorbed into an amulet' });
  });
});

describe('Absorb carries sockets over', () => {
  it('a white socketed sacrifice gives its sockets, and a white target stays white for runewords', () => {
    const run = campRun();
    const target = give(run, 'mainHand', { baseId: 'great_axe', sockets: 1, runes: [], affixes: [], identified: true }, 'common');
    const sacrifice = give(run, 'mainHand', { baseId: 'war_axe', sockets: 2, runes: [], affixes: [] }, 'common');
    const result = absorb(run, sacrifice.uid, target.uid);
    expect(result.ok).toBe(true);
    expect(result.socketsGained).toBe(2);
    expect(result.gained).toBeUndefined();
    expect(target.sockets).toBe(3);
    expect(target.rarity).toBe('common');
  });

  it(`moves every socket whatever the target's base, up to ${MAX_SOCKETS}; filled sockets move first, runes and all`, () => {
    const run = campRun();
    // a dagger's base holds 1 socket, but Absorb isn't bound by that
    const dagger = give(run, 'mainHand', { baseId: 'dagger', sockets: 1, runes: [], affixes: [], identified: true }, 'common');
    const axe = give(run, 'mainHand', { baseId: 'war_axe', sockets: 3, runes: ['vor', 'keth'], affixes: [] }, 'common');
    expect(socketRoom(dagger)).toBe(MAX_SOCKETS - 1);
    const result = absorb(run, axe.uid, dagger.uid);
    expect(result).toMatchObject({ ok: true, socketsGained: 3, runesMoved: ['vor', 'keth'], runesLost: [] });
    expect(dagger.sockets).toBe(4);
    // past the cap, the extra sockets and the runes in them are lost
    const helm = give(run, 'helm', { baseId: 'cap', sockets: 5, runes: [], affixes: [], identified: true }, 'common');
    const plate = give(run, 'helm', { baseId: 'great_helm', sockets: 3, runes: ['vor', 'keth'], affixes: [] }, 'common');
    const capped = absorb(run, plate.uid, helm.uid);
    expect(capped).toMatchObject({ socketsGained: 1, runesMoved: ['vor'], runesLost: ['keth'] });
    expect(helm.sockets).toBe(MAX_SOCKETS);
    // uniques take sockets too
    const unique = give(run, 'mainHand', { baseId: undefined, rarity: 'unique', sockets: 0, runes: [], identified: true });
    expect(socketRoom(unique)).toBe(MAX_SOCKETS);
    // gloves, boots, belts and jewellery hold none
    expect(socketRoom(give(run, 'gloves'))).toBe(0);
  });

  it("the runes' stats count on the new item", () => {
    const run = campRun();
    const target = give(run, 'mainHand', { baseId: 'great_axe', sockets: 0, runes: [], affixes: [], identified: true }, 'common');
    const before = gearStats(target).fireDamage ?? 0;
    const sacrifice = give(run, 'mainHand', { baseId: 'war_axe', sockets: 2, runes: ['ash'], affixes: [] }, 'common');
    expect(absorb(run, sacrifice.uid, target.uid).ok).toBe(true);
    expect(target.runes).toEqual(['ash']);
    expect(gearStats(target).fireDamage).toBe(before + (RUNES.ash!.weapon.fireDamage ?? 0));
  });

  it('runes that arrive can complete a runeword, which goes into the Codex', () => {
    const run = campRun();
    const target = give(run, 'mainHand', { baseId: 'war_axe', sockets: 1, runes: ['ash'], affixes: [], identified: true, levelReq: 1 }, 'common');
    const sacrifice = give(run, 'mainHand', { baseId: 'short_sword', sockets: 1, runes: ['vor'], affixes: [] }, 'common');
    const result = absorb(run, sacrifice.uid, target.uid);
    expect(result.ok && result.runeword?.id).toBe('kindling');
    expect(target.runeword).toBe('kindling');
    expect(run.codex).toContain('kindling');
  });

  it('a worn item may not be pushed above your level by the runes that arrive', () => {
    const run = campRun();
    run.level = 2;
    const target = give(run, 'mainHand', { baseId: 'great_axe', sockets: 0, runes: [], affixes: [], identified: true, levelReq: 1 }, 'common');
    equip(run.inventory, target.uid, 12);
    const sacrifice = give(run, 'mainHand', { baseId: 'war_axe', sockets: 1, runes: ['bael'], affixes: [] }, 'common');
    expect(absorb(run, sacrifice.uid, target.uid).ok).toBe(false);
    expect(target.sockets).toBe(0);
    expect(run.inventory.backpack.some((p) => p.loot.uid === sacrifice.uid)).toBe(true);
  });

  it('an item with affixes and sockets gives both; with nothing to give, Absorb refuses', () => {
    const run = campRun();
    const target = give(run, 'offHand', { baseId: 'tower_shield', sockets: 0, runes: [], identified: true }, 'magic');
    const sacrifice = solo(give(run, 'offHand', { baseId: 'kite_shield', sockets: 2, runes: [] }, 'magic'));
    const affixes = target.affixes.length;
    const result = absorb(run, sacrifice.uid, target.uid);
    expect(result.ok && result.gained).toBeTruthy();
    expect(target.affixes).toHaveLength(affixes + 1);
    expect(target.sockets).toBe(2);

    const ring = give(run, 'ring', { identified: true }, 'magic');
    const plain = give(run, 'ring', { sockets: 1, runes: [], affixes: [] }, 'common');
    expect(socketRoom(ring)).toBe(0);
    expect(absorb(run, plain.uid, ring.uid).ok).toBe(false); // rings hold no sockets, and this one has no affixes
    expect(run.inventory.backpack.some((p) => p.loot.uid === plain.uid)).toBe(true);
  });
});

describe('Empower scrolls', () => {
  function scroll(run: RunState, family: ScrollFamily, power: number): string {
    const s = makeScroll(family, power, `s${run.nextUid++}`);
    addToBackpack(run.inventory, s);
    return s.uid;
  }

  it('Protection is for armour pieces and shields, Destruction for weapons; jewellery takes neither', () => {
    expect(['helm', 'armor', 'gloves', 'boots', 'belt', 'offHand'].map((s) => scrollFamilyFor(s as Slot))).toEqual(Array(6).fill('protection'));
    expect(scrollFamilyFor('mainHand')).toBe('destruction');
    expect(scrollFamilyFor('ring')).toBeNull();
    expect(scrollFamilyFor('amulet')).toBeNull();
    expect(scrollFamilyFor('charm')).toBeNull();
  });

  it('a scroll empowers a worn item by its power: +1 per level to its stats, and is used up', () => {
    const run = campRun();
    const boots = give(run, 'boots');
    equip(run.inventory, boots.uid, 12);
    const before = gearStats(boots).armor ?? 0;
    const uid = scroll(run, 'protection', 2);
    const result = applyScroll(run, uid, boots.uid);
    expect(result).toMatchObject({ ok: true, success: true, from: 0, to: 2, chance: 1 });
    expect(gearStats(run.inventory.equipped.boots!).armor).toBe(before + 2);
    expect(run.inventory.backpack.some((p) => p.loot.uid === uid)).toBe(false);
  });

  it('the wrong scroll is refused and kept', () => {
    const run = campRun();
    const boots = give(run, 'boots');
    const ring = give(run, 'ring');
    const d = scroll(run, 'destruction', 1);
    const p = scroll(run, 'protection', 1);
    expect(applyScroll(run, d, boots.uid).ok).toBe(false);
    expect(applyScroll(run, p, ring.uid).ok).toBe(false);
    expect(run.inventory.backpack.filter((x) => x.loot.kind === 'scroll')).toHaveLength(2);
    expect(boots.empower).toBe(0);
  });

  it('the odds follow the table, by the level the item would reach', () => {
    const table: [number, number][] = [[1, 1], [6, 1], [7, 0.9], [8, 0.9], [9, 0.8], [10, 0.8], [11, 0.7], [15, 0.7], [16, 0.6], [20, 0.6], [21, 0.5], [25, 0.5],
      [26, 0.4], [32, 0.4], [33, 0.3], [39, 0.3], [40, 0.2], [49, 0.2], [50, 0.1], [120, 0.1]];
    for (const [level, chance] of table) expect(empowerChance(level)).toBe(chance);
    const run = campRun();
    const sword = give(run, 'mainHand');
    sword.empower = 6;
    expect(scrollPreview(run, scroll(run, 'destruction', 3), sword.uid)).toEqual({ to: 9, chance: 0.8 });
  });

  it('past +6 a scroll can fail, and a failure strips all Empower; big scrolls roll once', () => {
    const run = campRun(0);
    let wins = 0;
    const tries = 400;
    for (let i = 0; i < tries; i++) {
      const sword = give(run, 'mainHand');
      sword.empower = 6;
      const r = applyScroll(run, scroll(run, 'destruction', 3), sword.uid);
      expect(r.ok).toBe(true);
      if (r.success) {
        wins++;
        expect(sword.empower).toBe(9);
      } else expect(sword.empower).toBe(0);
      // keep the backpack from filling up
      run.inventory.backpack = run.inventory.backpack.filter((p) => p.loot.uid !== sword.uid);
    }
    expect(wins / tries).toBeGreaterThan(0.72);
    expect(wins / tries).toBeLessThan(0.88);
  });

  it('Empower grows the item\'s own base and affix stats, not the runes in it', () => {
    const run = campRun();
    const sword = give(run, 'mainHand', { identified: true, runes: [], sockets: 1 });
    const rune = Object.values(RUNES).find((r) => Object.keys(r.weapon).some((k) => !(k in sword.baseStats) && !sword.affixes.some((a) => k in a.stats)));
    if (rune) {
      sword.runes = [rune.id];
      const key = Object.keys(rune.weapon)[0] as keyof typeof rune.weapon;
      const before = gearStats(sword);
      sword.empower = 3;
      const after = gearStats(sword);
      if (!(key in sword.baseStats) && !sword.affixes.some((a) => key in a.stats)) expect(after[key]).toBe(before[key]);
      expect(after.maxDamage).toBe((before.maxDamage ?? 0) + 3);
    }
  });

  it('chests sometimes hold scrolls, of every family and power', () => {
    const seen = new Set<string>();
    let scrolls = 0;
    for (let seed = 1; seed <= 300; seed++) {
      const run = newRun(seed, 'reaver');
      openChest(run, 0);
      fightRound(run);
      for (const chest of run.chests) for (const l of chest.loot) if (l.kind === 'scroll') {
        scrolls++;
        seen.add(`${l.family}+${l.power}`);
      }
    }
    expect(scrolls).toBeGreaterThan(30);
    expect(seen.size).toBe(6);
  });
});

describe('sockets and affixes', () => {
  it('rarer items roll sockets more often', () => {
    const rng = new Rng(9);
    const rate = (rarity: 'common' | 'magic' | 'rare'): number => {
      let n = 0;
      for (let i = 0; i < 1500; i++) if (generateGear(rng, { itemLevel: 8, rarity, slot: 'armor', uid: 'x' }).sockets > 0) n++;
      return n / 1500;
    };
    const [c, m, r] = [rate('common'), rate('magic'), rate('rare')];
    expect(c).toBeCloseTo(SOCKET_CHANCE.common!, 1);
    expect(m).toBeGreaterThan(c);
    expect(r).toBeGreaterThan(m);
  });

  it(`items can hold up to ${MAX_AFFIXES} affixes through Absorb`, () => {
    expect(MAX_AFFIXES).toBe(10);
    const run = campRun();
    const target = give(run, 'armor', {}, 'rare');
    target.identified = true;
    while (target.affixes.length < MAX_AFFIXES) target.affixes.push({ ...target.affixes[0]!, id: `filler${target.affixes.length}` });
    const sac = give(run, 'armor', { sockets: 0, runes: [] }, 'magic');
    // An affix the target lacks: one it already has would be strengthened instead, which a full item allows.
    const fresh = AFFIXES.find((a) => a.slots.includes('armor') && !target.affixes.some((t) => t.id === a.id))!;
    sac.affixes = [{ id: fresh.id, name: fresh.name, kind: fresh.kind, stats: { maxHp: 5 } }];
    expect(absorb(run, sac.uid, target.uid)).toMatchObject({ ok: false });
  });
});

describe('Absorb strengthens an affix the item already has', () => {
  function withAffix(run: RunState, id: string, value: number, uid: string): GearInstance {
    const belt = give(run, 'belt', { uid, identified: true }, 'magic');
    const def = AFFIXES.find((a) => a.id === id)!;
    belt.affixes = [{ id, name: def.name, kind: def.kind, stats: {}, trigger: { when: def.trigger!.when, effect: { do: 'heal', percent: value }, text: def.trigger!.text.replace('{value}', String(value)) } }];
    return belt;
  }

  it('the passive grows instead of stacking a second copy', () => {
    const run = campRun();
    const belt = withAffix(run, 'of_second_wind', 9, 'beltA');
    const sac = withAffix(run, 'of_second_wind', 8, 'beltB');
    const result = absorb(run, sac.uid, belt.uid);
    expect(result).toMatchObject({ ok: true, strengthened: true });
    expect(belt.affixes).toHaveLength(1);
    expect(belt.affixes[0]!.trigger?.effect).toMatchObject({ do: 'heal', percent: 17 });
    expect(belt.affixes[0]!.trigger?.text).toBe('Below 40% HP: heal 17% of max HP');
    expect(gearToItem(belt).triggers).toHaveLength(1);
  });

  it('stats on a repeated affix add up, and a full item can still strengthen what it has', () => {
    const run = campRun();
    const target = give(run, 'armor', { identified: true }, 'rare');
    const first = target.affixes[0]!;
    while (target.affixes.length < MAX_AFFIXES) target.affixes.push({ ...first, id: `filler${target.affixes.length}`, stats: {} });
    const sac = give(run, 'armor', { identified: true, affixes: [structuredClone(first)] }, 'magic');
    const before = { ...first.stats };
    expect(absorb(run, sac.uid, target.uid)).toMatchObject({ ok: true, strengthened: true });
    expect(target.affixes).toHaveLength(MAX_AFFIXES);
    for (const [k, v] of Object.entries(before)) expect(target.affixes[0]!.stats[k as keyof typeof before]).toBeCloseTo(2 * (v as number));
  });

  // User's rule (2026-12-06): every affix the sacrifice shares with the item grows by its value, all at
  // once and without a roll; the sacrifice's other affixes don't move.
  it('every shared affix grows, and the sacrifice\'s other affixes stay behind', () => {
    for (let i = 0; i < 6; i++) {
      const run = campRun();
      run.nextUid += i; // the result must not depend on the roll
      const target = give(run, 'armor', { identified: true }, 'rare');
      const [a, b] = [target.affixes[0]!, { ...structuredClone(target.affixes[0]!), id: 'second', name: 'Second' }];
      target.affixes = [a, b, { ...structuredClone(a), id: 'third', name: 'Third' }];
      const before = { a: { ...a.stats }, b: { ...b.stats } };
      const stranger = { ...structuredClone(a), id: 'stranger', name: 'Stranger' };
      const sac = give(run, 'armor', { identified: true, sockets: 0, runes: [], affixes: [structuredClone(a), structuredClone(b), stranger] }, 'rare');
      const result = absorb(run, sac.uid, target.uid);
      expect(result).toMatchObject({ ok: true, strengthened: true });
      expect(result.grown?.map((g) => g.id).sort()).toEqual([a.id, 'second'].sort());
      expect(result.gained).toBeUndefined();
      expect(target.affixes.map((x) => x.id)).toEqual([a.id, 'second', 'third']);
      for (const [k, v] of Object.entries(before.a)) expect(target.affixes[0]!.stats[k as keyof typeof before.a]).toBeCloseTo(2 * (v as number));
      for (const [k, v] of Object.entries(before.b)) expect(target.affixes[1]!.stats[k as keyof typeof before.b]).toBeCloseTo(2 * (v as number));
      expect(run.inventory.backpack.some((p) => p.loot.uid === sac.uid)).toBe(false);
    }
  });

  it('a full item grows every affix it shares too', () => {
    const run = campRun();
    const target = give(run, 'armor', { identified: true }, 'rare');
    const first = target.affixes[0]!;
    while (target.affixes.length < MAX_AFFIXES) target.affixes.push({ ...first, id: `filler${target.affixes.length}`, stats: { maxHp: 5 } });
    const others = [0, 1, 2].map((k) => ({ ...structuredClone(first), id: `other${k}`, name: `Other ${k}` }));
    const last = target.affixes[MAX_AFFIXES - 1]!.id; // a filler, holding +5 life
    const sac = give(run, 'armor', { identified: true, sockets: 0, runes: [], affixes: [...others, structuredClone(first), { id: last, name: 'Filler', kind: first.kind, stats: { maxHp: 7 } }] }, 'rare');
    const result = absorb(run, sac.uid, target.uid);
    expect(result.grown?.map((g) => g.id).sort()).toEqual([first.id, last].sort());
    expect(target.affixes).toHaveLength(MAX_AFFIXES);
    expect(target.affixes.find((x) => x.id === last)!.stats.maxHp).toBe(12);
  });

  it('with nothing shared, one of the sacrifice\'s affixes joins at random', () => {
    const run = campRun();
    const target = give(run, 'armor', { identified: true }, 'magic');
    const own = target.affixes.map((x) => x.id);
    const sac = give(run, 'armor', { identified: true, sockets: 0, runes: [], affixes: [0, 1].map((k) => ({ ...structuredClone(target.affixes[0]!), id: `new${k}`, name: `New ${k}` })) }, 'magic');
    const result = absorb(run, sac.uid, target.uid);
    expect(result.grown).toBeUndefined();
    expect(['new0', 'new1']).toContain(result.gained?.id);
    expect(target.affixes.map((x) => x.id)).toEqual([...own, result.gained!.id]);
  });

  it('a full item with nothing shared still takes the sockets, and gains no affix', () => {
    const run = campRun();
    const target = give(run, 'armor', { identified: true, sockets: 0, runes: [] }, 'rare');
    const first = target.affixes[0]!;
    while (target.affixes.length < MAX_AFFIXES) target.affixes.push({ ...first, id: `filler${target.affixes.length}`, stats: {} });
    const before = structuredClone(target.affixes);
    const sac = give(run, 'armor', { identified: true, sockets: 2, runes: [], affixes: [{ ...structuredClone(first), id: 'stranger' }] }, 'magic');
    const result = absorb(run, sac.uid, target.uid);
    expect(result).toMatchObject({ ok: true, socketsGained: 2 });
    expect(result.gained).toBeUndefined();
    expect(target.affixes).toEqual(before);
  });

  it('copies stacked by older saves fold into one when the run loads', () => {
    const run = campRun();
    const belt = withAffix(run, 'of_second_wind', 9, 'beltOld');
    belt.affixes.push(structuredClone(belt.affixes[0]!), structuredClone(belt.affixes[0]!), structuredClone(belt.affixes[0]!));
    const loaded = loadRun(saveRun(run));
    const b = loaded.inventory.backpack.find((p) => p.loot.uid === 'beltOld')!.loot as GearInstance;
    expect(b.affixes).toHaveLength(1);
    expect(b.affixes[0]!.trigger?.text).toBe('Below 40% HP: heal 36% of max HP');
  });
});
