/**
 * What a player's browser may know about an online run.
 *
 * The server keeps the whole run. The browser gets a copy with three things
 * taken out, so nobody can read the game's memory and foresee a roll:
 *
 *  - the seed (every roll comes from it);
 *  - what lies in chests that haven't been opened;
 *  - the hidden affixes, name and design of unidentified items.
 *
 * Actions that roll dice or reveal something (SERVER_ACTIONS) are therefore
 * done by the server, which sends back the new copy. Every other action only
 * moves known things around, so the browser applies it at once and the server
 * repeats it; both then compare fingerprints of the redacted copy.
 */
import type { Action } from './actions.js';
import { fingerprint } from './actions.js';
import type { GearInstance, Loot } from './items.js';
import { saveRun, type RunState } from './run.js';

/** The seed a browser's copy of an online run carries in place of the real one. */
export const HIDDEN_SEED = 'hidden';

/** Actions only the server can do: they roll dice, or reveal what was hidden. */
export const SERVER_ACTIONS: ReadonlySet<Action['t']> = new Set<Action['t']>([
  'open', 'fight', 'merchant', 'gamble', 'gambleRune', 'scroll', 'absorb', 'identify', 'reroll',
]);

/** Trading rolls the merchant's stock when he hasn't been visited this round, so then it's the server's too. */
const TRADES: ReadonlySet<Action['t']> = new Set<Action['t']>(['buy', 'sell', 'buyback']);

/** Whether the server must do this action on this run (it rolls dice or reveals something). */
export function isServerAction(a: Action, state: RunState): boolean {
  if (SERVER_ACTIONS.has(a.t)) return true;
  return TRADES.has(a.t) && state.merchant?.round !== state.round;
}

/** A hidden affix as the browser sees it: one is there, but not what it is (numbered, as affix ids are unique on an item). */
const hiddenAffix = (n: number) => ({ id: `hidden${n}`, name: '?', kind: 'prefix' as const, stats: {} });

/** An unidentified item as the browser sees it: its base, but none of what rolled on it. */
export function redactGear(gear: GearInstance): GearInstance {
  if (gear.identified || gear.affixes.length === 0) return gear;
  const { fixedId: _hidden, ...rest } = gear;
  return { ...rest, name: gear.baseName, affixes: gear.affixes.map((_, n) => hiddenAffix(n + 1)) };
}

function redactLoot(loot: Loot): Loot {
  return loot.kind === 'gear' ? redactGear(loot) : loot;
}

/** The browser's copy of an online run (a new object; the run itself is untouched). */
export function redactRun(state: RunState): RunState {
  const copy = structuredClone(state);
  copy.seed = HIDDEN_SEED;
  // Unopened chests: only how brightly they sparkle.
  copy.chests = copy.chests.map((c) => ({ sparkle: c.sparkle, loot: [] }));
  const inv = copy.inventory;
  for (const [slot, gear] of Object.entries(inv.equipped)) if (gear) (inv.equipped as Record<string, GearInstance>)[slot] = redactGear(gear);
  inv.backpack = inv.backpack.map((p) => ({ ...p, loot: redactLoot(p.loot) }));
  if (copy.merchant) {
    copy.merchant.stock = copy.merchant.stock.map(redactLoot);
    copy.merchant.buyback = copy.merchant.buyback.map(redactLoot);
  }
  // Throne candidates: everything is scouted but their relics (except any the Eye of the Usurper showed).
  for (const ref of copy.schedule) {
    for (const c of ref.candidates ?? []) c.parts.relics = c.parts.relics.filter((r) => c.seen?.includes(r));
  }
  return copy;
}

/**
 * Takes hidden things out of anything the server sends along with a run (an
 * action's result): every unidentified item in it is redacted, wherever it is.
 */
export function redactDeep<T>(value: T): T {
  if (Array.isArray(value)) return value.map((v) => redactDeep(v)) as T;
  if (value && typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    if (obj.kind === 'gear' && typeof obj.identified === 'boolean' && Array.isArray(obj.affixes)) return redactGear(obj as unknown as GearInstance) as T;
    return Object.fromEntries(Object.entries(obj).map(([k, v]) => [k, redactDeep(v)])) as T;
  }
  return value;
}

/** The fingerprint both sides compare in an online run: of the browser's (redacted) copy. */
export function onlineFingerprint(state: RunState): string {
  return fingerprint(saveRun(state.seed === HIDDEN_SEED ? state : redactRun(state)));
}
