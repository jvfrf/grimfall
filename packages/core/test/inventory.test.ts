import { describe, expect, it } from 'vitest';
import { BACKPACK_COLS, BACKPACK_ROWS, addToBackpack, autoSort, emptyInventory, equip, fitsAt, moveInBackpack, setRelicSlots, unequip } from '../src/inventory.js';
import { generateGear, makeRelic, type GearInstance } from '../src/items.js';
import { Rng } from '../src/rng.js';
import type { Slot } from '../src/types.js';

let n = 0;
function gear(slot: Slot, opts: Partial<GearInstance> = {}): GearInstance {
  const item = generateGear(new Rng(100 + n), { itemLevel: 1, rarity: 'common', slot, uid: `g${n++}` });
  return { ...item, ...opts };
}

describe('backpack', () => {
  it('is 10 × 4, and items take their real shape', () => {
    const inv = emptyInventory();
    const armor = gear('armor'); // 2×3
    expect(addToBackpack(inv, armor)).toBe(true);
    expect(fitsAt(inv, [2, 3], 0, 0)).toBe(false);
    expect(fitsAt(inv, [1, 1], 0, 3)).toBe(true);
    expect(fitsAt(inv, [1, 1], BACKPACK_COLS, 0)).toBe(false);
    expect(fitsAt(inv, [1, 2], 0, BACKPACK_ROWS - 1)).toBe(false);
  });

  it('refuses loot when there is no room', () => {
    const inv = emptyInventory();
    let added = 0;
    for (let i = 0; i < 20; i++) if (addToBackpack(inv, gear('armor'))) added++;
    expect(added).toBe(5); // five 2×3 armors fill the top three rows; the 4th row can't take another
    expect(addToBackpack(inv, makeRelic('hex_bone', 'r1'))).toBe(true); // a 1×1 still fits in the bottom row
  });

  it('moves items only to free spots', () => {
    const inv = emptyInventory();
    const a = gear('ring');
    const b = gear('ring');
    addToBackpack(inv, a);
    addToBackpack(inv, b);
    expect(moveInBackpack(inv, b.uid, 0, 0)).toBe(false);
    expect(moveInBackpack(inv, b.uid, 9, 3)).toBe(true);
  });

  it('auto-sort keeps every item', () => {
    const inv = emptyInventory();
    for (const slot of ['ring', 'armor', 'helm', 'belt', 'boots', 'ring', 'mainHand'] as Slot[]) addToBackpack(inv, gear(slot));
    const uids = inv.backpack.map((p) => p.loot.uid).sort();
    autoSort(inv);
    expect(inv.backpack.map((p) => p.loot.uid).sort()).toEqual(uids);
  });
});

describe('equipping', () => {
  it('equips to the right slot and puts the old item back in the backpack', () => {
    const inv = emptyInventory();
    const first = gear('helm');
    const second = gear('helm');
    addToBackpack(inv, first);
    addToBackpack(inv, second);
    expect(equip(inv, first.uid, 1)).toEqual({ ok: true });
    expect(equip(inv, second.uid, 1)).toEqual({ ok: true });
    expect(inv.equipped.helm?.uid).toBe(second.uid);
    expect(inv.backpack.some((p) => p.loot.uid === first.uid)).toBe(true);
  });

  it('rings fill the first free ring slot', () => {
    const inv = emptyInventory();
    const r1 = gear('ring');
    const r2 = gear('ring');
    addToBackpack(inv, r1);
    addToBackpack(inv, r2);
    equip(inv, r1.uid, 1);
    equip(inv, r2.uid, 1);
    expect(inv.equipped.ring1?.uid).toBe(r1.uid);
    expect(inv.equipped.ring2?.uid).toBe(r2.uid);
  });

  it('refuses items above the player\'s level', () => {
    const inv = emptyInventory();
    const big = gear('helm', { levelReq: 8 });
    addToBackpack(inv, big);
    expect(equip(inv, big.uid, 5)).toEqual({ ok: false, reason: 'Needs level 8' });
  });

  it('a two-handed weapon clears the off-hand, and an off-hand clears a two-hander', () => {
    const inv = emptyInventory();
    const shield = gear('offHand');
    const greatAxe = generateGear(new Rng(1), { itemLevel: 3, rarity: 'common', slot: 'mainHand', uid: 'axe' });
    const twoHander: GearInstance = { ...greatAxe, twoHanded: true, size: [2, 4] };
    addToBackpack(inv, shield);
    addToBackpack(inv, twoHander);
    equip(inv, shield.uid, 5);
    expect(equip(inv, twoHander.uid, 5)).toEqual({ ok: true });
    expect(inv.equipped.offHand).toBeUndefined();
    expect(equip(inv, shield.uid, 5)).toEqual({ ok: true });
    expect(inv.equipped.mainHand).toBeUndefined();
    expect(inv.backpack.some((p) => p.loot.uid === twoHander.uid)).toBe(true);
  });

  it('leaves everything untouched when the replaced item has nowhere to go', () => {
    const inv = emptyInventory();
    const worn = gear('armor');
    addToBackpack(inv, worn);
    equip(inv, worn.uid, 1);
    while (addToBackpack(inv, gear('armor')));
    while (addToBackpack(inv, gear('ring')));
    const replacement = inv.backpack.find((p) => p.loot.kind === 'gear' && p.loot.slot === 'armor')!.loot;
    // The replacement leaves a 2×3 hole, so the old armor fits after all: equipping works.
    expect(equip(inv, replacement.uid, 1)).toEqual({ ok: true });
    // Unequipping into a full backpack fails cleanly.
    const before = JSON.stringify(inv);
    expect(unequip(inv, 'armor').ok).toBe(false);
    expect(JSON.stringify(inv)).toBe(before);
  });
});

describe('item identity', () => {
  it('equipping keeps every item the same object, so references stay valid', () => {
    const inv = emptyInventory();
    const ring = gear('ring');
    const amulet = gear('amulet');
    const helm = gear('helm');
    addToBackpack(inv, ring);
    addToBackpack(inv, amulet);
    addToBackpack(inv, helm);
    equip(inv, ring.uid, 1);
    equip(inv, helm.uid, 1);
    expect(inv.equipped.ring1).toBe(ring);
    expect(inv.equipped.helm).toBe(helm);
    expect(inv.backpack.find((p) => p.loot.uid === amulet.uid)?.loot).toBe(amulet);
  });
});

describe('relic slots', () => {
  it('slots up to 3 relics from the backpack', () => {
    const inv = emptyInventory();
    const relics = ['vial_of_mending', 'hex_bone', 'frost_ward', 'rage_draught'].map((id, i) => makeRelic(id, `r${i}`));
    for (const r of relics) addToBackpack(inv, r);
    expect(setRelicSlots(inv, ['r0', 'r1', 'r2']).ok).toBe(true);
    expect(setRelicSlots(inv, ['r0', 'r1', 'r2', 'r3']).ok).toBe(false);
    expect(setRelicSlots(inv, ['r0', 'r0']).ok).toBe(false);
  });

  it('only relics can be slotted', () => {
    const inv = emptyInventory();
    const ring = gear('ring');
    addToBackpack(inv, ring);
    expect(setRelicSlots(inv, [ring.uid]).ok).toBe(false);
  });
});
