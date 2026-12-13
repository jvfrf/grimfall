/**
 * A run: pick a class, spend a skill point, open a starter chest, then climb 12
 * rounds with 3 soul stones. Every round you fight, gain a level and a skill
 * point, and choose 1 of 3 chests. The whole run is plain JSON (save it after
 * every round, resume anywhere) and every random roll comes from the run's seed.
 */
import hardcoreJson from '../../../data/hardcore.json';
import { BUILD_DEFS, CLASSES, DEV_KINGS, MONSTERS, RELICS, COSMETICS, SKILL_TREES, SKINS, TWISTS, ZONES, classStats, encounter, exampleBuildAtLevel, packName, monsterBuild, monsterTraits, type ThroneTier, type Twist } from './content.js';
import { backpackCharms, emptyInventory, equip, equippedGear, addToBackpack, removeFromBackpack, setRelicSlots, unequip, type EquipResult, type EquipSlot, type Inventory } from './inventory.js';
import { BASES, RUNES, RUNEWORDS, SCROLLS, generateGear, gearToItem, makeRelic, makeRune, makeScroll, mergeDuplicateAffixes, pick, setBonusItems, skillBonuses, type GearInstance, type Loot } from './items.js';
import { learnTornRecipe, pickHintTarget, socketRune, type Hints, type SocketResult } from './runes.js';
import type { MerchantState } from './camp.js';
import { Rng, seedFromString } from './rng.js';
import { MODIFIER_DATA, applyModifiers, modifierTraits, rollModifiers, uniqueName, type Rank } from './modifiers.js';
import { simulateFight, type Team } from './sim.js';
import { compileSkills, validateSkills } from './skills.js';
import type { Build, FightResult, Rarity } from './types.js';
import { powInt } from './detmath.js';
import kingsPoolJson from '../../../data/kings_pool.json';

/**
 * Runs are endless: the road repeats as cycles of ROUNDS rounds (mobs, a boss,
 * tougher mobs, an elite, then the throne), each tougher than the last. The run
 * ends when the last soul stone breaks; Kings grow stronger every cycle, so
 * every run ends eventually. There is no level cap.
 */
export const ROUNDS = 12;
export const START_SOUL_STONES = 3;
/**
 * How opponents outgrow the player after the first King (user's targets, 2026-12-04: a strong run
 * ends around round 15 and none gets past 20). Rounds 1–12 are as tuned. From round 13 every round
 * multiplies opponents' life and damage by LATE_GROWTH, on top of their level; past WALL_ROUND every
 * round multiplies them by WALL_GROWTH, so nothing survives long past it. Monsters fight at the
 * round's own level, so a new cycle no longer starts them back at level 1.
 */
export const LATE_GROWTH = 1.3;
export const WALL_ROUND = 20;
export const WALL_GROWTH = 3;

/** The life and damage multiplier for an opponent in a round (1 up to the first King). */
export function roundFactor(round: number): number {
  if (round <= ROUNDS) return 1;
  return powInt(LATE_GROWTH, Math.min(round, WALL_ROUND) - ROUNDS) * powInt(WALL_GROWTH, Math.max(0, round - WALL_ROUND));
}

/** A build with extra life (×(1+power)) and damage (+power×100% damage). */
export function empowerBuild(build: Build, power: number): Build {
  if (power <= 0) return build;
  return { ...build, base: { ...build.base, maxHp: Math.round(build.base.maxHp * (1 + power)), damageBonus: build.base.damageBonus + Math.round(power * 100) } };
}

/** How much stronger an opponent is than its level alone makes it. */
export function latePower(ref: OpponentRef): number {
  return roundFactor(ref.round) - 1;
}

/** Which cycle a round belongs to (rounds 1–12 are cycle 1). */
export function cycleOf(round: number): number {
  return Math.floor((round - 1) / ROUNDS) + 1;
}

/** A round's place in its cycle, 1–12. */
export function roundInCycle(round: number): number {
  return ((round - 1) % ROUNDS) + 1;
}

export type Role = 'mob' | 'pack' | 'boss' | 'elite' | ThroneTier;

export interface OpponentRef {
  round: number;
  role: Role;
  kind: 'monster' | 'pack' | 'king';
  id: string;
  name: string;
  level: number;
  /** Shown in the preview so the player can prepare. */
  traits: string[];
  /** The zone the fight is in (a zone id, or 'throne'), and the cycle. */
  zone?: string;
  cycle?: number;
  /** A champion pack or a unique monster (data/modifiers.json), and its modifiers. */
  rank?: Rank;
  mods?: string[];
  /**
   * Online throne rounds: the three builds on offer (scouting), and which one the player picked. Offline
   * throne rounds have neither and fight the dev-made King in `id`.
   */
  candidates?: ThroneCandidate[];
  picked?: number;
}

/**
 * A build on offer in an online throne round: a real player's, saved from a real run (a Pretender as it
 * entered round 10, a Challenger as it entered round 11, a King as it was crowned), or a dev-made King
 * filling in while there are too few players. The server picks them; the browser sees them without relics.
 */
export interface ThroneCandidate {
  /** The server's id; a dev-made King's is `dev:` and its id in the King pool. */
  id: string;
  /** Whose build it is, as shown ("The house" for a dev-made King). */
  owner: string;
  /** The owner's banner (an Ash shop cosmetic id in data/shop.json), if they fly one. */
  banner?: string;
  name: string;
  tier: ThroneTier;
  /** Always the round it is offered in (stage always matches). */
  round: number;
  parts: BuildParts;
  /** Kings only: crown jewels left (3 at the crowning; each lost defense shatters one) and Reign rating. */
  jewels?: number;
  reign?: number;
  defenses?: number;
  /** Relic ids the Eye of the Usurper has shown (the browser sees only these of its relics). */
  seen?: string[];
  /** Its owner's Renown level (real players' builds). */
  renown?: number;
}

export const DEV_PREFIX = 'dev:';

/** A build's name from its strongest skill tree, like the dev-made Kings' ("Bloodlust Reaver"). */
export function buildTitle(parts: Pick<BuildParts, 'classId' | 'skills'>): string {
  const tree = SKILL_TREES[parts.classId];
  const className = CLASSES[parts.classId]?.name ?? parts.classId;
  if (!tree) return className;
  const points: Record<string, number> = {};
  for (const [id, rank] of Object.entries(parts.skills)) {
    const t = tree.skills.find((s) => s.id === id)?.tree;
    if (t) points[t] = (points[t] ?? 0) + rank;
  }
  const best = Object.entries(points).sort((a, b) => b[1] - a[1])[0]?.[0];
  const name = tree.trees.find((t) => t.id === best)?.name;
  return name ? `${name} ${className}` : className;
}

/** The candidate picked for a throne round, if any. */
export function pickedCandidate(ref: OpponentRef | undefined): ThroneCandidate | undefined {
  return ref?.candidates && ref.picked !== undefined ? ref.candidates[ref.picked] : undefined;
}

/** Whether a round still waits for the player to choose an opponent (online throne rounds). */
export function needsPick(ref: OpponentRef | undefined): boolean {
  return !!ref?.candidates?.length && ref.picked === undefined;
}

const TIER_TITLE: Record<ThroneTier, string> = { pretender: 'Pretender', challenger: 'Challenger', king: 'King' };

/** Chooses one of the throne round's candidates to fight (online). It can be changed until the fight. */
export function pickOpponent(state: RunState, index: number): ActionResult {
  if (state.phase !== 'camp') return { ok: false, reason: state.phase === 'ended' ? 'The run is over' : 'Open a chest first' };
  const ref = currentOpponent(state);
  const chosen = ref?.candidates?.[index];
  if (!ref || !chosen) return { ok: false, reason: 'No such opponent' };
  ref.picked = index;
  ref.id = chosen.id;
  ref.name = `${TIER_TITLE[chosen.tier]}: ${chosen.name}`;
  return { ok: true };
}

/** 0 dull · 1 glimmer · 2 sparkle · 3 radiant · 4 golden flare */
export type Sparkle = 0 | 1 | 2 | 3 | 4;
export const SPARKLE_NAMES = ['Dull', 'Glimmer', 'Sparkle', 'Radiant', 'Golden flare'] as const;

export interface Chest {
  sparkle: Sparkle;
  loot: Loot[];
  /** A torn recipe for this runeword lies in the chest too (it goes into the Codex, not the backpack). */
  recipe?: string;
}

export interface FightRecord {
  round: number;
  opponent: string;
  role: Role;
  won: boolean;
  durationMs: number;
  seed: number;
  relicsUsed: string[];
  /** Set when the opponent was a champion pack or a unique monster. */
  rank?: Rank;
  /** Online throne rounds: which candidate was fought (the server's id). */
  throneId?: string;
}

export type RunPhase = 'starter' | 'camp' | 'loot' | 'ended';

/**
 * Where a run's rolls come from. Offline runs use a number the player can type in; online runs use a long
 * secret string the server keeps to itself (128 random bits), so no one can work it out from what they see.
 */
export type RunSeed = number | string;

export interface RunState {
  version: 1;
  seed: RunSeed;
  classId: string;
  phase: RunPhase;
  /** The next round to fight, 1–12. */
  round: number;
  level: number;
  soulStones: number;
  gold: number;
  skills: Record<string, number>;
  inventory: Inventory;
  /** The chests on offer (starter chests, or after a fight). */
  chests: Chest[];
  zones: { outer: string; depths: string };
  schedule: OpponentRef[];
  history: FightRecord[];
  /** The merchant's stock this round (created on first visit to camp). */
  merchant?: MerchantState;
  /** Runewords this player has discovered (carried in from their profile, plus any found this run). */
  codex: string[];
  /** What is known about undiscovered runewords (rumors, torn recipes); kept across runs like the Codex. */
  hints: Hints;
  /** How a finished run ended. Runs are endless now, so only 'defeated'; 'crowned' is from older saves. */
  result?: 'crowned' | 'defeated';
  /** Kings dethroned this run (one per cycle cleared). */
  crowns: number;
  nextUid: number;
  /** Hardcore (online only): one soul stone, its own throne and leaderboards. */
  hardcore?: true;
  /** Fortune (online, from Renown): this much better relative odds of every sparkle above Dull, at most 0.1. */
  fortune?: number;
  /** Starter rerolls left (online: one per run), and how many were used (each draws anew). */
  rerolls?: number;
  rerolled?: number;
  /** The Daily Run's day (UTC, YYYY-MM-DD): the same seed for everyone that day, Ash only, no real Kings. */
  daily?: string;
  /** The season's twist (online), an id in data/twists.json. */
  twist?: string;
  /** The skin the hero wears (online cosmetic, set when the run starts). */
  skin?: string;
  /** The armour dye the hero wears (online cosmetic, set when the run starts). */
  dye?: string;
}

/** Hardcore's rules and boons (data/hardcore.json): one soul stone (bible §3), and a better-fed hero. */
export const HARDCORE = hardcoreJson as {
  soulStones: number;
  sparkle: number;
  rarity: Partial<Record<Rarity, number>>;
  gold: number;
  bonus: Record<'scroll' | 'charm' | 'relic', number>;
};
/** Soul stones a Hardcore run starts with (bible §3). */
export const HARDCORE_SOUL_STONES = HARDCORE.soulStones;

export type ActionResult = { ok: true } | { ok: false; reason: string };

/** When each later opponent becomes visible: the round-5 boss from round 3, the round-9 elite from round 7. */
export const REVEAL_AT: Record<number, number> = { 5: 3, 9: 7 };

// ---------- starting a run ----------

export function newRun(seed: RunSeed, classId: string, options: { codex?: string[]; hints?: Hints; hardcore?: boolean; fortune?: number; rerolls?: number; daily?: string; twist?: string; skin?: string; dye?: string } = {}): RunState {
  if (!CLASSES[classId]) throw new Error(`Unknown class: ${classId}`);
  const rng = new Rng(seedFromString(`${seed}:schedule`));
  const outer = pick(rng, Object.values(ZONES).filter((z) => z.stage === 'outer'));
  const depths = pick(rng, Object.values(ZONES).filter((z) => z.stage === 'depths'));
  const state: RunState = {
    version: 1,
    seed,
    classId,
    phase: 'starter',
    round: 1,
    level: 1,
    soulStones: options.hardcore ? HARDCORE_SOUL_STONES : START_SOUL_STONES,
    gold: 0,
    skills: {},
    inventory: emptyInventory(),
    chests: [],
    zones: { outer: outer.id, depths: depths.id },
    schedule: buildSchedule(rng, outer.id, depths.id, 1),
    crowns: 0,
    history: [],
    codex: [...(options.codex ?? [])],
    hints: { ...(options.hints ?? {}) },
    nextUid: 1,
    ...(options.hardcore ? { hardcore: true as const } : {}),
    ...(options.fortune ? { fortune: Math.min(MAX_FORTUNE, Math.max(0, options.fortune)) } : {}),
    ...(options.rerolls ? { rerolls: options.rerolls } : {}),
    ...(options.daily ? { daily: options.daily } : {}),
    ...(options.twist && TWISTS[options.twist] ? { twist: options.twist } : {}),
    ...(options.skin && SKINS[options.skin]?.class === classId ? { skin: options.skin } : {}),
    ...(options.dye && COSMETICS[options.dye]?.kind === 'dye' ? { dye: options.dye } : {}),
  };
  addModifiers(new Rng(seedFromString(`${seed}:mods:1`)), state.schedule);
  state.chests = starterChests(state);
  return state;
}

function buildSchedule(rng: Rng, outerId: string, depthsId: string, cycle: number): OpponentRef[] {
  const outer = ZONES[outerId]!;
  const depths = ZONES[depthsId]!;
  const schedule: OpponentRef[] = [];
  // Rounds and levels run on through every cycle: cycle 2 starts at round 13, level 13.
  const at = (r: number): number => (cycle - 1) * ROUNDS + r;
  const mobRound = (r: number, pool: typeof outer.mobs, forcePack: boolean, zone: string): OpponentRef => {
    const round = at(r);
    const options = forcePack ? pool.filter((m) => 'pack' in m) : pool;
    const choice = pick(rng, options.length > 0 ? options : pool);
    if ('pack' in choice) {
      return { round, role: 'pack', kind: 'pack', id: choice.pack, name: packName(choice.pack), level: round, traits: lateTraits(round), zone, cycle };
    }
    return { round, role: 'mob', kind: 'monster', id: choice.monster, name: MONSTERS[choice.monster]?.name ?? choice.monster, level: round, traits: lateTraits(round), zone, cycle };
  };
  // Rounds 1–4 mobs (at least one pack), round 5 boss, 6–8 tougher mobs (at least one pack), round 9 elite, 10–12 Kings.
  const packAt1to4 = 1 + Math.floor(rng.next() * 4);
  for (let r = 1; r <= 4; r++) schedule.push(mobRound(r, outer.mobs, r === packAt1to4, outer.id));
  const boss = pick(rng, outer.bosses ?? []);
  schedule.push({ round: at(5), role: 'boss', kind: 'monster', id: boss, name: MONSTERS[boss]?.name ?? boss, level: at(5), traits: [...monsterTraits(boss), ...lateTraits(at(5))], zone: outer.id, cycle });
  const packAt6to8 = 6 + Math.floor(rng.next() * 3);
  for (let r = 6; r <= 8; r++) schedule.push(mobRound(r, depths.mobs, r === packAt6to8, depths.id));
  const elite = pick(rng, depths.elites ?? []);
  schedule.push({ round: at(9), role: 'elite', kind: 'monster', id: elite, name: MONSTERS[elite]?.name ?? elite, level: at(9), traits: [...monsterTraits(elite), ...lateTraits(at(9))], zone: depths.id, cycle });
  const tiers: ThroneTier[] = ['pretender', 'challenger', 'king'];
  tiers.forEach((tier, i) => {
    // One of the builds the bot made in real runs, as it stood before this throne fight (KING_POOL).
    const king = pick(rng, KING_POOL[tier]);
    const title = tier === 'pretender' ? 'Pretender' : tier === 'challenger' ? 'Challenger' : 'King';
    // Cycle 1 Kings fight at their tier's level (10–12, data/kings.json); later Kings at the round's level.
    const level = cycle === 1 ? DEV_KINGS[tier].level : at(10 + i);
    schedule.push({ round: at(10 + i), role: tier, kind: 'king', id: king.id, name: `${title}: ${king.name}`, level, traits: lateTraits(at(10 + i)), zone: 'throne', cycle });
  });
  return schedule;
}

/** Makes sure the schedule reaches the current round, adding the next cycle when a new one begins. */
export function extendSchedule(state: RunState): void {
  while (state.schedule.length < state.round) {
    const cycle = Math.floor(state.schedule.length / ROUNDS) + 1;
    const rng = new Rng(seedFromString(`${state.seed}:schedule:${cycle}`));
    const outer = pick(rng, Object.values(ZONES).filter((z) => z.stage === 'outer'));
    const depths = pick(rng, Object.values(ZONES).filter((z) => z.stage === 'depths'));
    const added = buildSchedule(rng, outer.id, depths.id, cycle);
    // Champions, uniques and modified bosses roll on their own stream, so a seed's opponents stay the same.
    addModifiers(new Rng(seedFromString(`${state.seed}:mods:${cycle}`)), added);
    state.schedule.push(...added);
  }
}

/**
 * Turns some rounds into champion packs or unique monsters, after D2: a pack's members share one
 * modifier; a lone monster becomes a named unique with two (three after the first King); bosses and
 * the elite gain one after the first King. Not in the first rounds, and never Kings.
 */
export function addModifiers(rng: Rng, refs: OpponentRef[]): void {
  const data = MODIFIER_DATA;
  for (const ref of refs) {
    const late = ref.round > ROUNDS;
    // One roll per round whatever happens, so changing one rule doesn't reshuffle the rest.
    const roll = rng.next();
    if (ref.round < data.fromRound || ref.kind === 'king') continue;
    if (ref.role === 'pack' && roll < data.champion.chance) {
      ref.rank = 'champion';
      ref.mods = rollModifiers(rng, data.champion.mods);
      ref.name = `${ref.name} Champions`;
    } else if (ref.role === 'mob' && roll < data.unique.chance) {
      ref.rank = 'unique';
      ref.mods = rollModifiers(rng, late ? data.unique.modsAfterKing : data.unique.mods);
      const kind = ref.name;
      ref.name = uniqueName(rng);
      ref.traits = [`Unique ${kind}`, ...ref.traits];
    } else if ((ref.role === 'boss' || ref.role === 'elite') && late && data.bossModsAfterKing > 0) {
      ref.mods = rollModifiers(rng, data.bossModsAfterKing);
    } else continue;
    ref.traits = [...ref.traits, ...modifierTraits(ref.mods ?? [])];
  }
}

/** The preview line that says how much stronger the late rounds make this opponent. */
function lateTraits(round: number): string[] {
  if (round <= ROUNDS) return [];
  const label = round > WALL_ROUND ? 'Beyond the wall' : 'Past the first King';
  return [`${label}: ×${Math.round(roundFactor(round) * 10) / 10} life and damage`];
}

function uid(state: RunState): string {
  return `i${state.nextUid++}`;
}

function starterChests(state: RunState, draw = 0): Chest[] {
  const chests: Chest[] = [];
  for (let c = 0; c < 3; c++) {
    // A reroll draws from its own stream, so the first draw stays as it was.
    const rng = new Rng(seedFromString(draw ? `${state.seed}:starter-reroll:${draw}:${c}` : `${state.seed}:starter:${c}`));
    const rarity = (): Rarity => (rng.chance(0.25) ? 'magic' : 'common');
    // A class with its own weapons starts with one of them; the Reaver takes any weapon that fits anyone.
    const baseIds = CLASSES[state.classId]?.starterWeapons;
    const loot: Loot[] = [generateGear(rng, { itemLevel: 1, rarity: rarity(), slot: 'mainHand', classId: state.classId, baseIds, uid: uid(state) })];
    const extras = 1 + Math.floor(rng.next() * 2);
    for (let i = 0; i < extras; i++) {
      const slot = pick(rng, ['offHand', 'helm', 'armor', 'gloves', 'belt', 'boots', 'ring', 'amulet'] as const);
      loot.push(generateGear(rng, { itemLevel: 1, rarity: rarity(), slot, classId: state.classId, uid: uid(state) }));
    }
    const magic = loot.filter((l) => l.kind === 'gear' && l.rarity === 'magic').length;
    const sparkle = Math.min(magic, 2) as Sparkle;
    if (state.hardcore) loot.push(hardcoreBonus(state, `${state.seed}:hardcore-starter:${draw}:${c}`, sparkle, [['magic', 1]]));
    chests.push({ sparkle, loot });
  }
  return chests;
}

// ---------- the opponent preview ----------

/** The schedule as the player may see it right now: past and current rounds, plus revealed bosses. */
export function visibleSchedule(state: RunState): OpponentRef[] {
  // Bosses are revealed a little early within their own cycle (round 5 at round 3, round 9 at round 7).
  return state.schedule.filter((o) => {
    if (o.round <= state.round) return true;
    const reveal = REVEAL_AT[roundInCycle(o.round)];
    return reveal !== undefined && cycleOf(o.round) === cycleOf(state.round) && roundInCycle(state.round) >= reveal;
  });
}

export function currentOpponent(state: RunState): OpponentRef | undefined {
  return state.schedule[state.round - 1];
}

/** The opponent as fighters. Pass the run seed so dev-made Kings get their (seeded) gear. */
export function opponentTeam(ref: OpponentRef, runSeed: RunSeed = 0): Team {
  const power = latePower(ref);
  // Monsters fight at the round's level (a new cycle doesn't start them over) and grow past the first King;
  // Kings are player builds at the round's level.
  const level = ref.round;
  const mods = ref.mods ?? [];
  if (ref.kind === 'pack') return encounter(ref.id, level).map((b) => empowerBuild(applyModifiers(b, mods, ref.rank), power));
  // Online: the picked candidate. A real player's build fights exactly as it was saved; a dev-made King
  // filling in grows like the offline ones.
  const chosen = pickedCandidate(ref);
  if (chosen) {
    if (chosen.id.startsWith(DEV_PREFIX)) return poolKing({ ...ref, id: chosen.id.slice(DEV_PREFIX.length) });
    return buildFromParts(chosen.parts, chosen.name);
  }
  // Kings from the pool; a run saved before the pool (2026-12-06) still meets its example-build King.
  if (ref.kind === 'king') return KING_BY_ID[ref.id] ? poolKing(ref) : devKing(ref, runSeed);
  return empowerBuild(applyModifiers(monsterBuild(ref.id, [], level), mods, ref.rank, ref.rank === 'unique' ? ref.name : undefined), power);
}

/** Rarity mix for a dev-made King's generated gear. */
const KING_GEAR: [Rarity, number][] = [['rare', 70], ['unique', 30]];

/** A saved King: a build the bot made in a real run (scripts/kings-pool.ts), with its name and tree. */
export interface KingEntry extends BuildParts {
  id: string;
  name: string;
  tree: string;
}

/** The offline throne's Kings, by tier (data/kings_pool.json; npm run kings:pool remakes it). */
export const KING_POOL = kingsPoolJson as unknown as Record<ThroneTier, KingEntry[]>;
export const KING_BY_ID: Record<string, KingEntry> = Object.fromEntries(
  (['pretender', 'challenger', 'king'] as const).flatMap((t) => KING_POOL[t].map((k) => [k.id, k])),
);

/** The class of a throne opponent (a pooled King, or an example build in older saves). */
export function throneClass(id: string): string | undefined {
  return KING_BY_ID[id]?.classId ?? BUILD_DEFS[id]?.classId;
}

/**
 * A King from the pool, fought as the bot built it. Past its own level (later cycles) its spare skill
 * points go into the skills it already has, highest first, as a player's would; and past the first King
 * it gains life and damage like everyone else.
 */
export function poolKing(ref: OpponentRef): Build {
  const king = KING_BY_ID[ref.id]!;
  const skills = { ...king.skills };
  const tree = SKILL_TREES[king.classId];
  let spare = Math.max(0, ref.level - king.level);
  const order = Object.keys(skills).sort((a, b) => skills[b]! - skills[a]!);
  while (spare > 0) {
    let placed = false;
    for (const id of order) {
      if (spare <= 0) break;
      const max = tree?.skills.find((s) => s.id === id)?.maxRank ?? 0;
      if (skills[id]! < max) {
        skills[id]!++;
        spare--;
        placed = true;
      }
    }
    if (!placed) break;
  }
  const build = buildFromParts({ ...king, level: Math.max(king.level, ref.level), skills }, king.name);
  return empowerBuild(build, latePower(ref));
}

/**
 * A dev-made King (runs saved before the King pool): one of the example builds at the King's level. It keeps its
 * signature items (anything better than common) and replaces its common gear
 * with generated, identified gear at its level, so it keeps pace with a player's loot.
 */
export function devKing(ref: OpponentRef, runSeed: RunSeed): Build {
  // Past the first King, Kings gain life and damage on top of their level, like everyone else.
  const build = empowerBuild(exampleBuildAtLevel(ref.id, ref.level), latePower(ref));
  const rng = new Rng(seedFromString(`${runSeed}:king:${ref.round}`));
  // A King of a class with its own weapons wields one of them (a Pyromancer King carries a staff, not an axe).
  const classWeapons = Object.values(BASES).filter((b) => b.slot === 'mainHand' && b.classes?.includes(build.classId)).map((b) => b.id);
  const hasOffHand = build.items.some((i) => i.slot === 'offHand');
  const items = build.items.map((item) => {
    if (item.slot === 'skill' || item.rarity !== 'common') return item;
    const baseIds = item.slot === 'mainHand' && classWeapons.length > 0 ? classWeapons : undefined;
    for (let tries = 0; tries < 10; tries++) {
      const gear = generateGear(rng, { itemLevel: ref.level, rarity: weighted(rng, KING_GEAR), slot: item.slot, classId: build.classId, baseIds, uid: `${item.id}_k` });
      // Keep the build's shape: a two-hander can't replace a one-handed weapon next to a shield.
      if (gear.twoHanded && hasOffHand) continue;
      gear.identified = true;
      return gearToItem(gear);
    }
    return item;
  });
  // A real player at this level carries charms too.
  for (let i = 0; i < KING_CHARMS; i++) {
    const charm = generateGear(rng, { itemLevel: ref.level, rarity: 'magic', slot: 'charm', uid: `charm_k${i}` });
    items.push(gearToItem(charm));
  }
  return { ...build, name: build.name, items };
}

/** How many charms a dev-made King carries. */
export const KING_CHARMS = 5;

// ---------- skills and gear ----------

export function skillPointsLeft(state: RunState): number {
  return state.level - Object.values(state.skills).reduce((sum, r) => sum + r, 0);
}

export function learnSkill(state: RunState, skillId: string): ActionResult {
  if (state.phase === 'ended') return { ok: false, reason: 'The run is over' };
  const tree = SKILL_TREES[state.classId];
  if (!tree) return { ok: false, reason: 'This class has no skill tree yet' };
  const next = { ...state.skills, [skillId]: (state.skills[skillId] ?? 0) + 1 };
  const problems = validateSkills(tree, next, state.level);
  if (problems.length > 0) return { ok: false, reason: problems[0]! };
  state.skills = next;
  return { ok: true };
}

export function equipItem(state: RunState, uid: string, slot?: EquipSlot): EquipResult {
  if (state.phase === 'ended') return { ok: false, reason: 'The run is over' };
  return equip(state.inventory, uid, state.level, slot, state.classId);
}

export function unequipItem(state: RunState, slot: EquipSlot): EquipResult {
  if (state.phase === 'ended') return { ok: false, reason: 'The run is over' };
  return unequip(state.inventory, slot);
}

export function slotRelics(state: RunState, uids: string[]): EquipResult {
  return setRelicSlots(state.inventory, uids);
}

/** Drops an item from the backpack for good. */
export function discard(state: RunState, uid: string): ActionResult {
  return removeFromBackpack(state.inventory, uid) ? { ok: true } : { ok: false, reason: 'Not in the backpack' };
}

/**
 * Sockets a backpack rune into a piece of gear (worn or in the backpack). The
 * rune is used up. A completed runeword is added to the run's Codex.
 */
export function socket(state: RunState, gearUid: string, runeUid: string): SocketResult {
  if (state.phase === 'ended') return { ok: false, reason: 'The run is over' };
  const runeLoot = state.inventory.backpack.find((p) => p.loot.uid === runeUid)?.loot;
  if (!runeLoot || runeLoot.kind !== 'rune') return { ok: false, reason: 'That rune is not in the backpack' };
  const gear =
    Object.values(state.inventory.equipped).find((g) => g?.uid === gearUid) ??
    state.inventory.backpack.map((p) => p.loot).find((l): l is GearInstance => l.kind === 'gear' && l.uid === gearUid);
  if (!gear) return { ok: false, reason: 'That item is not yours' };
  // A worn item may not end up above the player's level: try it on a copy first.
  const worn = Object.values(state.inventory.equipped).some((g) => g?.uid === gearUid);
  if (worn) {
    const trial = structuredClone(gear);
    const test = socketRune(trial, runeLoot, [...state.codex]);
    if (test.ok && trial.levelReq > state.level) return { ok: false, reason: `It would need level ${trial.levelReq}; take it off and socket it in the backpack` };
  }
  const result = socketRune(gear, runeLoot, state.codex);
  if (result.ok) removeFromBackpack(state.inventory, runeUid);
  return result;
}

// ---------- chests ----------

/** What happened to loot that didn't fit in the backpack: sold on the spot for this much gold. */
export interface SoldForGold {
  uid: string;
  gold: number;
}

/**
 * Opens one of the chests on offer. Its loot goes into the backpack; anything
 * that doesn't fit is sold on the spot for its merchant value (no loot is left
 * lying around).
 */
export function openChest(state: RunState, index: number): ActionResult & { loot?: Loot[]; soldForGold?: SoldForGold[]; recipe?: string } {
  if (state.phase !== 'starter' && state.phase !== 'loot') return { ok: false, reason: 'No chests to open right now' };
  const chest = state.chests[index];
  if (!chest) return { ok: false, reason: 'No such chest' };
  const soldForGold: SoldForGold[] = [];
  for (const loot of chest.loot) {
    if (addToBackpack(state.inventory, loot)) continue;
    state.gold += loot.value;
    soldForGold.push({ uid: loot.uid, gold: loot.value });
  }
  state.chests = [];
  state.phase = 'camp';
  // Convenience at the start of a run: wear the starter weapon right away.
  if (state.round === 1 && !state.inventory.equipped.mainHand) {
    const weapon = chest.loot.find((l): l is GearInstance => l.kind === 'gear' && l.slot === 'mainHand');
    if (weapon) equip(state.inventory, weapon.uid, state.level);
  }
  // A torn recipe goes straight into the Codex.
  const word = chest.recipe ? RUNEWORDS[chest.recipe] : undefined;
  const recipe = word && learnTornRecipe(state.hints, state.codex, word) ? word.id : undefined;
  return { ok: true, loot: chest.loot, soldForGold, recipe };
}

/** A sparkle level's rarity odds with the season's twist applied. */
export function twistedRarities(sparkle: Sparkle, twist?: Twist): [Rarity, number][] {
  const base = RARITY_WEIGHTS[sparkle];
  if (!twist?.rarity) return base;
  return base.map(([r, w]): [Rarity, number] => [r, w * (twist.rarity![r] ?? 1)]);
}

/** Rarity odds per sparkle level, as weights over common / magic / rare / set / unique / corrupted. */
const RARITY_WEIGHTS: Record<Sparkle, [Rarity, number][]> = {
  0: [['common', 70], ['magic', 28], ['rare', 2]],
  1: [['common', 50], ['magic', 42], ['rare', 8]],
  2: [['common', 25], ['magic', 44], ['rare', 23], ['set', 4], ['unique', 4]],
  3: [['magic', 33], ['rare', 43], ['set', 9], ['unique', 12], ['corrupted', 3]],
  4: [['rare', 45], ['set', 14], ['unique', 30], ['corrupted', 11]],
};
/** How often each sparkle level appears (before Fortune). */
export const SPARKLE_WEIGHTS = [26, 30, 24, 14, 6];

/** Fortune's cap (bible §3: +10%). */
export const MAX_FORTUNE = 0.1;

/** Sparkle weights with Fortune: every level above Dull this much likelier (relative), shown openly. */
export function sparkleWeights(fortune = 0): number[] {
  const f = Math.min(MAX_FORTUNE, Math.max(0, fortune));
  return SPARKLE_WEIGHTS.map((w, i) => (i === 0 ? w : w * (1 + f)));
}

/** Rerolls the three starter chests (online: once per run, before opening one). */
export function rerollStarters(state: RunState): ActionResult {
  if (state.phase !== 'starter') return { ok: false, reason: 'Only before opening a starter chest' };
  if (!state.rerolls || state.rerolls <= 0) return { ok: false, reason: 'No rerolls left' };
  state.rerolls -= 1;
  state.rerolled = (state.rerolled ?? 0) + 1;
  state.chests = starterChests(state, state.rerolled);
  return { ok: true };
}

/** Items per chest by the round just fought: 1–3 early, then 2–4, then 3–5. */
export function pileSize(roundFought: number): [number, number] {
  if (roundFought <= 3) return [1, 3];
  if (roundFought <= 7) return [2, 4];
  return [3, 5];
}

function weighted<T>(rng: Rng, options: [T, number][]): T {
  const total = options.reduce((sum, [, w]) => sum + w, 0);
  let roll = rng.next() * total;
  for (const [value, weight] of options) {
    roll -= weight;
    if (roll < 0) return value;
  }
  return options[options.length - 1]![0];
}

/** Chance that a chest also holds a torn recipe, by sparkle (dull and glimmer never do). */
export const TORN_RECIPE_CHANCE = [0, 0, 0.15, 0.3, 0.5];

/** Hardcore's extra chest item: a scroll, a charm (at least magic) or a relic, by data/hardcore.json's weights. */
function hardcoreBonus(state: RunState, stream: string, sparkle: Sparkle, rarities: [Rarity, number][]): Loot {
  const rng = new Rng(seedFromString(stream));
  const kind = weighted(rng, Object.entries(HARDCORE.bonus) as [keyof typeof HARDCORE.bonus, number][]);
  const relicIds = Object.keys(RELICS);
  if (kind === 'relic' && relicIds.length > 0) return makeRelic(pick(rng, relicIds), uid(state));
  if (kind === 'charm') {
    const rarity = weighted(rng, rarities.map(([r, w]): [Rarity, number] => [r === 'common' ? 'magic' : r, w]));
    return generateGear(rng, { itemLevel: state.level, rarity, slot: 'charm', classId: state.classId, uid: uid(state) });
  }
  const power = weighted(rng, SCROLLS.powers.map((p): [number, number] => [p.power, p.weights[sparkle] ?? 1]));
  return makeScroll(rng.chance(0.5) ? 'protection' : 'destruction', power, uid(state));
}

/** The three chests after a fight; `bonus` brightens every chest (beating a champion or unique). */
export function rollChests(state: RunState, roundFought: number, bonus = 0): Chest[] {
  const level = state.level;
  const relicIds = Object.keys(RELICS);
  const runeIds = Object.values(RUNES).filter((r) => r.levelReq <= level + 2).map((r) => r.id);
  const chests: Chest[] = [];
  for (let c = 0; c < 3; c++) {
    const rng = new Rng(seedFromString(`${state.seed}:chest:${roundFought}:${c}`));
    const twist = state.twist ? TWISTS[state.twist] : undefined;
    const hc = state.hardcore ? HARDCORE : undefined;
    const sparkleW = sparkleWeights(state.fortune).map((w, i) => (i === 0 ? w : w * (1 + (twist?.sparkle ?? 0)) * (1 + (hc?.sparkle ?? 0))));
    const sparkle = Math.min(4, weighted(rng, sparkleW.map((w, i): [Sparkle, number] => [i as Sparkle, w])) + bonus) as Sparkle;
    const rarities = twistedRarities(sparkle, twist).map(([r, w]): [Rarity, number] => [r, w * (hc?.rarity[r] ?? 1)]);
    const [min, max] = pileSize(roundFought);
    const count = min + Math.floor(rng.next() * (max - min + 1));
    const loot: Loot[] = [];
    for (let i = 0; i < count; i++) {
      const kind = rng.next();
      if (kind < 0.15 && relicIds.length > 0) {
        loot.push(makeRelic(pick(rng, relicIds), uid(state)));
        continue;
      }
      if (kind < 0.3 && runeIds.length > 0) {
        loot.push(makeRune(pick(rng, runeIds), uid(state)));
        continue;
      }
      // Brighter chests sometimes hold items for later: found now, equippable a few levels on.
      const future = sparkle >= 2 && rng.chance(sparkle >= 3 ? 0.4 : 0.25) ? 2 + Math.floor(rng.next() * 5) : 0;
      const itemLevel = level + future;
      loot.push(generateGear(rng, { itemLevel, rarity: weighted(rng, rarities), classId: state.classId, uid: uid(state) }));
    }
    // Every chest holds at least one piece of gear the player can equip right now.
    if (!loot.some((l) => l.kind === 'gear' && l.levelReq <= level)) {
      let gear: GearInstance | undefined;
      for (let tries = 0; tries < 10 && !gear; tries++) {
        const candidate = generateGear(rng, { itemLevel: level, rarity: weighted(rng, rarities), classId: state.classId, uid: `t${tries}` });
        if (candidate.levelReq <= level) gear = candidate;
      }
      gear ??= generateGear(rng, { itemLevel: level, rarity: 'common', classId: state.classId, uid: 'fallback' });
      gear.uid = uid(state);
      loot.unshift(gear);
    }
    // Some chests hold an Empower scroll; brighter chests more often, and stronger ones (own stream).
    const scrollRng = new Rng(seedFromString(`${state.seed}:scroll-drop:${roundFought}:${c}`));
    if (scrollRng.chance(SCROLLS.chestChance[sparkle] ?? 0)) {
      const power = weighted(scrollRng, SCROLLS.powers.map((p): [number, number] => [p.power, p.weights[sparkle] ?? 1]));
      loot.push(makeScroll(scrollRng.chance(0.5) ? 'protection' : 'destruction', power, uid(state)));
    }
    // Hardcore: one extra scroll, charm or relic in every chest (its own stream).
    if (state.hardcore) loot.push(hardcoreBonus(state, `${state.seed}:hardcore:${roundFought}:${c}`, sparkle, rarities));
    // Bright chests sometimes hold a torn recipe (its own random stream, so loot doesn't shift).
    const hintRng = new Rng(seedFromString(`${state.seed}:recipe:${roundFought}:${c}`));
    const recipe = sparkle >= 2 && hintRng.chance(TORN_RECIPE_CHANCE[sparkle] ?? 0) ? pickHintTarget(hintRng, state.codex, state.hints, 'torn', level) : undefined;
    chests.push(recipe ? { sparkle, loot, recipe: recipe.id } : { sparkle, loot });
  }
  return chests;
}

// ---------- fighting ----------

/** The player's Build as the simulation sees it: class base at the current level, skills, equipped gear, slotted relics. */
/** What a build is made from: a run's class, level, skills and kit, or a saved King's (see KING_POOL). */
export interface BuildParts {
  classId: string;
  level: number;
  skills: Record<string, number>;
  equipped: Partial<Record<EquipSlot, GearInstance>>;
  /** Charms carried in the backpack (they work from there). */
  charms: GearInstance[];
  /** Slotted relics, by id. */
  relics: string[];
  /** The skin worn (cosmetic), so a King looks as its owner made it. */
  skin?: string;
  /** The armour dye worn (cosmetic). */
  dye?: string;
}

/** A run's build parts. With keep, deep copies that can be stored (a King's snapshot). */
export function partsOf(state: RunState, keep = false): BuildParts {
  const inv = state.inventory;
  const relics = inv.relicSlots.flatMap((uid) => {
    const loot = inv.backpack.find((p) => p.loot.uid === uid)?.loot;
    return loot?.kind === 'relic' ? [loot.relicId] : [];
  });
  const parts: BuildParts = { classId: state.classId, level: state.level, skills: state.skills, equipped: inv.equipped, charms: backpackCharms(inv), relics, ...(state.skin ? { skin: state.skin } : {}), ...(state.dye ? { dye: state.dye } : {}) };
  return keep ? structuredClone(parts) : parts;
}

export function runBuild(state: RunState): Build {
  return buildFromParts(partsOf(state));
}

/** The fighter a set of parts makes: the same for a player's run and a saved King. */
export function buildFromParts(parts: BuildParts, name?: string): Build {
  const tree = SKILL_TREES[parts.classId];
  const inv: Inventory = { equipped: parts.equipped, backpack: parts.charms.map((loot) => ({ loot, x: 0, y: 0 })), relicSlots: [] };
  // A second weapon in the off-hand (with one in the main hand) swings on its own: see offHandSwing.
  const dual = inv.equipped.mainHand && inv.equipped.offHand?.slot === 'mainHand' ? inv.equipped.offHand.uid : undefined;
  const gear = [
    ...equippedGear(inv).map((g) => (g.uid === dual ? { ...gearToItem(g), offHandWeapon: true } : gearToItem(g))),
    ...backpackCharms(inv).map(gearToItem),
  ];
  const sets = setBonusItems(gear);
  const skillItems = tree ? compileSkills(tree, parts.skills, parts.level, skillBonuses([...gear, ...sets])) : [];
  const relics = parts.relics.flatMap((id) => (RELICS[id] ? [RELICS[id]!] : []));
  return {
    name: name ?? CLASSES[parts.classId]?.name ?? parts.classId,
    classId: parts.classId,
    level: parts.level,
    base: classStats(parts.classId, parts.level),
    items: [...skillItems, ...gear, ...sets],
    relics,
    skills: parts.skills,
    ...(parts.skin ? { skin: parts.skin } : {}),
    ...(parts.dye ? { dye: parts.dye } : {}),
  };
}

/** Gold for a fight: more for a win, and more in later rounds. */
export function fightGold(round: number, won: boolean): number {
  return won ? 13 + 4 * round : 7;
}

/**
 * Fights the current round. Afterwards: used relics are consumed, the player
 * gains a level (win or lose), a loss shatters a soul stone, and three new
 * chests are offered.
 */
export function fightRound(state: RunState): { ok: true; result: FightResult; record: FightRecord } | { ok: false; reason: string } {
  if (state.phase !== 'camp') return { ok: false, reason: state.phase === 'ended' ? 'The run is over' : 'Open a chest first' };
  const opponent = currentOpponent(state);
  if (!opponent) return { ok: false, reason: 'No opponent scheduled' };
  if (needsPick(opponent)) return { ok: false, reason: 'Choose your opponent first' };

  const seed = seedFromString(`${state.seed}:fight:${state.round}`);
  const result = simulateFight(runBuild(state), opponentTeam(opponent, state.seed), seed);
  const won = result.winner === 0;

  // Single-use relics: remove each one that fired.
  for (const name of result.summary[0].relicsUsed) {
    const uid = state.inventory.relicSlots.find((id) => state.inventory.backpack.find((p) => p.loot.uid === id)?.loot.name === name);
    if (uid) removeFromBackpack(state.inventory, uid);
  }

  const chosen = pickedCandidate(opponent);
  const record: FightRecord = {
    round: state.round, opponent: opponent.name, role: opponent.role, won, durationMs: result.durationMs, seed, relicsUsed: result.summary[0].relicsUsed,
    ...(opponent.rank ? { rank: opponent.rank } : {}),
    ...(chosen ? { throneId: chosen.id } : {}),
  };
  state.history.push(record);
  // Beating a champion pack or a unique pays more and brightens every chest.
  const special = won && !!opponent.rank;
  state.gold += Math.round(fightGold(state.round, won) * (special ? MODIFIER_DATA.reward.gold : 1) * (won && state.hardcore ? HARDCORE.gold : 1));
  if (state.merchant) state.merchant.buyback = [];
  if (!won) state.soulStones -= 1;

  const throne = roundInCycle(state.round) === ROUNDS;
  if (won && throne) state.crowns += 1;
  if (state.soulStones <= 0) {
    state.phase = 'ended';
    state.result = 'defeated';
  } else if (throne && !won) {
    // Lost to the King with stones left: the throne blocks the road, so try again.
    state.phase = 'camp';
  } else {
    // Onward, endlessly: the next round (a new cycle after the throne), a level, and chests.
    const fought = state.round;
    state.round += 1;
    state.level += 1;
    extendSchedule(state);
    state.chests = rollChests(state, fought, special ? MODIFIER_DATA.reward.sparkle : 0);
    state.phase = 'loot';
  }
  return { ok: true, result, record };
}

// ---------- saving ----------

export function saveRun(state: RunState): string {
  return JSON.stringify(state);
}

export function loadRun(json: string): RunState {
  const state = JSON.parse(json) as RunState & { ground?: Loot[] };
  if (state.version !== 1) throw new Error(`Unsupported save version: ${String(state.version)}`);
  state.hints ??= {};
  state.crowns ??= state.result === 'crowned' ? 1 : 0;
  // Older saves could leave loot on the ground; it's worth its value in gold now.
  if (state.ground) {
    state.gold += state.ground.reduce((sum, l) => sum + l.value, 0);
    delete state.ground;
  }
  // Charms used to be 1×2 (large) and 1×3 (grand); every charm is 1×1 now. Shrinking in place
  // always fits, so backpack positions stay valid.
  const loots: Loot[] = [
    ...state.inventory.backpack.map((p) => p.loot),
    ...state.chests.flatMap((c) => c.loot),
    ...(state.merchant ? [...state.merchant.stock, ...state.merchant.buyback] : []),
  ];
  for (const loot of loots) if (loot.kind === 'gear' && loot.slot === 'charm') loot.size = [1, 1];
  // Absorb used to add a second copy of an affix the item already had; those fold into one now.
  for (const g of [...loots, ...Object.values(state.inventory.equipped)]) if (g?.kind === 'gear') mergeDuplicateAffixes(g);
  // A save made just as a cycle ended (or by an older build) may not have the next cycle laid out yet.
  if (state.phase !== 'ended') extendSchedule(state);
  // Older saves describe later opponents with the old per-cycle growth; describe them as they fight now.
  for (const o of state.schedule) {
    if (o.traits.some((t) => t.startsWith('Cycle '))) o.traits = [...o.traits.filter((t) => !t.startsWith('Cycle ')), ...lateTraits(o.round)];
  }
  return state;
}
