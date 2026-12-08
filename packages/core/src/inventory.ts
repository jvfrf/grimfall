/**
 * The D2-style inventory: a 10-slot paper doll and a 10 × 4 backpack where each
 * item takes up its real shape. Relics live in the backpack (1×1) and three of
 * them can be slotted for the next fight. Plain data, so it saves as JSON.
 */
import { BASES, type GearInstance, type Loot } from './items.js';
import type { Slot } from './types.js';

export const BACKPACK_COLS = 10;
export const BACKPACK_ROWS = 4;
export const RELIC_SLOTS = 3;

export type EquipSlot = 'helm' | 'amulet' | 'armor' | 'mainHand' | 'offHand' | 'gloves' | 'belt' | 'boots' | 'ring1' | 'ring2';
export const EQUIP_SLOTS: EquipSlot[] = ['helm', 'amulet', 'armor', 'mainHand', 'offHand', 'gloves', 'belt', 'boots', 'ring1', 'ring2'];

export interface Placed {
  loot: Loot;
  /** Column and row of the item's top-left square. */
  x: number;
  y: number;
}

export interface Inventory {
  equipped: Partial<Record<EquipSlot, GearInstance>>;
  backpack: Placed[];
  /** Uids of backpack relics slotted for the next fight (up to 3). */
  relicSlots: string[];
}

export function emptyInventory(): Inventory {
  return { equipped: {}, backpack: [], relicSlots: [] };
}

/** The equipment slots an item may go into. */
export function slotsFor(slot: Slot): EquipSlot[] {
  if (slot === 'ring') return ['ring1', 'ring2'];
  if (slot === 'skill' || slot === 'charm') return [];
  return [slot];
}

/** Classes that can hold a second one-handed weapon in the off-hand (the bible's off-hands by class). */
export const DUAL_WIELDERS = ['reaver', 'shadowblade'];

/** Whether this class can hold this item in its off-hand as a second weapon. */
export function canDualWield(gear: GearInstance, classId: string | undefined): boolean {
  return classId !== undefined && DUAL_WIELDERS.includes(classId) && gear.slot === 'mainHand' && !gear.twoHanded;
}

/** The slots a piece of gear may go into for this class: a one-handed weapon also fits the off-hand of a dual wielder. */
export function slotsForGear(gear: GearInstance, classId?: string): EquipSlot[] {
  const slots = slotsFor(gear.slot);
  return canDualWield(gear, classId) ? [...slots, 'offHand'] : slots;
}

// ---------- backpack ----------

function occupied(inv: Inventory, ignoreUid?: string): boolean[][] {
  const grid = Array.from({ length: BACKPACK_ROWS }, () => Array<boolean>(BACKPACK_COLS).fill(false));
  for (const p of inv.backpack) {
    if (p.loot.uid === ignoreUid) continue;
    const [w, h] = p.loot.size;
    for (let dy = 0; dy < h; dy++) for (let dx = 0; dx < w; dx++) grid[p.y + dy]![p.x + dx] = true;
  }
  return grid;
}

/** Whether an item of this size fits with its top-left at (x, y). */
export function fitsAt(inv: Inventory, size: [number, number], x: number, y: number, ignoreUid?: string): boolean {
  const [w, h] = size;
  if (x < 0 || y < 0 || x + w > BACKPACK_COLS || y + h > BACKPACK_ROWS) return false;
  const grid = occupied(inv, ignoreUid);
  for (let dy = 0; dy < h; dy++) for (let dx = 0; dx < w; dx++) if (grid[y + dy]![x + dx]) return false;
  return true;
}

/** The first free spot, scanning column by column like D2 auto-placement. */
export function findSpot(inv: Inventory, size: [number, number]): { x: number; y: number } | null {
  for (let x = 0; x < BACKPACK_COLS; x++) {
    for (let y = 0; y < BACKPACK_ROWS; y++) {
      if (fitsAt(inv, size, x, y)) return { x, y };
    }
  }
  return null;
}

/** Puts loot in the first free spot. Returns false (and changes nothing) when it doesn't fit. */
export function addToBackpack(inv: Inventory, loot: Loot): boolean {
  const spot = findSpot(inv, loot.size);
  if (!spot) return false;
  inv.backpack.push({ loot, ...spot });
  return true;
}

/** Moves a backpack item to a chosen spot (drag and drop). */
export function moveInBackpack(inv: Inventory, uid: string, x: number, y: number): boolean {
  const placed = inv.backpack.find((p) => p.loot.uid === uid);
  if (!placed || !fitsAt(inv, placed.loot.size, x, y, uid)) return false;
  placed.x = x;
  placed.y = y;
  return true;
}

export function removeFromBackpack(inv: Inventory, uid: string): Loot | null {
  const index = inv.backpack.findIndex((p) => p.loot.uid === uid);
  if (index < 0) return null;
  const [placed] = inv.backpack.splice(index, 1);
  inv.relicSlots = inv.relicSlots.filter((id) => id !== uid);
  return placed?.loot ?? null;
}

/**
 * Re-packs everything, biggest items first (the auto-sort button). Keeps the
 * old layout if the new one wouldn't fit everything.
 */
export function autoSort(inv: Inventory): void {
  const items = inv.backpack.map((p) => p.loot).sort((a, b) => b.size[0] * b.size[1] - a.size[0] * a.size[1] || b.size[1] - a.size[1]);
  const trial: Inventory = { ...inv, backpack: [] };
  for (const loot of items) if (!addToBackpack(trial, loot)) return;
  inv.backpack = trial.backpack;
}

// ---------- equipping ----------

export type EquipResult = { ok: true } | { ok: false; reason: string };

/**
 * Equips a backpack item. Whatever it replaces goes back into the backpack. A
 * two-handed weapon also clears the off-hand; an off-hand clears a two-hander.
 */
export function equip(inv: Inventory, uid: string, level: number, target?: EquipSlot, classId?: string): EquipResult {
  const placed = inv.backpack.find((p) => p.loot.uid === uid);
  if (!placed) return { ok: false, reason: 'That item is not in the backpack' };
  const gear = placed.loot;
  if (gear.kind !== 'gear') return { ok: false, reason: 'Only gear can be equipped' };
  if (gear.levelReq > level) return { ok: false, reason: `Needs level ${gear.levelReq}` };

  const options = slotsForGear(gear, classId);
  if (options.length === 0) return { ok: false, reason: 'This item cannot be equipped' };
  if (target && !options.includes(target)) return { ok: false, reason: `Goes in ${options.join(' or ')}, not ${target}` };
  const slot = target ?? options.find((s) => !inv.equipped[s]) ?? options[0]!;

  // Check the move on a copy first, so a failure leaves the inventory untouched;
  // then make it on the real inventory, so every item keeps its identity.
  const dryRun = moveIntoSlot(structuredClone(inv), uid, gear.uid, slot, gear.twoHanded);
  if (!dryRun.ok) return dryRun;
  return moveIntoSlot(inv, uid, gear.uid, slot, gear.twoHanded);
}

/** A bow is two-handed, but a quiver still fits beside it (D2's arrows). */
export function isQuiver(gear: GearInstance | undefined): boolean {
  return gear?.baseId !== undefined && BASES[gear.baseId]?.look === 'quiver';
}

/** Whether a weapon and an off-hand can be worn together: always for a one-hander; a two-hander only with a quiver beside a bow. */
export function fitsBeside(main: GearInstance, off: GearInstance): boolean {
  if (!main.twoHanded) return true;
  return isQuiver(off) && main.baseId !== undefined && BASES[main.baseId]?.look === 'bow';
}

/** Whether a two-hander leaves the off-hand free for something (a bow leaves room for a quiver). */
export function leavesOffHand(main: GearInstance | undefined): boolean {
  return !main?.twoHanded || (main.baseId !== undefined && BASES[main.baseId]?.look === 'bow');
}

function moveIntoSlot(inv: Inventory, uid: string, gearUid: string, slot: EquipSlot, twoHanded: boolean): EquipResult {
  const gear = inv.backpack.find((p) => p.loot.uid === uid)?.loot;
  if (!gear || gear.kind !== 'gear' || gear.uid !== gearUid) return { ok: false, reason: 'That item is not in the backpack' };
  removeFromBackpack(inv, uid);
  const displaced: GearInstance[] = [];
  const current = inv.equipped[slot];
  if (current) displaced.push(current);
  delete inv.equipped[slot];
  if (twoHanded && inv.equipped.offHand && !fitsBeside(gear, inv.equipped.offHand)) {
    displaced.push(inv.equipped.offHand);
    delete inv.equipped.offHand;
  }
  if (slot === 'offHand' && inv.equipped.mainHand && !fitsBeside(inv.equipped.mainHand, gear)) {
    displaced.push(inv.equipped.mainHand);
    delete inv.equipped.mainHand;
  }
  inv.equipped[slot] = gear;
  for (const item of displaced) {
    if (!addToBackpack(inv, item)) return { ok: false, reason: 'Not enough backpack space for what it replaces' };
  }
  return { ok: true };
}

export function unequip(inv: Inventory, slot: EquipSlot): EquipResult {
  const gear = inv.equipped[slot];
  if (!gear) return { ok: false, reason: 'Nothing equipped there' };
  if (!addToBackpack(inv, gear)) return { ok: false, reason: 'Not enough backpack space' };
  delete inv.equipped[slot];
  return { ok: true };
}

// ---------- relics ----------

export function setRelicSlots(inv: Inventory, uids: string[]): EquipResult {
  if (uids.length > RELIC_SLOTS) return { ok: false, reason: `Only ${RELIC_SLOTS} relic slots` };
  if (new Set(uids).size !== uids.length) return { ok: false, reason: 'A relic can only be slotted once' };
  for (const uid of uids) {
    const loot = inv.backpack.find((p) => p.loot.uid === uid)?.loot;
    if (!loot || loot.kind !== 'relic') return { ok: false, reason: 'Only relics from the backpack can be slotted' };
  }
  inv.relicSlots = [...uids];
  return { ok: true };
}

export function equippedGear(inv: Inventory): GearInstance[] {
  return EQUIP_SLOTS.flatMap((slot) => (inv.equipped[slot] ? [inv.equipped[slot]!] : []));
}

/** Charms in the backpack; their stats count while they're carried. */
export function backpackCharms(inv: Inventory): GearInstance[] {
  return inv.backpack.flatMap((p) => (p.loot.kind === 'gear' && p.loot.slot === 'charm' ? [p.loot] : []));
}
