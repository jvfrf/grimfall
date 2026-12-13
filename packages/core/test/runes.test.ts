import { describe, expect, it } from 'vitest';
import { addToBackpack } from '../src/inventory.js';
import { RUNES, RUNEWORDS, gearStats, gearToItem, generateGear, makeRune, type GearInstance } from '../src/items.js';
import { Rng } from '../src/rng.js';
import { completedRuneword, knownRecipes, learnRumor, learnTornRecipe, mergeHints, rumorText, runewordKnowledge, runewordProgress, socketRune, tornRecipe, type Hints } from '../src/runes.js';
import { equipItem, fightRound, loadRun, newRun, openChest, saveRun, socket } from '../src/run.js';
import { merchant } from '../src/camp.js';

/** A white item with an exact number of sockets. */
function white(slot: 'mainHand' | 'armor' | 'offHand' | 'ring', sockets: number, uid = 'w'): GearInstance {
  const item = generateGear(new Rng(5), { itemLevel: 12, rarity: 'common', slot, uid });
  return { ...item, sockets, runes: [] };
}

describe('rune and runeword data', () => {
  it('every runeword uses real runes and its level requirement covers them', () => {
    for (const word of Object.values(RUNEWORDS)) {
      for (const r of word.runes) expect(RUNES[r], `${word.id} uses ${r}`).toBeDefined();
      expect(word.levelReq).toBeGreaterThanOrEqual(Math.max(...word.runes.map((r) => RUNES[r]!.levelReq)));
    }
  });

  it('no two runewords share a recipe', () => {
    const recipes = Object.values(RUNEWORDS).map((w) => `${w.category}:${w.runes.join('+')}`);
    expect(new Set(recipes).size).toBe(recipes.length);
  });

  it('rune names are our own, not Diablo 2\'s', () => {
    const d2 = ['el', 'eld', 'tir', 'nef', 'eth', 'ith', 'tal', 'ral', 'ort', 'thul', 'amn', 'sol', 'shael', 'dol', 'hel', 'io', 'lum', 'ko', 'fal', 'lem', 'pul', 'um', 'mal', 'ist', 'gul', 'vex', 'ohm', 'lo', 'sur', 'ber', 'jah', 'cham', 'zod'];
    for (const rune of Object.values(RUNES)) expect(d2).not.toContain(rune.name.toLowerCase());
  });
});

describe('socketing', () => {
  it('a single rune works on its own, with a bonus that depends on weapon or armor', () => {
    const sword = white('mainHand', 2);
    const armor = white('armor', 2, 'a');
    socketRune(sword, makeRune('ash', 'r1'), []);
    socketRune(armor, makeRune('ash', 'r2'), []);
    expect(gearStats(sword).fireDamage).toBe(2);
    expect(gearStats(armor).fireResist).toBe(10);
  });

  it('refuses items without free sockets, and jewelry', () => {
    expect(socketRune(white('mainHand', 0), makeRune('ash', 'r'), []).ok).toBe(false);
    const full = white('mainHand', 1);
    socketRune(full, makeRune('vor', 'r1'), []);
    expect(socketRune(full, makeRune('vor', 'r2'), []).ok).toBe(false);
    expect(socketRune(white('ring', 1), makeRune('ash', 'r'), []).ok).toBe(false);
  });

  it('the right runes, in order, in a white item with exactly that many sockets, make a runeword', () => {
    const codex: string[] = [];
    const sword = white('mainHand', 2);
    socketRune(sword, makeRune('ash', 'r1'), codex);
    const result = socketRune(sword, makeRune('vor', 'r2'), codex);
    expect(result).toMatchObject({ ok: true, newDiscovery: true });
    expect(sword.runeword).toBe('kindling');
    expect(sword.name).toBe('Kindling');
    expect(codex).toEqual(['kindling']);
    expect(gearToItem(sword).triggers?.length).toBe(1);
    expect(gearStats(sword).fireDamage).toBe(2 + 4); // the Ash rune plus the runeword
  });

  it('wrong order or wrong socket count: no runeword', () => {
    const wrongOrder = white('mainHand', 2);
    socketRune(wrongOrder, makeRune('vor', 'a'), []);
    socketRune(wrongOrder, makeRune('ash', 'b'), []);
    expect(wrongOrder.runeword).toBeUndefined();

    const tooMany = white('mainHand', 3);
    socketRune(tooMany, makeRune('ash', 'a'), []);
    socketRune(tooMany, makeRune('vor', 'b'), []);
    expect(completedRuneword(tooMany)).toBeUndefined();

  });

  it('any rarity can hold a runeword; a non-white item keeps its name and its own powers', () => {
    const magic: GearInstance = { ...white('mainHand', 2), rarity: 'magic', name: 'Burning Sword' };
    socketRune(magic, makeRune('ash', 'a'), []);
    const result = socketRune(magic, makeRune('vor', 'b'), []);
    expect(result).toMatchObject({ ok: true });
    expect(magic.runeword).toBe('kindling');
    expect(magic.name).toBe('Burning Sword');
    expect(gearToItem(magic).triggers?.length).toBe(1);
    const unique: GearInstance = { ...white('mainHand', 2), rarity: 'unique', name: 'Some Unique' };
    socketRune(unique, makeRune('ash', 'a'), []);
    socketRune(unique, makeRune('vor', 'b'), []);
    expect(unique.runeword).toBe('kindling');
    expect(unique.name).toBe('Some Unique');
  });

  it('a rediscovered runeword is not a new discovery', () => {
    const codex = ['kindling'];
    const sword = white('mainHand', 2);
    socketRune(sword, makeRune('ash', 'a'), codex);
    expect(socketRune(sword, makeRune('vor', 'b'), codex)).toMatchObject({ ok: true, newDiscovery: false });
    expect(codex).toEqual(['kindling']);
  });

  it('only discovered recipes are shown, with progress toward them', () => {
    expect(knownRecipes([])).toEqual([]);
    const sword = white('mainHand', 2);
    socketRune(sword, makeRune('ash', 'a'), []);
    expect(runewordProgress(sword, [])).toEqual([]);
    expect(runewordProgress(sword, ['kindling'])).toMatchObject([{ word: { id: 'kindling' }, placed: 1 }]);
  });
});

describe('socketing in a run', () => {
  it('uses up the rune and records discoveries in the run\'s Codex', () => {
    const run = newRun(1, 'reaver', { codex: ['bloodrite'] });
    openChest(run, 0);
    const sword = white('mainHand', 2, 'sw');
    addToBackpack(run.inventory, sword);
    addToBackpack(run.inventory, makeRune('ash', 'ra'));
    addToBackpack(run.inventory, makeRune('vor', 'rv'));
    expect(socket(run, 'sw', 'ra').ok).toBe(true);
    expect(socket(run, 'sw', 'rv')).toMatchObject({ ok: true, newDiscovery: true });
    expect(run.codex).toEqual(['bloodrite', 'kindling']);
    expect(run.inventory.backpack.some((p) => p.loot.kind === 'rune')).toBe(false);
  });

  it('a worn item cannot be socketed past the player\'s level', () => {
    const run = newRun(2, 'reaver');
    openChest(run, 0);
    const sword = white('mainHand', 2, 'sw');
    sword.levelReq = 1;
    addToBackpack(run.inventory, sword);
    expect(equipItem(run, 'sw').ok).toBe(true);
    addToBackpack(run.inventory, makeRune('ash', 'ra'));
    addToBackpack(run.inventory, makeRune('vor', 'rv'));
    expect(socket(run, 'sw', 'ra').ok).toBe(true); // Ash is level 1
    const second = socket(run, 'sw', 'rv'); // completes Kindling, which needs level 3
    expect(second.ok).toBe(false);
  });
});

describe('runeword hints', () => {
  const known = (hints: Hints, id: string) => runewordKnowledge([], hints).find((k) => k.word.id === id)!;

  it('every rune has lore, and a torn recipe always hides the same single rune', () => {
    for (const rune of Object.values(RUNES)) expect(rune.lore?.length).toBeGreaterThan(10);
    for (const word of Object.values(RUNEWORDS)) {
      const torn = tornRecipe(word);
      expect(torn.filter((r) => r === null)).toHaveLength(1);
      expect(tornRecipe(word)).toEqual(torn);
      torn.forEach((r, i) => r !== null && expect(r).toBe(word.runes[i]));
    }
  });

  it('a rumor tells the first rune; hints only add up, and never for a runeword already in the Codex', () => {
    const hints: Hints = {};
    const kindling = RUNEWORDS.kindling!;
    expect(learnRumor(hints, [], kindling)).toBe(true);
    expect(learnRumor(hints, [], kindling)).toBe(false);
    expect(known(hints, 'kindling')).toMatchObject({ state: 'partial', runes: ['ash', null] });
    expect(learnRumor(hints, ['bloodrite'], RUNEWORDS.bloodrite!)).toBe(false);
  });

  it('a rumor and a torn recipe piece a recipe together', () => {
    // Pick a runeword whose torn recipe hides its first rune, so neither hint alone is enough.
    const word = Object.values(RUNEWORDS).find((w) => tornRecipe(w)[0] === null)!;
    const hints: Hints = {};
    learnTornRecipe(hints, [], word);
    expect(known(hints, word.id).state).toBe('partial');
    learnRumor(hints, [], word);
    expect(known(hints, word.id)).toMatchObject({ state: 'pieced', runes: word.runes });
  });

  it('hints kept on the device merge without losing anything', () => {
    expect(mergeHints({ a: 0b011 }, { a: 0b101, b: 1 })).toEqual({ a: 0b111, b: 1 });
  });

  it('the merchant tells one rumor a round about a runeword nobody has mentioned', () => {
    const run = newRun(4, 'reaver');
    openChest(run, 0);
    const shop = merchant(run);
    expect(shop.rumor).toBeDefined();
    expect(run.codex).not.toContain(shop.rumor);
    expect(known(run.hints, shop.rumor!).runes?.[0]).toBe(RUNEWORDS[shop.rumor!]!.runes[0]);
    expect(rumorText(RUNEWORDS[shop.rumor!]!)).toContain(RUNEWORDS[shop.rumor!]!.name);
  });

  it('with every runeword discovered there is nothing left to whisper', () => {
    const run = newRun(4, 'reaver', { codex: Object.keys(RUNEWORDS) });
    openChest(run, 0);
    expect(merchant(run).rumor).toBeUndefined();
  });

  it('only sparkling chests hold torn recipes, and opening one teaches the recipe', () => {
    let found = 0;
    for (let seed = 1; seed <= 60; seed++) {
      const run = newRun(seed, 'reaver');
      openChest(run, 0);
      fightRound(run);
      if (run.phase !== 'loot') continue;
      run.chests.forEach((c) => c.recipe && expect(c.sparkle).toBeGreaterThanOrEqual(2));
      const index = run.chests.findIndex((c) => c.recipe);
      if (index < 0) continue;
      const word = RUNEWORDS[run.chests[index]!.recipe!]!;
      const result = openChest(run, index);
      expect(result.ok && result.recipe).toBe(word.id);
      for (const [i, r] of tornRecipe(word).entries()) if (r) expect(known(run.hints, word.id).runes?.[i]).toBe(r);
      found++;
    }
    expect(found).toBeGreaterThan(0);
  });

  it('the Codex view: nothing known, partial, or discovered', () => {
    const hints: Hints = {};
    learnRumor(hints, [], RUNEWORDS.kindling!);
    const view = Object.fromEntries(runewordKnowledge(['stonewall'], hints).map((k) => [k.word.id, k]));
    expect(view.stonewall).toMatchObject({ state: 'discovered', runes: RUNEWORDS.stonewall!.runes });
    expect(view.kindling?.state).toBe('partial');
    expect(view.wrath).toMatchObject({ state: 'none' });
    expect(view.wrath?.runes).toBeUndefined();
  });

  it('older saves without hints load with none', () => {
    const run = newRun(2, 'reaver');
    const old = JSON.parse(saveRun(run));
    delete old.hints;
    expect(loadRun(JSON.stringify(old)).hints).toEqual({});
  });
});
