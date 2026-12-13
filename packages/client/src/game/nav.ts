/**
 * Which screen and panels are showing. The run's own phase decides the screen
 * (starter chests, loot, camp, the end); this holds the rest: menus, the D2
 * half-screen panels, a fight being watched, a chest just opened, the Seer's altar.
 */
import type { Build, FightRecord, FightResult, Loot, Sparkle, Team } from '@grimfall/core';

export type View = 'title' | 'classPick' | 'run' | 'fight' | 'online';
/** Left half of the screen, like D2's character, stash and trade windows. */
export type LeftPanel = 'character' | 'merchant' | 'gambler' | 'seer' | 'codex' | 'road';
/** Right half of the screen, like D2's inventory and skill tree. */
export type RightPanel = 'inventory' | 'skills';
export type MerchantTab = 'gear' | 'misc' | 'buyback';

export interface Reveal {
  sparkle: Sparkle;
  index: number;
  loot: Loot[];
  /** Loot that didn't fit in the backpack, sold on the spot: uid → gold. */
  sold: Record<string, number>;
  /** A torn recipe found in the chest (runeword id), if it taught something new. */
  recipe?: string;
  starter: boolean;
}

export interface WatchedFight {
  result: FightResult;
  record: FightRecord;
  left: Build;
  right: Team;
  names: [string, string];
  round: number;
  /** The zone the fight was in (a zone id, or 'throne'), for its backdrop. */
  zone?: string;
  /** Level, gold and soul stones before the fight, for the results panel. */
  levelBefore: number;
  goldBefore: number;
  stonesBefore: number;
  historyBefore: number;
  /** Online throne rounds: what the fight meant on the throne (from the server). */
  throne?: ThroneOutcome;
  /** The opponent's role (mob, pack, boss, elite, pretender, challenger, king), for the music and voices. */
  role?: string;
  /** The first fight in a new zone (the narrator names it). */
  newZone?: string;
}

/** What a throne fight meant online: a crowning, or a real King's defense held or lost. */
export interface ThroneOutcome {
  crowned?: { id: string; retired?: string };
  defense?: { kingId: string; held: boolean; jewels: number; dethroned: boolean };
}

export const nav = {
  view: 'title' as View,
  /** Both side windows are always open (docked); these say which content they show. */
  // Camp opens on the Seer's window, however you arrive (user's rule, 2026-12-06).
  left: 'seer' as LeftPanel,
  right: 'inventory' as RightPanel,
  merchantTab: 'gear' as MerchantTab,
  /** Which of the class's three skill trees is showing. */
  skillTab: 0,
  /** Items placed on the Seer's altar (by uid). They stay where they are until the Seer acts. */
  altar: { sacrifice: null as string | null, target: null as string | null },
  reveal: null as Reveal | null,
  /** The class pick starts an online run (from the online screen) rather than an offline one. */
  onlinePick: false,
  /** ...and that online run is today's Daily Run. */
  dailyPick: false,
  /** ...or a Hardcore run (picked on the road: Hardcore or Normal). */
  hardcorePick: false,
  fight: null as WatchedFight | null,
  /** Set by main.ts: redraws the current screen. */
  render: (): void => {},
  go(view: View): void {
    this.view = view;
    this.render();
  },
  /** Switches the left window (NPCs, character, waypoint, Codex). */
  openLeft(panel: LeftPanel): void {
    this.left = panel;
    if (panel === 'merchant' || panel === 'gambler' || panel === 'seer') this.right = 'inventory';
    this.render();
  },
  /** Switches the right window between the inventory and the skill tree. */
  openRight(panel: RightPanel): void {
    this.right = panel;
    this.render();
  },
};
