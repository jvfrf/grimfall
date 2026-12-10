/**
 * When the game makes sounds outside a fight (the arena plays its own): what an action does (buy,
 * equip, open a chest…), what changed in the run (a level, gold, a runeword, a crown), which panel
 * opened (the merchant greets you), and the music for the screen. Cues and files: data/audio.json.
 */
import { BASES, type Action, type RunState } from '@grimfall/core';
import { AUDIO, ambience, hasSound, music, play } from '../audio';
import { nav } from './nav';
import { store } from './store';


type Rarity = 'common' | 'magic' | 'rare' | 'set' | 'unique' | 'corrupted';
const RARITY_ORDER: Rarity[] = ['common', 'magic', 'rare', 'set', 'unique', 'corrupted'];

function bestRarity(loot: unknown): Rarity | undefined {
  if (!Array.isArray(loot)) return undefined;
  let best: Rarity | undefined;
  for (const l of loot as { kind?: string; rarity?: Rarity }[]) {
    if (l.kind !== 'gear' || !l.rarity) continue;
    if (!best || RARITY_ORDER.indexOf(l.rarity) > RARITY_ORDER.indexOf(best)) best = l.rarity;
  }
  return best;
}

const WEAPON_SLOTS = new Set(['mainHand', 'offHand']);
const JEWEL_SLOTS = new Set(['ring1', 'ring2', 'amulet', 'charm']);

type Worn = { name?: string; baseId?: string; base?: string } | undefined;

/** What a piece of armour is made of: data/audio.json equipMaterials, matched on its base's name (the
 * picture you see is the base's), then its own name. */
function materialOf(item: Worn): string {
  const mats = AUDIO.equipMaterials;
  const baseName = BASES[item?.baseId ?? item?.base ?? '']?.name ?? '';
  for (const text of [baseName, item?.name ?? '']) {
    const t = text.toLowerCase();
    for (const [mat, words] of mats.order) if (words.some((w) => t.includes(w))) return mat;
  }
  return mats.default;
}

/** The sound of putting on or taking off what's in a slot: weapons, rings, other jewellery, armour by material. */
function gearSound(slot: string, item: Worn): string {
  const first = (...cues: string[]): string => cues.find((c) => hasSound(c)) ?? cues[cues.length - 1] ?? '';
  if (WEAPON_SLOTS.has(slot)) return 'ui.equip.weapon';
  if (slot === 'ring1' || slot === 'ring2') return first('ui.equip.ring', 'ui.equip.jewel');
  if (JEWEL_SLOTS.has(slot)) return 'ui.equip.jewel';
  return first(`ui.equip.${materialOf(item)}`, 'ui.equip.armor');
}

/** Captured before an action, for sounds that depend on what was there (the chest's sparkle). */
export function beforeAction(run: RunState, a: Action): Before {
  if (a.t === 'open') return { sparkle: run.chests[a.index]?.sparkle };
  if (a.t === 'unequip') return { worn: (run.inventory.equipped as Record<string, Worn>)[a.slot] };
  return {};
}

interface Before {
  sparkle?: number;
  /** What was in the slot being emptied. */
  worn?: Worn;
}

/** The sound of an action the player took, once it is done. */
export function actionSound(run: RunState, a: Action, result: unknown, before: Before = {}): void {
  const r = result as { ok?: boolean; success?: boolean; reason?: string; loot?: unknown; item?: { rarity?: Rarity }; gear?: { rarity?: Rarity } } | undefined;
  if (r && r.ok === false) {
    if ((a.t === 'buy' || a.t === 'gamble' || a.t === 'gambleRune' || a.t === 'buyback') && /gold/i.test(r.reason ?? '')) play('voice.merchant.poor', { interrupt: true });
    else play('ui.error');
    return;
  }
  switch (a.t) {
    case 'learn':
      play('skill.learn');
      return;
    case 'equip': {
      const slot = a.slot ?? Object.entries(run.inventory.equipped).find(([, g]) => g?.uid === a.uid)?.[0] ?? '';
      play(gearSound(slot, (run.inventory.equipped as Record<string, Worn>)[slot]));
      return;
    }
    case 'unequip':
      play(gearSound(a.slot, before.worn));
      return;
    case 'relics':
      play('ui.equip.jewel');
      return;
    case 'move':
    case 'sort':
      play('ui.drop');
      return;
    case 'discard':
      play('ui.discard');
      return;
    case 'socket':
      play('socket.rune');
      return;
    case 'scroll':
      // an Empower that fails tears the scroll
      play(r?.success === false && hasSound('scroll.torn') ? 'scroll.torn' : 'scroll.use');
      return;
    case 'open': {
      play(`chest.open.${before.sparkle ?? 0}`);
      const best = bestRarity(r?.loot);
      if (best) setTimeout(() => play(`loot.${best}`), 450);
      return;
    }
    case 'buy':
    case 'buyback':
      play('merchant.buy');
      play('voice.merchant.buy', { interrupt: true });
      return;
    case 'sell':
      play('merchant.sell');
      play('voice.merchant.sell', { interrupt: true });
      return;
    case 'identify':
      play('identify');
      play('voice.seer.identify', { interrupt: true });
      return;
    case 'absorb':
      play('altar.absorb');
      play('voice.seer.absorb', { interrupt: true });
      return;
    case 'gamble':
    case 'gambleRune': {
      play('gamble.roll');
      const got = r?.item?.rarity ?? r?.gear?.rarity ?? bestRarity(r?.loot);
      if (got) setTimeout(() => play(RARITY_ORDER.indexOf(got) >= 2 ? 'voice.gambler.win' : 'voice.gambler.lose'), 500);
      return;
    }
    case 'reroll':
      play('chest.reroll');
      return;
    default:
      return;
  }
}

// ---------- what changed since the last screen drawn ----------

interface Seen {
  run: RunState | null;
  level: number;
  gold: number;
  codex: number;
  crowns: number;
  phase: string;
  left: string | null;
  view: string;
}

let seen: Seen | null = null;

/** Called after every redraw: music for the screen, and sounds for what changed in the run. */
export function afterRender(): void {
  const run = store.run;
  const view = nav.view;
  // Music by screen (the fight screen sets its own when the fight starts).
  if (view === 'title' || view === 'classPick' || view === 'online' || !run) {
    music('music.title');
    ambience(null);
  } else if (view !== 'fight') {
    if (run.phase === 'ended') {
      music(null);
      ambience(null);
    } else {
      music('music.camp');
      ambience('ambience.camp');
    }
  }

  const now: Seen = {
    run,
    level: run?.level ?? 0,
    gold: run?.gold ?? 0,
    codex: run?.codex.length ?? 0,
    crowns: run?.crowns ?? 0,
    phase: run?.phase ?? '',
    left: nav.left ?? null,
    view,
  };
  const was = seen;
  seen = now;
  if (!run || !was) return;
  if (was.run !== run) {
    // A new run (or a run continued): the narrator and the hero, only for a run just begun.
    if (run.phase === 'starter' && run.history.length === 0 && run.round <= 1) {
      play(run.daily ? 'voice.narrator.daily' : 'voice.narrator.run_start', { always: true });
      setTimeout(() => play(`voice.${run.classId}.run_start`, { always: true }), 4500);
    }
    return;
  }
  if (now.level > was.level) {
    play('stinger.level_up');
    play(`voice.${run.classId}.level_up`);
  }
  if (now.gold > was.gold && view !== 'fight') play('gold.gain');
  if (now.codex > was.codex) play('runeword.forged');
  if (now.crowns > was.crowns) {
    play('stinger.crown');
    play(`voice.${run.classId}.crowned`, { always: true });
    setTimeout(() => play('voice.narrator.crowned', { always: true }), 3500);
  }
  if (now.phase === 'ended' && was.phase !== 'ended') {
    play('stinger.run_over');
    setTimeout(() => play('voice.narrator.run_over', { always: true }), 2000);
  }
  if (now.left !== was.left && now.left) {
    play('ui.open');
    if (now.left === 'merchant') play('voice.merchant.greet', { interrupt: true });
    if (now.left === 'gambler') play('voice.gambler.greet', { interrupt: true });
    if (now.left === 'seer') play('voice.seer.greet', { interrupt: true });
  } else if (!now.left && was.left) play('ui.close');
}

/** A fight begins: its music, and who speaks first (a boss, the throne's herald, the narrator). */
export function fightStartSound(role: string, zoneFirst: string | undefined, bossLine: () => void): void {
  const throne = role === 'pretender' || role === 'challenger' || role === 'king';
  music(throne ? 'music.throne' : role === 'boss' || role === 'elite' ? 'music.boss' : 'music.fight');
  ambience(null);
  if (role === 'pretender') {
    // the first throne round: the narrator, then the herald
    play('voice.narrator.throne', { always: true });
    setTimeout(() => play('voice.throne.pretender', { always: true }), 3200);
  } else if (throne) play(`voice.throne.${role}`, { always: true });
  else if (role === 'boss' || role === 'elite') {
    play('voice.narrator.boss', { always: true });
    setTimeout(bossLine, 2500);
  } else if (zoneFirst) play(`voice.narrator.zone.${zoneFirst}`, { always: true });
}

/** A fight ends: a short sting, and the hero (or the throne's herald) has a word. */
export function fightEndSound(won: boolean, classId: string, role: string): void {
  play(won ? 'stinger.victory' : 'stinger.defeat', { always: true });
  if (won && role === 'king') setTimeout(() => play('voice.throne.defeated', { always: true }), 1200);
  else if (won) setTimeout(() => play(`voice.${classId}.victory`), 900);
}
