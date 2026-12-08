/**
 * The camp between rounds: the merchant (buy, sell, buy back), the gambler, the
 * Seer (Identify, Absorb), and Empower scrolls. Every action works on a RunState
 * and every random roll comes from the run's seed, so camps replay exactly.
 */
import { addToBackpack, findSpot, removeFromBackpack, type EquipSlot } from './inventory.js';
import { RUNES, SCROLLS, empowerChance, generateGear, makeRelic, makeRune, mergeAffix, pick, scrollFamilyFor, socketCategory, type AffixRoll, type GearInstance, type Loot, type RuneInstance, type RunewordDef } from './items.js';
import { RELICS } from './content.js';
import { Rng, seedFromString } from './rng.js';
import { formRuneword, learnRumor, pickHintTarget } from './runes.js';
import type { ActionResult, RunState } from './run.js';
import type { Rarity, Slot } from './types.js';

/** The merchant charges this many times what it pays. */
export const BUY_MARKUP = 3;
/** Affixes an item can hold after Absorbs. */
export const MAX_AFFIXES = 10;
/** Items you can buy back (most recent sales). */
export const BUYBACK_SIZE = 8;

export interface MerchantState {
  /** The round this stock belongs to; it refreshes every round. */
  round: number;
  stock: Loot[];
  /** Items sold this camp visit, buyable back at the price you got. Cleared when the next fight starts. */
  buyback: Loot[];
  /** The runeword this round's rumor is about, if there was one to tell. */
  rumor?: string;
}

const campPhase = (state: RunState): boolean => state.phase === 'camp' || state.phase === 'loot';

function nextUid(state: RunState): string {
  return `i${state.nextUid++}`;
}

/** A fresh, seeded Rng for one camp action. */
function actionRng(state: RunState, what: string): Rng {
  return new Rng(seedFromString(`${state.seed}:${what}:${state.round}:${state.nextUid}`));
}

function findGear(state: RunState, uid: string): { gear: GearInstance; slot?: EquipSlot } | undefined {
  for (const [slot, gear] of Object.entries(state.inventory.equipped) as [EquipSlot, GearInstance | undefined][]) {
    if (gear?.uid === uid) return { gear, slot };
  }
  const loot = state.inventory.backpack.find((p) => p.loot.uid === uid)?.loot;
  return loot?.kind === 'gear' ? { gear: loot } : undefined;
}

// ---------- merchant ----------

/** The merchant's stock for this round, created on first visit. */
export function merchant(state: RunState): MerchantState {
  if (!state.merchant || state.merchant.round !== state.round) {
    const rng = new Rng(seedFromString(`${state.seed}:merchant:${state.round}`));
    const stock: Loot[] = [];
    for (let i = 0; i < 4; i++) {
      const rarity: Rarity = rng.chance(0.4) ? 'magic' : 'common';
      stock.push(generateGear(rng, { itemLevel: state.level, rarity, classId: state.classId, uid: nextUid(state) }));
    }
    const relicIds = Object.keys(RELICS);
    for (let i = 0; i < 2; i++) stock.push(makeRelic(pick(rng, relicIds), nextUid(state)));
    const runeIds = Object.values(RUNES).filter((r) => r.levelReq <= state.level).map((r) => r.id);
    if (runeIds.length > 0) stock.push(makeRune(pick(rng, runeIds), nextUid(state)));
    // One rumor per round, about a runeword you don't know yet (its own random stream).
    const word = pickHintTarget(new Rng(seedFromString(`${state.seed}:rumor:${state.round}`)), state.codex, state.hints, 'rumor', state.level);
    if (word) learnRumor(state.hints, state.codex, word);
    state.merchant = { round: state.round, stock, buyback: state.merchant?.round === state.round ? state.merchant.buyback : [], ...(word ? { rumor: word.id } : {}) };
  }
  return state.merchant;
}

export const buyPrice = (loot: Loot): number => loot.value * BUY_MARKUP;
export const sellPrice = (loot: Loot): number => loot.value;

export function buy(state: RunState, uid: string): ActionResult {
  if (!campPhase(state)) return { ok: false, reason: 'The merchant is only at camp' };
  const shop = merchant(state);
  const index = shop.stock.findIndex((l) => l.uid === uid);
  if (index < 0) return { ok: false, reason: 'Not for sale' };
  const loot = shop.stock[index]!;
  if (state.gold < buyPrice(loot)) return { ok: false, reason: `Costs ${buyPrice(loot)} gold` };
  if (!addToBackpack(state.inventory, loot)) return { ok: false, reason: 'Not enough backpack space' };
  state.gold -= buyPrice(loot);
  shop.stock.splice(index, 1);
  return { ok: true };
}

/** Sells something from the backpack. It can be bought back for the same price until the next fight. */
export function sell(state: RunState, uid: string): ActionResult {
  if (!campPhase(state)) return { ok: false, reason: 'The merchant is only at camp' };
  const loot = removeFromBackpack(state.inventory, uid);
  if (!loot) return { ok: false, reason: 'Only items in the backpack can be sold' };
  state.gold += sellPrice(loot);
  const shop = merchant(state);
  shop.buyback.unshift(loot);
  shop.buyback.length = Math.min(shop.buyback.length, BUYBACK_SIZE);
  return { ok: true };
}

export function buyBack(state: RunState, uid: string): ActionResult {
  if (!campPhase(state)) return { ok: false, reason: 'The merchant is only at camp' };
  const shop = merchant(state);
  const index = shop.buyback.findIndex((l) => l.uid === uid);
  if (index < 0) return { ok: false, reason: 'Not in the buyback list' };
  const loot = shop.buyback[index]!;
  if (state.gold < sellPrice(loot)) return { ok: false, reason: `Costs ${sellPrice(loot)} gold` };
  if (!addToBackpack(state.inventory, loot)) return { ok: false, reason: 'Not enough backpack space' };
  state.gold -= sellPrice(loot);
  shop.buyback.splice(index, 1);
  return { ok: true };
}

// ---------- gambler ----------

/** Gambling odds: usually junk, occasionally a unique. */
const GAMBLE_WEIGHTS: [Rarity, number][] = [['magic', 70], ['rare', 21], ['set', 3], ['unique', 5], ['corrupted', 1]];
export const GAMBLE_SLOTS: Slot[] = ['mainHand', 'offHand', 'helm', 'armor', 'gloves', 'belt', 'boots', 'ring', 'amulet', 'charm'];

export function gamblePrice(level: number): number {
  return 20 + 6 * level;
}

/** Pays gold for an unknown item of the chosen type. Refused (and free) if it can't fit in the backpack. */
export function gamble(state: RunState, slot: Slot): ActionResult & { loot?: GearInstance } {
  if (!campPhase(state)) return { ok: false, reason: 'The gambler is only at camp' };
  if (!GAMBLE_SLOTS.includes(slot)) return { ok: false, reason: 'The gambler does not sell that' };
  const price = gamblePrice(state.level);
  if (state.gold < price) return { ok: false, reason: `Costs ${price} gold` };
  const rng = actionRng(state, 'gamble');
  const total = GAMBLE_WEIGHTS.reduce((s, [, w]) => s + w, 0);
  let roll = rng.next() * total;
  let rarity: Rarity = 'magic';
  for (const [r, w] of GAMBLE_WEIGHTS) {
    roll -= w;
    if (roll < 0) {
      rarity = r;
      break;
    }
  }
  const itemLevel = Math.min(12, state.level + Math.floor(rng.next() * 3));
  const loot = generateGear(rng, { itemLevel, rarity, slot, classId: state.classId, uid: nextUid(state) });
  if (!findSpot(state.inventory, loot.size)) return { ok: false, reason: 'Not enough backpack space' };
  addToBackpack(state.inventory, loot);
  state.gold -= price;
  return { ok: true, loot };
}

/** An unknown rune costs less than an item (user's request, 2026-12-04: the gambler sells runes too). */
export function gambleRunePrice(level: number): number {
  return 10 + 4 * level;
}

/** Runes the gambler can hand over: any up to two levels above yours, so it can pay off early. */
export function gambleRunePool(level: number): string[] {
  return Object.values(RUNES).filter((r) => r.levelReq <= level + 2).map((r) => r.id);
}

/** Pays gold for a random rune. Refused (and free) if it can't fit in the backpack. */
export function gambleRune(state: RunState): ActionResult & { loot?: RuneInstance } {
  if (!campPhase(state)) return { ok: false, reason: 'The gambler is only at camp' };
  const price = gambleRunePrice(state.level);
  if (state.gold < price) return { ok: false, reason: `Costs ${price} gold` };
  const loot = makeRune(pick(actionRng(state, 'gamble-rune'), gambleRunePool(state.level)), nextUid(state));
  if (!addToBackpack(state.inventory, loot)) return { ok: false, reason: 'Not enough backpack space' };
  state.gold -= price;
  return { ok: true, loot };
}

// ---------- the Seer ----------

export function identifyPrice(gear: GearInstance): number {
  return 5 + gear.itemLevel;
}

export function identify(state: RunState, uid: string): ActionResult {
  if (!campPhase(state)) return { ok: false, reason: 'The Seer is only at camp' };
  const found = findGear(state, uid);
  if (!found) return { ok: false, reason: 'That item is not yours' };
  if (found.gear.identified) return { ok: false, reason: 'Already identified' };
  const price = identifyPrice(found.gear);
  if (state.gold < price) return { ok: false, reason: `Costs ${price} gold` };
  state.gold -= price;
  found.gear.identified = true;
  return { ok: true };
}

/**
 * The Seer's sacrifices. The sacrifice is a piece of gear from the backpack; the
 * target is any other piece of your gear, usually one you're wearing.
 */
/** What each kind of item is called when the Seer refuses a mismatched pair. */
const ABSORB_KIND: Partial<Record<string, string>> = {
  mainHand: 'weapon', offHand: 'off-hand item', helm: 'helm', armor: 'body armor', gloves: 'pair of gloves',
  belt: 'belt', boots: 'pair of boots', ring: 'ring', amulet: 'amulet',
};

/**
 * Absorb only joins items of the same kind (user's rule, 2026-12-06): a helm into a helm, a weapon
 * into a weapon (any weapon), a ring into a ring, an off-hand into an off-hand. Undefined when allowed.
 */
export function absorbMismatch(sacrifice: GearInstance, target: GearInstance): string | undefined {
  if (sacrifice.slot === target.slot) return undefined;
  const kind = ABSORB_KIND[target.slot] ?? target.slot;
  return `Only ${/^[aeiou]/.test(kind) ? 'an' : 'a'} ${kind} can be absorbed into ${/^[aeiou]/.test(kind) ? 'an' : 'a'} ${kind}`;
}

function sacrificePair(state: RunState, sacrificeUid: string, targetUid: string): { sacrifice: GearInstance; target: GearInstance } | string {
  if (!campPhase(state)) return 'The Seer is only at camp';
  if (sacrificeUid === targetUid) return 'Choose two different items';
  const sacrifice = findGear(state, sacrificeUid);
  const target = findGear(state, targetUid);
  if (!sacrifice || !target) return 'Both items must be yours';
  if (sacrifice.slot) return 'The sacrifice must come from your backpack, not your body';
  if (sacrifice.gear.slot === 'charm' || target.gear.slot === 'charm') return 'Charms cannot be sacrificed or improved';
  const mismatch = absorbMismatch(sacrifice.gear, target.gear);
  if (mismatch) return mismatch;
  return { sacrifice: sacrifice.gear, target: target.gear };
}

export interface ScrollResult {
  /** Whether the Empower took. A failure strips the item back to +0. */
  success: boolean;
  from: number;
  to: number;
  /** The chance it had. */
  chance: number;
}

/** What a scroll would do to an item: the level it would reach and the chance it takes (or why it can't be used). */
export function scrollPreview(state: RunState, scrollUid: string, targetUid: string): { to: number; chance: number } | string {
  const scroll = state.inventory.backpack.find((p) => p.loot.uid === scrollUid)?.loot;
  if (!scroll || scroll.kind !== 'scroll') return 'That scroll is not in the backpack';
  const target = findGear(state, targetUid)?.gear;
  if (!target) return 'That item is not yours';
  const family = scrollFamilyFor(target.slot);
  if (family !== scroll.family) {
    const fits = SCROLLS.families[scroll.family].fits;
    return family ? `${SCROLLS.families[scroll.family].name} is for ${fits}` : `${target.name} can't be empowered`;
  }
  const to = target.empower + scroll.power;
  return { to, chance: empowerChance(to) };
}

/**
 * Empower with a scroll: the item gains the scroll's power in Empower levels (each level is +1 to
 * every base and affix stat, +1% attack speed). Up to +6 it always works; beyond that it can fail,
 * and a failure strips all of the item's Empower. One roll, at the chance for the level reached.
 * The scroll is used up either way.
 */
export function applyScroll(state: RunState, scrollUid: string, targetUid: string): ActionResult & Partial<ScrollResult> {
  if (state.phase === 'ended') return { ok: false, reason: 'The run is over' };
  const preview = scrollPreview(state, scrollUid, targetUid);
  if (typeof preview === 'string') return { ok: false, reason: preview };
  const target = findGear(state, targetUid)!.gear;
  const from = target.empower;
  const rng = new Rng(seedFromString(`${state.seed}:scroll:${scrollUid}:${targetUid}:${from}`));
  const success = preview.chance >= 1 || rng.chance(preview.chance);
  removeFromBackpack(state.inventory, scrollUid);
  target.empower = success ? preview.to : 0;
  return { ok: true, success, from, to: target.empower, chance: preview.chance };
}

/** Sockets any item can end up with through Absorb, whatever its base (user's rule, 2026-12-04). */
export const MAX_SOCKETS = 6;

/**
 * How many more sockets an item can take through Absorb: up to MAX_SOCKETS, whatever its base
 * (uniques included). Only weapons, body armor, helms and shields hold sockets, and a runeword is
 * complete as it is.
 */
export function socketRoom(gear: GearInstance): number {
  if (!socketCategory(gear.slot) || gear.runeword) return 0;
  return Math.max(0, MAX_SOCKETS - gear.sockets);
}

/** What an Absorb moved: the affix (if any), the sockets, the runes that came in them, and a runeword formed. */
export interface AbsorbResult {
  /** A new affix taken from the sacrifice (only when the two share none). */
  gained?: AffixRoll;
  /** Kept for older callers: true when the affixes grew (see grown) rather than one being added. */
  strengthened?: boolean;
  /** Every affix the two shared: the sacrifice's values were added to the item's (user's rule, 2026-12-06). */
  grown?: AffixRoll[];
  socketsGained: number;
  /** Runes that moved with their sockets, in order. */
  runesMoved: string[];
  /** Runes left behind because the target couldn't take enough sockets (lost with the sacrifice). */
  runesLost: string[];
  runeword?: RunewordDef;
  newDiscovery?: boolean;
}

/** What an Absorb would move, without changing anything (for previews and the checks below). */
export function absorbPlan(sacrifice: GearInstance, target: GearInstance): { socketsGained: number; runesMoved: string[]; runesLost: string[] } {
  const socketsGained = Math.min(sacrifice.sockets, socketRoom(target));
  // Filled sockets move first, runes and all.
  const runesMoved = sacrifice.runes.slice(0, socketsGained);
  return { socketsGained, runesMoved, runesLost: sacrifice.runes.slice(runesMoved.length) };
}

/** The sacrifice's affixes that the item to improve also has. */
export function sharedAffixes(sacrifice: GearInstance, target: GearInstance): AffixRoll[] {
  return sacrifice.affixes.filter((a) => target.affixes.some((t) => t.id === a.id));
}

/**
 * What an Absorb passes on (user's rule, 2026-12-06): when the two items share affixes, every
 * shared one grows by the sacrifice's value (all of them, no roll); when they share none, one of the
 * sacrifice's affixes at random joins the item, unless it already holds MAX_AFFIXES.
 */
export function absorbPool(sacrifice: GearInstance, target: GearInstance): AffixRoll[] {
  const shared = sharedAffixes(sacrifice, target);
  if (shared.length) return shared;
  return target.affixes.length < MAX_AFFIXES ? sacrifice.affixes : [];
}

/**
 * Absorb: sacrifice a backpack item of the same kind as the target (absorbMismatch). Every affix it shares with the target adds its value to the
 * target's (user's rule, 2026-12-06); if they share none, the target gains one random affix from it.
 * The target also takes its sockets (up to MAX_SOCKETS on the target). Filled sockets move
 * first and keep their runes; runes that don't fit are lost with the sacrifice.
 * The sacrifice may be unidentified (a blind gamble), but when an affix is to be
 * gained the target must be identified, or the new affix would be hidden and
 * inactive. A white item that gains an affix becomes magic; a magic item with
 * more than two becomes rare. A white item that gains only sockets stays white,
 * and if the runes that arrive complete a runeword, it forms. A target that already holds
 * MAX_AFFIXES and shares none takes only the sockets, and with no sockets either it is refused.
 */
export function absorb(state: RunState, sacrificeUid: string, targetUid: string): (ActionResult & Partial<AbsorbResult>) {
  const pair = sacrificePair(state, sacrificeUid, targetUid);
  if (typeof pair === 'string') return { ok: false, reason: pair };
  const { sacrifice, target } = pair;
  const hasAffix = sacrifice.affixes.length > 0;
  const plan = absorbPlan(sacrifice, target);
  if (!hasAffix && plan.socketsGained === 0) {
    return { ok: false, reason: sacrifice.sockets > 0 ? `${target.name} can't hold more sockets` : 'Nothing to absorb: that item has no affixes or sockets' };
  }
  if (hasAffix && !target.identified) return { ok: false, reason: 'Identify the item you are improving first' };
  // Shared affixes all grow; with none shared, one random affix joins (if there is room).
  const shared = sharedAffixes(sacrifice, target).map((a) => structuredClone(a));
  const pool = absorbPool(sacrifice, target);
  if (hasAffix && pool.length === 0 && plan.socketsGained === 0) {
    return { ok: false, reason: `${target.name} already holds ${MAX_AFFIXES} affixes and shares none with ${sacrifice.name}` };
  }
  const moving: AffixRoll[] = shared.length ? shared : pool.length ? [structuredClone(pick(actionRng(state, 'absorb'), pool))] : [];
  // Try it on a copy first: arriving runes (and a runeword they form) raise the level requirement,
  // and a worn item may not end up above the player, just as when socketing by hand.
  const worn = Object.values(state.inventory.equipped).some((g) => g?.uid === target.uid);
  if (worn) {
    const trial = structuredClone(target);
    applyAbsorb(trial, sacrifice, plan, moving, [...state.codex]);
    if (trial.levelReq > target.levelReq && trial.levelReq > state.level) return { ok: false, reason: `It would need level ${trial.levelReq}; take it off first` };
  }
  state.nextUid += 1; // advance the action counter so the next Absorb rolls differently
  removeFromBackpack(state.inventory, sacrificeUid);
  const formed = applyAbsorb(target, sacrifice, plan, moving, state.codex);
  const grew = shared.length ? { grown: shared, strengthened: true } : moving[0] ? { gained: moving[0] } : {};
  return { ok: true, ...grew, ...plan, ...formed };
}

function applyAbsorb(
  target: GearInstance,
  sacrifice: GearInstance,
  plan: { socketsGained: number; runesMoved: string[] },
  moving: AffixRoll[],
  codex: string[],
): { runeword?: RunewordDef; newDiscovery: boolean } {
  target.sockets += plan.socketsGained;
  target.runes = [...target.runes, ...plan.runesMoved];
  target.levelReq = Math.max(target.levelReq, ...plan.runesMoved.map((r) => RUNES[r]?.levelReq ?? 0));
  for (const gained of moving) {
    const same = target.affixes.find((a) => a.id === gained.id);
    if (same) mergeAffix(same, structuredClone(gained));
    else target.affixes.push(structuredClone(gained));
  }
  if (moving.length) {
    target.tags = [...new Set([...target.tags, ...sacrifice.tags])];
    if (!target.runeword) {
      if (target.rarity === 'common') target.rarity = 'magic';
      else if (target.rarity === 'magic' && target.affixes.length > 2) target.rarity = 'rare';
    }
  }
  return formRuneword(target, codex);
}
