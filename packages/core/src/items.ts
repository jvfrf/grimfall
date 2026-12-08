/**
 * Item generation. Loot is built from a base (Short Sword, Chain Mail…) plus
 * rolled affixes (prefixes and suffixes), D2-style. Uniques and Corrupted items
 * are fixed designs from data/items.json. Everything is driven by a seeded Rng,
 * so a run replays identically from its seed.
 */
import affixesJson from '../../../data/affixes.json';
import basesJson from '../../../data/bases.json';
import runesJson from '../../../data/runes.json';
import runewordsJson from '../../../data/runewords.json';
import scrollsJson from '../../../data/scrolls.json';
import { ITEMS, RELICS, SETS } from './content.js';
import { Rng } from './rng.js';
import { powReal } from './detmath.js';
import type { Item, Rarity, Slot, StatKey, Stats, Tag, Trigger, TriggerEffect, TriggerWhen } from './types.js';

export interface BaseDef {
  id: string;
  name: string;
  slot: Slot;
  /** Width × height in backpack squares. */
  size: [number, number];
  levelReq: number;
  twoHanded?: boolean;
  maxSockets: number;
  /** How it shows on the fighter. Body armour: the class's sprite tier (light, medium, heavy).
   * Weapons: what the hero swings (axe, sword, dagger, great_axe, maul). Shields: buckler, kite, tower. */
  look?: string;
  /** Class-only bases (bows, staves, katars…) drop only for these classes. Omitted = anyone. */
  classes?: string[];
  /** Charms: rolled affix values are scaled by this (small 0.4, large 0.7, grand 1). */
  affixScale?: number;
  stats: Partial<Stats>;
}

export interface AffixDef {
  id: string;
  name: string;
  kind: 'prefix' | 'suffix';
  levelReq: number;
  slots: Slot[];
  tags: Tag[];
  /** Each stat rolls between [min, max]. Whole-number bounds roll whole numbers. */
  stats?: Partial<Record<StatKey, [number, number]>>;
  /** A trigger whose number (damage, %, stacks or buff amount) rolls between `roll`. */
  trigger?: { when: TriggerWhen; effect: TriggerEffect; text: string; roll: [number, number] };
  /** Only on bases with one of these looks (range on bows and quivers, say). Omitted = any base of the slots. */
  looks?: string[];
  /** How often it rolls compared with others (default 10), like D2's affix frequency: niche affixes roll less. */
  weight?: number;
}

/** One rolled affix on an item, kept so tooltips can show what rolled. */
export interface AffixRoll {
  id: string;
  name: string;
  kind: 'prefix' | 'suffix';
  stats: Partial<Stats>;
  trigger?: Trigger;
}

/** A piece of gear that exists in a run: a base plus whatever rolled on it. */
export interface GearInstance {
  kind: 'gear';
  uid: string;
  name: string;
  /** For magic and rare items, the base's name ("Short Sword"), shown under the item's name. */
  baseName: string;
  baseId?: string;
  /** Set for uniques and Corrupted items: the fixed design in data/items.json. */
  fixedId?: string;
  slot: Slot;
  rarity: Rarity;
  levelReq: number;
  itemLevel: number;
  size: [number, number];
  twoHanded: boolean;
  /** The base's own stats; always active. */
  baseStats: Partial<Stats>;
  affixes: AffixRoll[];
  tags: Tag[];
  sockets: number;
  /** Rune ids in socket order. */
  runes: string[];
  /** Set when the runes complete a runeword; the item takes the runeword's name. */
  runeword?: string;
  /** Rare and better drop unidentified: their affixes don't work until identified at the Seer. */
  identified: boolean;
  /** Empower ranks from the Seer: +1 to each of the item's stats per rank. */
  empower: number;
  /** Gold the merchant pays for it. */
  value: number;
}

/** A relic carried in the backpack (1×1). Three can be slotted for a fight. */
export interface RelicInstance {
  kind: 'relic';
  uid: string;
  relicId: string;
  name: string;
  size: [1, 1];
  value: number;
}

/** A rune carried in the backpack (1×1), waiting to be socketed. */
export interface RuneInstance {
  kind: 'rune';
  uid: string;
  runeId: string;
  name: string;
  size: [1, 1];
  value: number;
}

/** An Empower scroll carried in the backpack (1×1): drop it on a fitting item to empower it. */
export interface ScrollInstance {
  kind: 'scroll';
  uid: string;
  /** 'protection' (armour pieces, shields) or 'destruction' (weapons). */
  family: ScrollFamily;
  /** Empower levels it adds: 1, 2 or 3. */
  power: number;
  name: string;
  size: [1, 1];
  value: number;
}

export type Loot = GearInstance | RelicInstance | RuneInstance | ScrollInstance;

// ---------- Empower scrolls ----------

export type ScrollFamily = 'protection' | 'destruction';

interface ScrollsData {
  families: Record<ScrollFamily, { name: string; band: string; slots: Slot[]; fits: string }>;
  powers: { power: number; value: number; weights: number[] }[];
  chestChance: number[];
  success: { upTo: number; chance: number }[];
}

export const SCROLLS = scrollsJson as unknown as ScrollsData;

export function makeScroll(family: ScrollFamily, power: number, uid: string): ScrollInstance {
  const def = SCROLLS.families[family];
  const value = SCROLLS.powers.find((p) => p.power === power)?.value ?? 10;
  return { kind: 'scroll', uid, family, power, name: `${def.name} +${power}`, size: [1, 1], value };
}

/** Which scroll family empowers an item in this slot, if any (rings, amulets and charms can't be empowered). */
export function scrollFamilyFor(slot: Slot): ScrollFamily | null {
  for (const [family, def] of Object.entries(SCROLLS.families) as [ScrollFamily, ScrollsData['families'][ScrollFamily]][]) {
    if (def.slots.includes(slot)) return family;
  }
  return null;
}

/** The chance that an Empower attempt succeeds, by the level it would reach. */
export function empowerChance(level: number): number {
  return SCROLLS.success.find((s) => level <= s.upTo)?.chance ?? SCROLLS.success[SCROLLS.success.length - 1]!.chance;
}

/** Chance that an item of this rarity rolls sockets (rarer items more often), and how many it leans to. */
export const SOCKET_CHANCE: Partial<Record<Rarity, number>> = { common: 0.3, magic: 0.45, rare: 0.6, unique: 0.6, set: 0.6, corrupted: 0.6 };

/** A rune's bonus depends on what it sits in: a weapon, or armor (body armor, helm, shield). */
export type SocketCategory = 'weapon' | 'armor';

export interface RuneDef {
  id: string;
  name: string;
  levelReq: number;
  weapon: Partial<Stats>;
  armor: Partial<Stats>;
  /** A line of lore that hints at the runeword the rune belongs to. */
  lore?: string;
}

export interface RunewordDef {
  id: string;
  name: string;
  category: SocketCategory;
  /** Rune ids, in order. The item needs exactly this many sockets. */
  runes: string[];
  levelReq: number;
  stats: Partial<Stats>;
  triggers?: Trigger[];
  /** Rules it bends, like a unique's (see Rule). */
  rules?: Item['rules'];
}

export const RUNES: Record<string, RuneDef> = Object.fromEntries((runesJson as unknown as RuneDef[]).map((r) => [r.id, r]));
export const RUNEWORDS: Record<string, RunewordDef> = Object.fromEntries((runewordsJson as unknown as RunewordDef[]).map((r) => [r.id, r]));

export function socketCategory(slot: Slot): SocketCategory | null {
  if (slot === 'mainHand') return 'weapon';
  if (slot === 'armor' || slot === 'helm' || slot === 'offHand') return 'armor';
  return null;
}

export function makeRune(runeId: string, uid: string): RuneInstance {
  const rune = RUNES[runeId];
  if (!rune) throw new Error(`Unknown rune: ${runeId}`);
  return { kind: 'rune', uid, runeId, name: `${rune.name} Rune`, size: [1, 1], value: 6 + 3 * rune.levelReq };
}

export const BASES: Record<string, BaseDef> = Object.fromEntries((basesJson as unknown as BaseDef[]).map((b) => [b.id, b]));
export const AFFIXES: AffixDef[] = affixesJson as unknown as AffixDef[];

/** Default backpack size for fixed items, by slot. */
const SLOT_SIZE: Record<Slot, [number, number]> = {
  skill: [1, 1],
  charm: [1, 1],
  mainHand: [1, 3],
  offHand: [2, 2],
  helm: [2, 2],
  armor: [2, 3],
  gloves: [2, 2],
  belt: [2, 1],
  boots: [2, 2],
  ring: [1, 1],
  amulet: [1, 1],
};

const RARE_FIRST = ['Grim', 'Blood', 'Bone', 'Doom', 'Ash', 'Grave', 'Rot', 'Storm', 'Dread', 'Gloom', 'Corpse', 'Pyre'];
const RARE_SECOND = ['Bite', 'Shell', 'Grasp', 'Ward', 'Fang', 'Coil', 'Mark', 'Veil', 'Spire', 'Hide', 'Song', 'Brand'];

const BASE_VALUE: Record<Rarity, number> = { common: 4, magic: 12, rare: 30, set: 60, unique: 80, corrupted: 70 };

/** Everything needed to roll one item. */
export interface ItemRoll {
  /** Highest level of base and affixes that may appear. */
  itemLevel: number;
  rarity: Rarity;
  /** Restrict to one slot (for example, a guaranteed weapon). */
  slot?: Slot;
  /** The class it drops for: class-only bases appear only for their class (and never when this is omitted). */
  classId?: string;
  /** Restrict to these bases (a class's starter weapons). */
  baseIds?: string[];
  uid: string;
}

/** Whether a class can find (and use) a base. */
export function baseFitsClass(base: BaseDef, classId: string | undefined): boolean {
  return !base.classes || (classId !== undefined && base.classes.includes(classId));
}

/** Rolls one piece of gear. Uniques and Corrupted fall back to rare when none fit the item level. */
/**
 * Gear keeps growing in endless runs: past ITEM_GROWTH_FROM, an item's flat
 * stats (damage, armor, life, thorns, added elemental damage) rise by
 * ITEM_LEVEL_GROWTH per item level. Percentages (crit, block, resists, attack
 * speed and the like) don't grow. Such items require their item level minus 2.
 */
export const ITEM_GROWTH_FROM = 12;
export const ITEM_LEVEL_GROWTH = 0.06;
const GROWING_STATS: StatKey[] = ['minDamage', 'maxDamage', 'armor', 'maxHp', 'thorns', 'fireDamage', 'coldDamage', 'lightningDamage', 'poisonDamage'];

export function itemGrowth(itemLevel: number): number {
  return itemLevel > ITEM_GROWTH_FROM ? 1 + ITEM_LEVEL_GROWTH * (itemLevel - ITEM_GROWTH_FROM) : 1;
}

function grow(stats: Partial<Stats>, factor: number): Partial<Stats> {
  if (factor === 1) return stats;
  const out: Partial<Stats> = { ...stats };
  for (const key of GROWING_STATS) {
    const value = out[key];
    if (value) out[key] = Math.round(value * factor);
  }
  return out;
}

/** Applies item-level growth to a freshly made item (no-op at item level 12 and below). */
function applyGrowth(gear: GearInstance): GearInstance {
  const factor = itemGrowth(gear.itemLevel);
  if (factor === 1) return gear;
  gear.baseStats = grow(gear.baseStats, factor);
  gear.affixes = gear.affixes.map((a) => ({ ...a, stats: grow(a.stats, factor) }));
  gear.levelReq = Math.max(gear.levelReq, gear.itemLevel - 2);
  return gear;
}

export function generateGear(rng: Rng, roll: ItemRoll): GearInstance {
  if (roll.rarity === 'unique' || roll.rarity === 'corrupted' || roll.rarity === 'set') {
    const fixed = Object.values(ITEMS).filter(
      (item) =>
        item.rarity === roll.rarity &&
        item.levelReq <= roll.itemLevel &&
        (!roll.slot || item.slot === roll.slot) &&
        fixedFitsClass(item, roll.classId) &&
        (!roll.baseIds || (item.base !== undefined && roll.baseIds.includes(item.base))),
    );
    if (fixed.length > 0) return applyGrowth(fromFixed(pick(rng, fixed), roll.uid, roll.itemLevel));
    return generateGear(rng, { ...roll, rarity: 'rare' });
  }

  const bases = Object.values(BASES).filter(
    (b) =>
      b.levelReq <= roll.itemLevel &&
      (!roll.slot || b.slot === roll.slot) &&
      (roll.baseIds ? roll.baseIds.includes(b.id) : baseFitsClass(b, roll.classId)),
  );
  if (bases.length === 0) throw new Error(`No base fits item level ${roll.itemLevel}${roll.slot ? ` and slot ${roll.slot}` : ''}`);
  const base = pick(rng, bases);

  // Charms are always magic, like D2.
  const rarity: Rarity = base.slot === 'charm' ? 'magic' : roll.rarity;
  const affixes: AffixRoll[] = [];
  const affixCount = rarity === 'magic' ? (rng.chance(0.5) ? 2 : 1) : rarity === 'rare' ? 3 + Math.floor(rng.next() * 3) : 0;
  const maxPerKind = rarity === 'magic' ? 1 : 3;
  const pool = AFFIXES.filter(
    (a) => a.levelReq <= roll.itemLevel && a.slots.includes(base.slot) && (!a.looks || (base.look !== undefined && a.looks.includes(base.look))),
  );
  const used = new Set<string>();
  for (let i = 0; i < affixCount; i++) {
    const options = pool.filter(
      (a) => !used.has(a.id) && affixes.filter((x) => x.kind === a.kind).length < maxPerKind,
    );
    if (options.length === 0) break;
    const def = pickWeighted(rng, options, (a) => a.weight ?? 10);
    used.add(def.id);
    affixes.push(rollAffix(rng, def, base.affixScale ?? 1));
  }

  // Rarer items roll sockets more often, and lean towards more of them.
  const socketLean = rarity === 'rare' ? 0.55 : rarity === 'magic' ? 0.8 : 1;
  const sockets =
    base.maxSockets > 0 && rng.chance(SOCKET_CHANCE[rarity] ?? 0) ? 1 + Math.min(base.maxSockets - 1, Math.floor(powReal(rng.next(), socketLean) * base.maxSockets)) : 0;
  const levelReq = Math.max(base.levelReq, ...affixes.map((a) => AFFIXES.find((d) => d.id === a.id)?.levelReq ?? 1));
  const tags = [...new Set(affixes.flatMap((a) => AFFIXES.find((d) => d.id === a.id)?.tags ?? []))];

  let name = base.name;
  if (rarity === 'magic') {
    const prefix = affixes.find((a) => a.kind === 'prefix');
    const suffix = affixes.find((a) => a.kind === 'suffix');
    name = [prefix?.name, base.name, suffix?.name].filter(Boolean).join(' ');
  } else if (rarity === 'rare') {
    name = `${pick(rng, RARE_FIRST)} ${pick(rng, RARE_SECOND)}`;
  }

  return applyGrowth({
    kind: 'gear',
    uid: roll.uid,
    name,
    baseName: base.name,
    baseId: base.id,
    slot: base.slot,
    rarity,
    levelReq,
    itemLevel: roll.itemLevel,
    size: base.size,
    twoHanded: base.twoHanded === true,
    baseStats: { ...base.stats },
    affixes,
    tags,
    sockets,
    runes: [],
    identified: rarity === 'common' || rarity === 'magic',
    empower: 0,
    value: Math.round(BASE_VALUE[rarity] * (1 + roll.itemLevel / 10)),
  });
}

/** Whether a class can find a fixed design: one made on a class-only base drops only for that class. */
export function fixedFitsClass(item: Item, classId: string | undefined): boolean {
  const base = item.base ? BASES[item.base] : undefined;
  if (base && !baseFitsClass(base, classId)) return false;
  const only = item.classes ?? (item.set ? SETS[item.set]?.classId && [SETS[item.set]!.classId!] : undefined);
  return !only || (classId !== undefined && only.includes(classId));
}

/**
 * A unique, set piece or Corrupted design as an instance. Made on a base, it has the base's damage or armor,
 * size and look, and its own stats count as one fixed affix; without a base its stats are all it has.
 */
export function fromFixed(item: Item, uid: string, itemLevel = item.levelReq): GearInstance {
  const base = item.base ? BASES[item.base] : undefined;
  return {
    kind: 'gear',
    uid,
    name: item.name,
    baseName: base?.name ?? item.name,
    ...(base ? { baseId: base.id } : {}),
    fixedId: item.id,
    slot: item.slot,
    rarity: item.rarity,
    levelReq: item.levelReq,
    itemLevel,
    size: base?.size ?? SLOT_SIZE[item.slot],
    twoHanded: base?.twoHanded === true,
    baseStats: base ? { ...base.stats } : {},
    affixes: [{ id: item.id, name: item.name, kind: 'prefix', stats: { ...item.stats }, trigger: item.triggers?.[0] }, ...(item.triggers ?? []).slice(1).map((trigger, i) => ({ id: `${item.id}_${i + 1}`, name: item.name, kind: 'suffix' as const, stats: {}, trigger }))],
    tags: item.tags,
    sockets: 0,
    runes: [],
    identified: item.rarity === 'common' || item.rarity === 'magic',
    empower: 0,
    value: Math.round(BASE_VALUE[item.rarity] * (1 + itemLevel / 10)),
  };
}

// Sets and skill bonuses live in content.ts (example builds need them too); re-exported here.
export { SETS, setBonusItems, setPiecesWorn, skillBonuses, type SetBonus, type SetDef } from './content.js';

export function makeRelic(relicId: string, uid: string): RelicInstance {
  const relic = RELICS[relicId];
  if (!relic) throw new Error(`Unknown relic: ${relicId}`);
  return { kind: 'relic', uid, relicId, name: relic.name, size: [1, 1], value: 15 };
}

/** The item's working stats: base stats, affixes once identified, socketed runes, a completed runeword, and Empower. */
export function gearStats(gear: GearInstance): Partial<Stats> {
  const total: Partial<Stats> = { ...gear.baseStats };
  const add = (stats: Partial<Stats>): void => {
    for (const [key, value] of Object.entries(stats) as [StatKey, number][]) total[key] = round2((total[key] ?? 0) + value);
  };
  if (gear.identified) for (const affix of gear.affixes) add(affix.stats);
  const category = socketCategory(gear.slot);
  if (category) for (const runeId of gear.runes ?? []) add(RUNES[runeId]?.[category] ?? {});
  if (gear.runeword) add(RUNEWORDS[gear.runeword]?.stats ?? {});
  if (gear.empower > 0) {
    // Empower grows the item's own stats (its base and its affixes, not runes or a runeword): +1 per
    // level to flat stats and percentage points; attack speed is a decimal stat, so +0.01 (1%) per level.
    const own = new Set<StatKey>(Object.keys(gear.baseStats) as StatKey[]);
    if (gear.identified) for (const affix of gear.affixes) for (const key of Object.keys(affix.stats) as StatKey[]) own.add(key);
    for (const key of own) {
      const step = key === 'attackSpeed' ? 0.01 : 1;
      if ((total[key] ?? 0) > 0) total[key] = round2((total[key] ?? 0) + step * gear.empower);
    }
  }
  return total;
}

/** The item as the combat simulation sees it. */
export function gearToItem(gear: GearInstance): Item {
  const triggers = [
    ...(gear.identified ? gear.affixes.flatMap((a) => (a.trigger ? [a.trigger] : [])) : []),
    ...(gear.runeword ? (RUNEWORDS[gear.runeword]?.triggers ?? []) : []),
  ];
  const fixed = gear.fixedId ? ITEMS[gear.fixedId] : undefined;
  // A fixed design's rules, skill bonuses and set only work once identified, like its stats.
  const special = fixed && gear.identified ? fixed : undefined;
  return {
    id: gear.uid,
    baseId: gear.baseId,
    name: gear.name,
    slot: gear.slot,
    rarity: gear.rarity,
    levelReq: gear.levelReq,
    tags: gear.tags,
    stats: gearStats(gear),
    triggers,
    ...(special?.rules || (gear.runeword && RUNEWORDS[gear.runeword]?.rules)
      ? { rules: [...(special?.rules ?? []), ...((gear.runeword && RUNEWORDS[gear.runeword]?.rules) || [])] }
      : {}),
    ...(special?.plusSkills ? { plusSkills: special.plusSkills } : {}),
    ...(special?.set ? { set: special.set } : {}),
  };
}

function rollAffix(rng: Rng, def: AffixDef, scale = 1): AffixRoll {
  const stats: Partial<Stats> = {};
  for (const [key, [min, max]] of Object.entries(def.stats ?? {}) as [StatKey, [number, number]][]) {
    const value = rollBetween(rng, min, max);
    // Scaled values keep their kind: whole numbers stay whole (at least 1), decimals keep 2 places.
    stats[key] = scale === 1 ? value : Number.isInteger(min) ? Math.max(1, Math.round(value * scale)) : round2(value * scale);
  }
  let trigger: Trigger | undefined;
  if (def.trigger) {
    const value = rollBetween(rng, def.trigger.roll[0], def.trigger.roll[1]);
    trigger = { when: def.trigger.when, effect: withValue(def.trigger.effect, value), text: def.trigger.text.replace('{value}', String(value)) };
  }
  return { id: def.id, name: def.name, kind: def.kind, stats, trigger };
}

/** The rolled number in a trigger's effect (heal %, damage, stacks, buff amount). */
function triggerValue(effect: TriggerEffect): number | undefined {
  switch (effect.do) {
    case 'damage':
    case 'buff':
      return effect.amount;
    case 'applyStatus':
      return effect.stacks;
    case 'heal':
    case 'barrier':
      return effect.percent;
    case 'curse':
      return effect.amount;
    default:
      return undefined;
  }
}

/**
 * Folds a second copy of the same affix into one: its stats add up, and a passive's number grows
 * (two "Below 40% HP: heal 9%/8% of max HP" become one "heal 17%"). Used by Absorb (user's rule,
 * 2026-12-04) so the same passive doesn't stack as separate copies.
 */
export function mergeAffix(into: AffixRoll, from: AffixRoll): void {
  for (const [key, value] of Object.entries(from.stats) as [StatKey, number][]) into.stats[key] = round2((into.stats[key] ?? 0) + value);
  if (into.trigger && from.trigger) {
    const total = round2((triggerValue(into.trigger.effect) ?? 0) + (triggerValue(from.trigger.effect) ?? 0));
    const def = AFFIXES.find((d) => d.id === into.id)?.trigger;
    into.trigger = {
      ...into.trigger,
      effect: withValue(into.trigger.effect, total),
      text: def ? def.text.replace('{value}', String(total)) : into.trigger.text,
    };
  } else if (from.trigger && !into.trigger) into.trigger = structuredClone(from.trigger);
}

/** Merges repeated copies of the same affix on an item (older saves could hold several). */
export function mergeDuplicateAffixes(gear: GearInstance): void {
  const merged: AffixRoll[] = [];
  for (const affix of gear.affixes) {
    const same = merged.find((m) => m.id === affix.id);
    if (same) mergeAffix(same, affix);
    else merged.push(affix);
  }
  gear.affixes = merged;
}

function withValue(effect: TriggerEffect, value: number): TriggerEffect {
  switch (effect.do) {
    case 'damage':
      return { ...effect, amount: value };
    case 'applyStatus':
      return { ...effect, stacks: value };
    case 'heal':
      return { ...effect, percent: value };
    case 'buff':
    case 'curse':
      return { ...effect, amount: value };
    case 'barrier':
      return { ...effect, percent: value };
    default:
      return effect;
  }
}

function rollBetween(rng: Rng, min: number, max: number): number {
  if (Number.isInteger(min) && Number.isInteger(max)) return min + Math.floor(rng.next() * (max - min + 1));
  return round2(rng.range(min, max));
}

/** Picks one entry, each with the chance its weight gives it. One draw from the Rng, like pick(). */
export function pickWeighted<T>(rng: Rng, list: readonly T[], weightOf: (item: T) => number): T {
  const total = list.reduce((sum, item) => sum + weightOf(item), 0);
  let roll = rng.next() * total;
  for (const item of list) {
    roll -= weightOf(item);
    if (roll < 0) return item;
  }
  return list[list.length - 1]!;
}

export function pick<T>(rng: Rng, list: readonly T[]): T {
  const item = list[Math.floor(rng.next() * list.length)];
  if (item === undefined) throw new Error('pick() from an empty list');
  return item;
}

function round2(n: number): number {
  return Math.round(n * 100) / 100;
}
