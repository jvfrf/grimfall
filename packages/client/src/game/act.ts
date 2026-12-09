/**
 * The ways the screens change a run.
 *
 * act() is for actions that only move known things around (equip, move, sort,
 * learn...): applied at once and, online, queued for the server to repeat.
 *
 * roll() is for any action, including the ones that roll dice or reveal
 * something (open a chest, fight, gamble, identify...). Offline it is act()
 * straight away. In an online run those actions are done by the server, which
 * keeps the seed and what's hidden (core/redact.ts): roll() waits for its
 * answer and the run is replaced by the server's copy.
 */
import { applyAction, currentOpponent, isServerAction, opponentTeam, runBuild, type Action, type ActionResults, type Build, type RunState, type Team } from '@grimfall/core';
import type { ThroneOutcome } from './nav';
import { doOnServer, online, record } from './online';
import { store } from './store';
import { actionSound, beforeAction } from './sounds';
import { toast } from './ui';

/** Both sides of a fight as they stood before it, for the fight screen to play it out. */
export interface FightSides {
  left: Build;
  right: Team;
}

export interface Rolled<A extends Action> {
  result: ActionResults[A['t']];
  fight?: FightSides;
  /** Online throne fights: a crowning, or a real King's defense. */
  throne?: ThroneOutcome;
}

export function act<A extends Action>(run: RunState, a: A): ActionResults[A['t']] {
  if (online.active && isServerAction(a, run)) throw new Error(`"${a.t}" is the server's to do: use roll()`);
  const before = beforeAction(run, a);
  const result = applyAction(run, a);
  record(run, a);
  actionSound(run, a, result, before);
  return result;
}

/** True while an action waits for the server: the screens ignore clicks that would start another. */
export let rolling = false;

/**
 * Any action, done where it must be. Resolves to null when it couldn't be done
 * (the server can't be reached, or is busy with the last one); the player has
 * already been told why.
 */
export async function roll<A extends Action>(run: RunState, a: A): Promise<Rolled<A> | null> {
  if (!online.active || !isServerAction(a, run)) {
    const opponent = a.t === 'fight' ? currentOpponent(run) : undefined;
    const fight = opponent ? { left: runBuild(run), right: opponentTeam(opponent, run.seed) } : undefined;
    return { result: act(run, a), ...(fight ? { fight } : {}) };
  }
  if (rolling) return null;
  rolling = true;
  try {
    const before = beforeAction(run, a);
    const res = await doOnServer(run, a);
    actionSound(store.run ?? run, a, res.result, before);
    return { result: res.result as ActionResults[A['t']], ...(res.fight ? { fight: res.fight } : {}), ...(res.throne ? { throne: res.throne } : {}) };
  } catch (err) {
    toast(err instanceof Error ? err.message : 'Something went wrong', 'error');
    return null;
  } finally {
    rolling = false;
  }
}

let stocking: RunState | null = null;

/**
 * The merchant lays out a new stock on the first camp visit of each round. Offline that's immediate; online
 * the server rolls it, and the camp is drawn again when it arrives (the merchant's window says he's busy).
 */
export function stockMerchant(run: RunState): void {
  if (run.merchant?.round === run.round || run.phase === 'ended') return;
  if (!online.active) {
    act(run, { t: 'merchant' });
    store.persist();
    return;
  }
  if (stocking === run) return;
  stocking = run;
  void roll(run, { t: 'merchant' }).then((done) => {
    stocking = null;
    if (done) store.changed();
  });
}
