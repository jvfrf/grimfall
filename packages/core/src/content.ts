/**
 * Loads the game's content from the data files in /data and turns it into Builds
 * the simulation can run. All content lives in data files, never in code.
 */
import basesJson from '../../../data/bases.json';
import buildsJson from '../../../data/builds.json';
import classesJson from '../../../data/classes.json';
import itemsJson from '../../../data/items.json';
import encountersJson from '../../../data/encounters.json';
import kingsJson from '../../../data/kings.json';
import zonesJson from '../../../data/zones.json';
import monstersJson from '../../../data/monsters.json';
import relicsJson from '../../../data/relics.json';
import setsJson from '../../../data/sets.json';
import twistsJson from '../../../data/twists.json';
import shopJson from '../../../data/shop.json';
import skinsJson from '../../../data/skins.json';
import gravecallerSkillsJson from '../../../data/skills/gravecaller.json';
import huntressSkillsJson from '../../../data/skills/huntress.json';
import pyromancerSkillsJson from '../../../data/skills/pyromancer.json';
import reaverSkillsJson from '../../../data/skills/reaver.json';
import shadowbladeSkillsJson from '../../../data/skills/shadowblade.json';
import templarSkillsJson from '../../../data/skills/templar.json';
import { compileSkills, type ClassSkills } from './skills.js';
import { emptyStats } from './stats.js';
import type { Build, Item, Rarity, Relic, StatKey, Stats, Trigger } from './types.js';

interface ClassDef {
  name: string;
  base: Stats;
  perLevel: Partial<Stats>;
  /** The bases a starter chest's weapon is rolled from. Omitted: any weapon anyone can use. */
  starterWeapons?: string[];
}

interface MonsterDef {
  id: string;
  name: string;
  kind: 'mob' | 'boss' | 'elite' | 'summon';
  level: number;
  /** Takes extra holy damage. */
  undead?: boolean;
  traits?: string[];
  stats: Partial<Stats>;
  triggers?: Trigger[];
}

interface EncounterDef {
  id: string;
  name: string;
  kind: 'pack';
  /** Monster ids; repeat an id for several of the same monster. 2–4 members. */
  members: string[];
  /**
   * Multiplies each member's life and damage (default 1). Lets a pack use monsters that are full fights on their own
   * (packs are otherwise built from weak monsters such as Fallen Runts).
   */
  scale?: number;
}

interface BuildDef {
  id: string;
  name: string;
  classId: string;
  level: number;
  items: string[];
  relics: string[];
  skills?: Record<string, number>;
}

export const ITEMS: Record<string, Item> = indexById(itemsJson as unknown as Item[]);
export const RELICS: Record<string, Relic> = indexById(relicsJson as unknown as Relic[]);
export const CLASSES: Record<string, ClassDef> = classesJson as unknown as Record<string, ClassDef>;
export const MONSTERS: Record<string, MonsterDef> = indexById(monstersJson as unknown as MonsterDef[]);
export const BUILD_DEFS: Record<string, BuildDef> = indexById(buildsJson as unknown as BuildDef[]);
export const ENCOUNTERS: Record<string, EncounterDef> = indexById(encountersJson as unknown as EncounterDef[]);

export interface ZoneDef {
  id: string;
  name: string;
  stage: 'outer' | 'depths';
  /** Single monsters or packs that can appear in this zone's mob rounds. */
  mobs: ({ monster: string } | { pack: string })[];
  bosses?: string[];
  elites?: string[];
}
export const ZONES: Record<string, ZoneDef> = indexById(zonesJson as unknown as ZoneDef[]);

export type ThroneTier = 'pretender' | 'challenger' | 'king';
/** A season's twist (data/twists.json). */
export interface Twist {
  name: string;
  text: string;
  /** Multiplies how often chest loot rolls each rarity. */
  rarity?: Partial<Record<Rarity, number>>;
  /** Every sparkle above Dull this much likelier (relative). */
  sparkle?: number;
}

export const TWISTS = Object.fromEntries(Object.entries(twistsJson).filter(([id]) => !id.startsWith('_'))) as unknown as Record<string, Twist>;

/** A title in the Ash shop (data/shop.json). */
export interface ShopTitle {
  name: string;
  price: number;
  needs?: 'crown' | 'hardcoreCrown';
}

export const SHOP_TITLES = shopJson.titles as Record<string, ShopTitle>;

/** A colour filter (CSS and Pixi alike): sepia 0-1, hue in degrees, saturate/brightness/contrast as multipliers. */
export interface ColourFilter {
  sepia?: number;
  hue?: number;
  saturate?: number;
  brightness?: number;
  contrast?: number;
}

/** A cosmetic in the Ash shop (data/shop.json), worn one per kind. */
export interface Cosmetic {
  kind: 'dye' | 'fire' | 'chest' | 'banner';
  name: string;
  price: number;
  needs?: 'crown' | 'hardcoreCrown';
  text: string;
  /** dye, fire */
  filter?: ColourFilter;
  /** chest: wood top and bottom, iron bands, lock, rim */
  colors?: { top: string; bottom: string; band: string; lock: string; rim: string };
  /** banner: field and charge colours, and the charge */
  banner?: { field: string; charge: string; sign: string };
}

export const COSMETICS = (shopJson as unknown as { cosmetics: Record<string, Cosmetic> }).cosmetics;
export const COSMETIC_KINDS = ['dye', 'fire', 'chest', 'banner'] as const;

/** A skin (data/skins.json): a class's whole look, sold for Ash once rendered (forSale). */
export interface Skin {
  name: string;
  class: string;
  price: number;
  needs?: 'crown' | 'hardcoreCrown';
  forSale: boolean;
  /** what it looks like (written into its re-render prompts) */
  look?: string;
  light?: string;
  medium?: string;
  heavy?: string;
  weapon?: string;
  palette?: string[];
}

export const SKINS = Object.fromEntries(Object.entries(skinsJson).filter(([id]) => !id.startsWith('_'))) as unknown as Record<string, Skin>;

export const DEV_KINGS = kingsJson as unknown as Record<ThroneTier, { level: number; builds: string[] }>;

/** How much tougher a monster gets per level above its own (and weaker below). */
export const MONSTER_LEVEL_SCALING = 0.7;
/**
 * Extra strength for ordinary monsters (mobs, pack members and summons) from
 * level MONSTER_POWER_FROM on: multiplies their life and damage. Early rounds
 * stay gentle; bosses and the elite are tuned on their own, and Kings are
 * player-style builds. The difficulty dial for the later rounds between bosses.
 */
export const MONSTER_POWER = 1.12;
export const MONSTER_POWER_FROM = 6;
const SCALED_STATS: StatKey[] = ['maxHp', 'minDamage', 'maxDamage', 'fireDamage', 'coldDamage', 'lightningDamage', 'poisonDamage', 'thorns'];
export const SKILL_TREES: Record<string, ClassSkills> = {
  reaver: reaverSkillsJson as unknown as ClassSkills,
  huntress: huntressSkillsJson as unknown as ClassSkills,
  pyromancer: pyromancerSkillsJson as unknown as ClassSkills,
  gravecaller: gravecallerSkillsJson as unknown as ClassSkills,
  templar: templarSkillsJson as unknown as ClassSkills,
  shadowblade: shadowbladeSkillsJson as unknown as ClassSkills,
};

function indexById<T extends { id: string }>(list: T[]): Record<string, T> {
  const out: Record<string, T> = {};
  for (const entry of list) {
    if (out[entry.id]) throw new Error(`Duplicate content id: ${entry.id}`);
    out[entry.id] = entry;
  }
  return out;
}

/** A class's base stats at a given level. */
/** Every class's own resistance to fire, cold, lightning and poison: 1.5% per level, at most 30%. */
export const CLASS_RESIST_PER_LEVEL = 1.5;
export const CLASS_RESIST_MAX = 30;

export function classStats(classId: string, level: number): Stats {
  const def = CLASSES[classId];
  if (!def) throw new Error(`Unknown class: ${classId}`);
  const stats: Stats = { ...emptyStats(), ...def.base };
  for (const [key, perLevel] of Object.entries(def.perLevel) as [StatKey, number][]) {
    stats[key] += perLevel * (level - 1);
  }
  // Every class toughens against the elements with level, so elemental damage isn't far ahead of
  // physical (which armor cuts) when players fight players. Gear and runes add the rest.
  const res = Math.min(CLASS_RESIST_MAX, Math.floor(level * CLASS_RESIST_PER_LEVEL));
  for (const key of ['fireResist', 'coldResist', 'lightningResist', 'poisonResist'] as const) stats[key] += res;
  return stats;
}

/** A plain white item straight from a base (`base:short_bow` in a build's item list). */
function plainItem(baseId: string): Item | undefined {
  const base = (basesJson as unknown as { id: string; name: string; slot: Item['slot']; levelReq: number; stats: Item['stats'] }[]).find((b) => b.id === baseId);
  if (!base) return undefined;
  return { id: `base:${base.id}`, baseId: base.id, name: base.name, slot: base.slot, rarity: 'common', levelReq: base.levelReq, tags: [], stats: { ...base.stats } };
}

/** A fixed design (unique, set piece, Corrupted) as worn: made on a base, it adds the base's own stats. */
export function fixedItem(id: string): Item | undefined {
  const item = ITEMS[id];
  if (!item?.base) return item;
  const base = plainItem(item.base);
  if (!base) throw new Error(`${item.name} is made on an unknown base: ${item.base}`);
  const stats: Partial<Stats> = { ...base.stats };
  for (const [key, value] of Object.entries(item.stats) as [StatKey, number][]) stats[key] = Math.round(((stats[key] ?? 0) + value) * 100) / 100;
  return { ...item, baseId: item.base, stats };
}

/** Builds a player Build from item and relic ids (`base:<id>` for a plain item of a base). Checks level requirements. */
export function playerBuild(def: Omit<BuildDef, 'id'>): Build {
  const items = def.items.map((id) => {
    const item = id.startsWith('base:') ? plainItem(id.slice(5)) : fixedItem(id);
    if (!item) throw new Error(`Unknown item: ${id}`);
    if (item.levelReq > def.level) {
      throw new Error(`${item.name} needs level ${item.levelReq}; ${def.name} is level ${def.level}`);
    }
    return item;
  });
  const relics = def.relics.map((id) => {
    const relic = RELICS[id];
    if (!relic) throw new Error(`Unknown relic: ${id}`);
    return relic;
  });
  if (relics.length > 3) throw new Error(`${def.name} has more than 3 relics`);
  const skills = def.skills ?? {};
  const tree = SKILL_TREES[def.classId];
  if (Object.keys(skills).length > 0 && !tree) throw new Error(`No skill tree for class ${def.classId}`);
  const sets = setBonusItems(items);
  const skillItems = tree ? compileSkills(tree, skills, def.level, skillBonuses([...items, ...sets])) : [];
  return {
    name: def.name,
    classId: def.classId,
    level: def.level,
    base: classStats(def.classId, def.level),
    items: [...skillItems, ...items, ...sets],
    relics,
    skills,
  };
}

/** One of the example builds in data/builds.json. */
export function exampleBuild(id: string): Build {
  const def = BUILD_DEFS[id];
  if (!def) throw new Error(`Unknown build: ${id}`);
  return playerBuild(def);
}

/**
 * A monster as a Build. Its triggers ride on a hidden "Traits" item; summons are
 * resolved to real monsters. Pass `level` to scale it to the round it appears in.
 */
export function monsterBuild(id: string, summoning: string[] = [], level?: number): Build {
  const def = MONSTERS[id];
  if (!def) throw new Error(`Unknown monster: ${id}`);
  if (summoning.includes(id)) throw new Error(`Summon loop: ${[...summoning, id].join(' → ')}`);
  const base: Stats = { ...emptyStats(), critMultiplier: 150, attackSpeed: 1, ...def.stats };
  const atLevel = level ?? def.level;
  const levelFactor = atLevel === def.level ? 1 : (1 + MONSTER_LEVEL_SCALING * (atLevel - 1)) / (1 + MONSTER_LEVEL_SCALING * (def.level - 1));
  const ordinary = def.kind !== 'boss' && def.kind !== 'elite';
  const factor = levelFactor * (ordinary && atLevel >= MONSTER_POWER_FROM ? MONSTER_POWER : 1);
  if (factor !== 1) for (const key of SCALED_STATS) base[key] = Math.round(base[key] * factor * 10) / 10;
  const triggers: Trigger[] = (def.triggers ?? []).map((trigger) =>
    trigger.effect.do === 'summon'
      ? { ...trigger, effect: { ...trigger.effect, build: monsterBuild(trigger.effect.monster, [...summoning, id]) } }
      : trigger,
  );
  const items: Item[] = triggers.length
    ? [{ id: `${def.id}_traits`, name: def.name, slot: 'amulet', rarity: 'common', levelReq: 0, tags: [], stats: {}, triggers }]
    : [];
  return { name: def.name, classId: 'monster', level: atLevel, base, items, relics: [], monsterId: def.id, ...(def.undead ? { undead: true } : {}) };
}

/** A pack from data/encounters.json, as a list of monster Builds, optionally scaled to a level. */
export function encounter(id: string, level?: number): Build[] {
  const def = ENCOUNTERS[id];
  if (!def) throw new Error(`Unknown encounter: ${id}`);
  if (def.members.length < 2 || def.members.length > 4) throw new Error(`${def.name} needs 2–4 members`);
  const builds = def.members.map((monsterId) => monsterBuild(monsterId, [], level));
  if (def.scale && def.scale !== 1)
    for (const b of builds) for (const key of SCALED_STATS) b.base[key] = Math.round(b.base[key] * def.scale * 10) / 10;
  return builds;
}

/** What a pack is called in the schedule: "3 × Fallen Runt" when the members match, the pack's own name otherwise. */
export function packName(id: string): string {
  const def = ENCOUNTERS[id];
  if (!def) return id;
  const first = MONSTERS[def.members[0]!]?.name ?? def.members[0]!;
  return def.members.every((m) => m === def.members[0]) ? `${def.members.length} × ${first}` : def.name;
}

/**
 * One of the example builds at another level (used for the dev-made Kings).
 * Points gained beyond the build's own go into general skills, so a higher-level King isn't wasting them.
 */
export function exampleBuildAtLevel(id: string, level: number): Build {
  const def = BUILD_DEFS[id];
  if (!def) throw new Error(`Unknown build: ${id}`);
  const skills = { ...(def.skills ?? {}) };
  let spare = level - Object.values(skills).reduce((sum, r) => sum + r, 0);
  // Spare points: the Reaver's go to his sturdy basics; other classes rank up the skills the build already has.
  const fillers = def.classId === 'reaver' ? ['toughness', 'brute_force', 'iron_skin', 'frenzy'] : Object.keys(skills);
  for (const filler of fillers) {
    while (spare > 0 && (skills[filler] ?? 0) < 5) {
      skills[filler] = (skills[filler] ?? 0) + 1;
      spare--;
    }
  }
  return playerBuild({ ...def, level, skills });
}

/** The monster's traits as shown in the boss preview (empty for ordinary mobs). */
export function monsterTraits(id: string): string[] {
  return MONSTERS[id]?.traits ?? [];
}

// ---------- sets ----------

export interface SetBonus {
  /** Worn pieces needed. */
  pieces: number;
  stats?: Partial<Stats>;
  triggers?: Trigger[];
  rules?: Item['rules'];
  plusSkills?: Record<string, number>;
}

export interface SetDef {
  id: string;
  name: string;
  /** Set for a class's own set. */
  classId?: string;
  /** Piece ids (fixed designs in data/items.json with rarity 'set'). */
  pieces: string[];
  bonuses: SetBonus[];
}

export const SETS: Record<string, SetDef> = Object.fromEntries((setsJson as unknown as SetDef[]).map((s) => [s.id, s]));

/** How many different pieces of each set the items include. */
export function setPiecesWorn(items: readonly Pick<Item, 'set' | 'id' | 'name'>[]): Map<string, Set<string>> {
  const worn = new Map<string, Set<string>>();
  for (const item of items) {
    if (!item.set) continue;
    const pieces = worn.get(item.set) ?? new Set<string>();
    pieces.add(item.name);
    worn.set(item.set, pieces);
  }
  return worn;
}

/** The set bonuses earned by the worn items, each as an item the simulation adds up like any other. */
export function setBonusItems(items: readonly Item[]): Item[] {
  const out: Item[] = [];
  for (const [setId, pieces] of setPiecesWorn(items)) {
    const set = SETS[setId];
    if (!set) continue;
    for (const bonus of set.bonuses) {
      if (pieces.size < bonus.pieces) continue;
      out.push({
        id: `set_${setId}_${bonus.pieces}`,
        name: `${set.name} (${bonus.pieces} pieces)`,
        slot: 'skill',
        rarity: 'set',
        levelReq: 0,
        tags: [],
        stats: { ...(bonus.stats ?? {}) },
        ...(bonus.triggers ? { triggers: bonus.triggers } : {}),
        ...(bonus.rules ? { rules: bonus.rules } : {}),
        ...(bonus.plusSkills ? { plusSkills: bonus.plusSkills } : {}),
      });
    }
  }
  return out;
}

/** Extra skill ranks from the items, by tree id or 'all'. */
export function skillBonuses(items: readonly Item[]): Record<string, number> {
  const out: Record<string, number> = {};
  for (const item of items) for (const [tree, n] of Object.entries(item.plusSkills ?? {})) out[tree] = (out[tree] ?? 0) + n;
  return out;
}
