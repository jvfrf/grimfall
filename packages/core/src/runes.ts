/**
 * Socketing runes, and runewords. A rune works on its own as soon as it is
 * socketed (its bonus depends on weapon or armor). The right runes, in the right
 * order, in an item with exactly that many sockets, form a runeword: the item
 * gains the runeword's power (on top of its own affixes, unique or set powers), and a white item also takes
 * the runeword's name (any rarity can hold one since 2026-12-13; it used to be white items only). Recipes are hidden; a
 * discovered runeword goes into the Codex, which shows its recipe from then on.
 */
import { RUNES, RUNEWORDS, socketCategory, type GearInstance, type RuneInstance, type RunewordDef } from './items.js';

export type SocketResult =
  | { ok: true; runeword?: RunewordDef; newDiscovery: boolean }
  | { ok: false; reason: string };

/** Puts a rune into the next free socket. `codex` is updated in place when a runeword is discovered. */
export function socketRune(gear: GearInstance, rune: RuneInstance, codex: string[]): SocketResult {
  const def = RUNES[rune.runeId];
  if (!def) return { ok: false, reason: 'Unknown rune' };
  if (!socketCategory(gear.slot)) return { ok: false, reason: 'Runes only go into weapons, body armor, helms and shields' };
  const runes = gear.runes ?? [];
  if (runes.length >= gear.sockets) return { ok: false, reason: gear.sockets === 0 ? 'This item has no sockets' : 'All sockets are full' };
  if (gear.runeword) return { ok: false, reason: 'This item is already a runeword' };

  gear.runes = [...runes, rune.runeId];
  gear.levelReq = Math.max(gear.levelReq, def.levelReq);
  return { ok: true, ...formRuneword(gear, codex) };
}

/**
 * If the item's runes now complete a runeword, it becomes one: it gains the runeword's power (a white
 * item also its name), and a first discovery goes into the Codex.
 */
export function formRuneword(gear: GearInstance, codex: string[]): { runeword?: RunewordDef; newDiscovery: boolean } {
  if (gear.runeword) return { newDiscovery: false };
  const word = completedRuneword(gear);
  if (!word) return { newDiscovery: false };
  gear.runeword = word.id;
  // A white item becomes the runeword; a magic, rare, set or unique one keeps its own name (set pieces count by name).
  if (gear.rarity === 'common') gear.name = word.name;
  gear.levelReq = Math.max(gear.levelReq, word.levelReq);
  gear.value += 40;
  const newDiscovery = !codex.includes(word.id);
  if (newDiscovery) codex.push(word.id);
  return { runeword: word, newDiscovery };
}

/** The runeword these runes complete, if any. Any item can hold one (white, magic, rare, set, unique, corrupted). */
export function completedRuneword(gear: GearInstance): RunewordDef | undefined {
  if ((gear.runes ?? []).length !== gear.sockets) return undefined;
  const category = socketCategory(gear.slot);
  return Object.values(RUNEWORDS).find(
    (w) => w.category === category && w.runes.length === gear.sockets && w.runes.every((r, i) => gear.runes[i] === r),
  );
}

/** Recipes the player may see: only discovered ones. */
export function knownRecipes(codex: string[]): RunewordDef[] {
  return codex.flatMap((id) => (RUNEWORDS[id] ? [RUNEWORDS[id]!] : []));
}

/** How far the runes in an item are along a known recipe ("2 of 3 runes in place"). */
export function runewordProgress(gear: GearInstance, codex: string[]): { word: RunewordDef; placed: number }[] {
  const category = socketCategory(gear.slot);
  if (!category || gear.runeword) return [];
  return knownRecipes(codex)
    .filter((w) => w.category === category && w.runes.length === gear.sockets && (gear.runes ?? []).every((r, i) => w.runes[i] === r))
    .map((word) => ({ word, placed: (gear.runes ?? []).length }));
}

// ---------- hints ----------
//
// Recipes are hidden, but the world talks: every rune carries a line of lore,
// the merchant passes on one rumor per round, and bright chests sometimes hold
// a torn recipe. What you learn about each runeword adds up: pieces from
// different rumors and recipes combine.

/**
 * What is known about undiscovered runewords. Per runeword, a bitmask: bit 0 =
 * its kind and socket count are known; bit i+1 = its rune at position i is known.
 */
export type Hints = Record<string, number>;

const KIND_KNOWN = 1;
const runeBit = (i: number): number => 1 << (i + 1);

/** Every bit for a runeword: kind plus all of its runes. */
function fullMask(word: RunewordDef): number {
  return word.runes.reduce((mask, _r, i) => mask | runeBit(i), KIND_KNOWN);
}

/** Adds what a hint teaches. Returns true if it taught something new. */
function learn(hints: Hints, codex: string[], word: RunewordDef, bits: number): boolean {
  if (codex.includes(word.id)) return false;
  const before = hints[word.id] ?? 0;
  const after = before | bits;
  if (after === before) return false;
  hints[word.id] = after;
  return true;
}

/** A rumor: the runeword's kind, socket count and first rune. */
export function learnRumor(hints: Hints, codex: string[], word: RunewordDef): boolean {
  return learn(hints, codex, word, KIND_KNOWN | runeBit(0));
}

/** A torn recipe: every rune but one, in place. */
export function learnTornRecipe(hints: Hints, codex: string[], word: RunewordDef): boolean {
  const torn = tornRecipe(word);
  return learn(hints, codex, word, torn.reduce((mask, r, i) => (r ? mask | runeBit(i) : mask), KIND_KNOWN));
}

/**
 * A runeword worth hinting at: undiscovered, one this kind of hint can still
 * teach something about, and preferably usable soon (level requirement within reach).
 */
export function pickHintTarget(rng: { next(): number }, codex: string[], hints: Hints, kind: 'rumor' | 'torn', level: number): RunewordDef | undefined {
  const open = Object.values(RUNEWORDS).filter((w) => {
    if (codex.includes(w.id)) return false;
    const mask = hints[w.id] ?? 0;
    // A rumor is news only about a runeword nobody has mentioned; a torn recipe while runes are still unknown.
    return kind === 'rumor' ? mask === 0 : (mask | fullMask(w)) !== mask;
  });
  const soon = open.filter((w) => w.levelReq <= level + 3);
  const pool = soon.length > 0 ? soon : open;
  if (pool.length === 0) return undefined;
  return pool[Math.floor(rng.next() * pool.length)];
}

const runeName = (id: string): string => RUNES[id]?.name ?? id;

/** What the merchant whispers: name, kind, sockets and the first rune. */
export function rumorText(word: RunewordDef): string {
  const kind = word.category === 'weapon' ? 'a weapon' : 'armor, a helm or a shield';
  return `They say ${word.name} is ${kind} of ${word.runes.length} sockets, and it begins with ${runeName(word.runes[0] ?? '')}.`;
}

/** A torn recipe: every rune but one, in order (null marks the torn-off rune). The same rune is always missing. */
export function tornRecipe(word: RunewordDef): (string | null)[] {
  let hash = 0;
  for (const ch of word.id) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  const missing = hash % word.runes.length;
  return word.runes.map((r, i) => (i === missing ? null : r));
}

export interface RunewordKnowledge {
  word: RunewordDef;
  /** 'none', 'partial' (some hints), 'pieced' (every rune known from hints, not yet made), 'discovered'. */
  state: 'none' | 'partial' | 'pieced' | 'discovered';
  /** The runes as far as known (null = unknown); undefined when nothing is known. */
  runes?: (string | null)[];
}

/** Everything known about every runeword, for the Codex. */
export function runewordKnowledge(codex: string[], hints: Hints): RunewordKnowledge[] {
  return Object.values(RUNEWORDS).map((word) => {
    if (codex.includes(word.id)) return { word, state: 'discovered', runes: [...word.runes] };
    const mask = hints[word.id] ?? 0;
    if (mask === 0) return { word, state: 'none' };
    const runes = word.runes.map((r, i) => (mask & runeBit(i) ? r : null));
    return { word, state: runes.every((r) => r !== null) ? 'pieced' : 'partial', runes };
  });
}

/** Merges two sets of hints (for keeping them on the device across runs). */
export function mergeHints(a: Hints, b: Hints): Hints {
  const out: Hints = { ...a };
  for (const [id, mask] of Object.entries(b)) out[id] = (out[id] ?? 0) | mask;
  return out;
}
