/**
 * Every change a player can make to a run, as plain data.
 *
 * The browser applies each action at once, so the game feels instant. In the
 * online game it also sends the action to the server, which applies the same
 * action to its own copy of the run with this same code. The server's copy is
 * the one that counts: if the two ever disagree, the browser takes the server's.
 *
 * Nothing here may read the clock or Math.random: every roll comes from the
 * run's seed, so the same actions on the same run always give the same result.
 */
import { absorb, applyScroll, buy, buyBack, gamble, gambleRune, identify, merchant, sell, GAMBLE_SLOTS } from './camp.js';
import { BASES, RUNES, RUNEWORDS, SCROLLS } from './items.js';
import { CLASSES, MONSTERS, RELICS, SKILL_TREES } from './content.js';
import { EQUIP_SLOTS, autoSort, moveInBackpack, type EquipSlot } from './inventory.js';
import { HARDCORE, discard, equipItem, fightRound, learnSkill, openChest, pickOpponent, rerollStarters, saveRun, slotRelics, socket, unequipItem, type RunState } from './run.js';
import type { Slot } from './types.js';

export type Action =
  | { t: 'learn'; skill: string }
  | { t: 'equip'; uid: string; slot?: EquipSlot }
  | { t: 'unequip'; slot: EquipSlot }
  | { t: 'relics'; uids: string[] }
  | { t: 'discard'; uid: string }
  | { t: 'socket'; gear: string; rune: string }
  | { t: 'scroll'; scroll: string; target: string }
  | { t: 'move'; uid: string; x: number; y: number }
  | { t: 'sort' }
  | { t: 'open'; index: number }
  | { t: 'fight' }
  | { t: 'merchant' }
  | { t: 'buy'; uid: string }
  | { t: 'sell'; uid: string }
  | { t: 'buyback'; uid: string }
  | { t: 'identify'; uid: string }
  | { t: 'gamble'; slot: Slot }
  | { t: 'gambleRune' }
  | { t: 'absorb'; sacrifice: string; target: string }
  | { t: 'pick'; index: number }
  | { t: 'reroll' };

/** What each action gives back: exactly what the core function it calls returns. */
export interface ActionResults {
  learn: ReturnType<typeof learnSkill>;
  equip: ReturnType<typeof equipItem>;
  unequip: ReturnType<typeof unequipItem>;
  relics: ReturnType<typeof slotRelics>;
  discard: ReturnType<typeof discard>;
  socket: ReturnType<typeof socket>;
  scroll: ReturnType<typeof applyScroll>;
  move: boolean;
  sort: true;
  open: ReturnType<typeof openChest>;
  fight: ReturnType<typeof fightRound>;
  merchant: ReturnType<typeof merchant>;
  buy: ReturnType<typeof buy>;
  sell: ReturnType<typeof sell>;
  buyback: ReturnType<typeof buyBack>;
  identify: ReturnType<typeof identify>;
  gamble: ReturnType<typeof gamble>;
  gambleRune: ReturnType<typeof gambleRune>;
  absorb: ReturnType<typeof absorb>;
  pick: ReturnType<typeof pickOpponent>;
  reroll: ReturnType<typeof rerollStarters>;
}

/** Applies one action to the run, changing it in place, and returns the core function's result. */
export function applyAction<A extends Action>(state: RunState, a: A): ActionResults[A['t']] {
  const out = dispatch(state, a);
  return out as ActionResults[A['t']];
}

function dispatch(state: RunState, a: Action): unknown {
  switch (a.t) {
    case 'learn': return learnSkill(state, a.skill);
    case 'equip': return equipItem(state, a.uid, a.slot);
    case 'unequip': return unequipItem(state, a.slot);
    case 'relics': return slotRelics(state, a.uids);
    case 'discard': return discard(state, a.uid);
    case 'socket': return socket(state, a.gear, a.rune);
    case 'scroll': return applyScroll(state, a.scroll, a.target);
    case 'move': return moveInBackpack(state.inventory, a.uid, a.x, a.y);
    case 'sort': autoSort(state.inventory); return true;
    case 'open': return openChest(state, a.index);
    case 'fight': return fightRound(state);
    case 'merchant': return merchant(state);
    case 'buy': return buy(state, a.uid);
    case 'sell': return sell(state, a.uid);
    case 'buyback': return buyBack(state, a.uid);
    case 'identify': return identify(state, a.uid);
    case 'gamble': return gamble(state, a.slot);
    case 'gambleRune': return gambleRune(state);
    case 'absorb': return absorb(state, a.sacrifice, a.target);
    case 'pick': return pickOpponent(state, a.index);
    case 'reroll': return rerollStarters(state);
  }
}

// ---------- checking actions that arrive from outside ----------

const str = (v: unknown): v is string => typeof v === 'string' && v.length > 0 && v.length <= 64;
const int = (v: unknown, max: number): v is number => Number.isInteger(v) && (v as number) >= 0 && (v as number) <= max;

/**
 * Turns untrusted JSON into an action, or null if it isn't one. The server runs
 * every action through this before applying it; the core functions then refuse
 * anything the rules don't allow (not enough gold, wrong phase, no room).
 */
export function parseAction(x: unknown): Action | null {
  if (!x || typeof x !== 'object' || Array.isArray(x)) return null;
  const a = x as Record<string, unknown>;
  const keys = Object.keys(a);
  const only = (...allowed: string[]): boolean => keys.every((k) => k === 't' || allowed.includes(k));
  switch (a.t) {
    case 'learn': return only('skill') && str(a.skill) ? { t: 'learn', skill: a.skill } : null;
    case 'equip':
      if (!only('uid', 'slot') || !str(a.uid)) return null;
      if (a.slot === undefined) return { t: 'equip', uid: a.uid };
      return EQUIP_SLOTS.includes(a.slot as EquipSlot) ? { t: 'equip', uid: a.uid, slot: a.slot as EquipSlot } : null;
    case 'unequip': return only('slot') && EQUIP_SLOTS.includes(a.slot as EquipSlot) ? { t: 'unequip', slot: a.slot as EquipSlot } : null;
    case 'relics':
      return only('uids') && Array.isArray(a.uids) && a.uids.length <= 8 && a.uids.every(str) ? { t: 'relics', uids: [...(a.uids as string[])] } : null;
    case 'discard': return only('uid') && str(a.uid) ? { t: 'discard', uid: a.uid } : null;
    case 'socket': return only('gear', 'rune') && str(a.gear) && str(a.rune) ? { t: 'socket', gear: a.gear, rune: a.rune } : null;
    case 'scroll': return only('scroll', 'target') && str(a.scroll) && str(a.target) ? { t: 'scroll', scroll: a.scroll, target: a.target } : null;
    case 'move': return only('uid', 'x', 'y') && str(a.uid) && int(a.x, 64) && int(a.y, 64) ? { t: 'move', uid: a.uid, x: a.x, y: a.y } : null;
    case 'sort': return only() ? { t: 'sort' } : null;
    case 'open': return only('index') && int(a.index, 16) ? { t: 'open', index: a.index } : null;
    case 'fight': return only() ? { t: 'fight' } : null;
    case 'merchant': return only() ? { t: 'merchant' } : null;
    case 'buy': return only('uid') && str(a.uid) ? { t: 'buy', uid: a.uid } : null;
    case 'sell': return only('uid') && str(a.uid) ? { t: 'sell', uid: a.uid } : null;
    case 'buyback': return only('uid') && str(a.uid) ? { t: 'buyback', uid: a.uid } : null;
    case 'identify': return only('uid') && str(a.uid) ? { t: 'identify', uid: a.uid } : null;
    case 'gamble': return only('slot') && GAMBLE_SLOTS.includes(a.slot as Slot) ? { t: 'gamble', slot: a.slot as Slot } : null;
    case 'gambleRune': return only() ? { t: 'gambleRune' } : null;
    case 'absorb': return only('sacrifice', 'target') && str(a.sacrifice) && str(a.target) ? { t: 'absorb', sacrifice: a.sacrifice, target: a.target } : null;
    case 'pick': return only('index') && int(a.index, 2) ? { t: 'pick', index: a.index } : null;
    case 'reroll': return only() ? { t: 'reroll' } : null;
    default: return null;
  }
}

// ---------- comparing two copies of a run ----------

/** A short fingerprint of a string (53-bit cyrb53, as 14 hex digits). Not for secrets, only for spotting differences. */
export function fingerprint(text: string): string {
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  for (let i = 0; i < text.length; i++) {
    const ch = text.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(16).padStart(14, '0');
}

/** The fingerprint of a run as it would be saved. Two copies with the same fingerprint are the same run. */
export function runFingerprint(state: RunState): string {
  return fingerprint(saveRun(state));
}

/**
 * Bumped by hand whenever a rule in code changes how a run plays out (combat,
 * loot, prices). Changes to the data files are caught on their own by GAME_VERSION.
 */
export const RULES_VERSION = 3;

/**
 * Which game a run was started on. The server only accepts actions from a
 * browser on the same version, and records it on every run, so an old run is
 * never checked with new rules.
 */
export const GAME_VERSION = `${RULES_VERSION}-${fingerprint(JSON.stringify([CLASSES, MONSTERS, SKILL_TREES, BASES, RELICS, RUNES, RUNEWORDS, SCROLLS, HARDCORE]))}`;
