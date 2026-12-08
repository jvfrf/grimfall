/**
 * The online game's promise: the server, replaying a player's actions on its own
 * copy of the run, ends up with exactly the browser's run. These tests play
 * hundreds of runs with a random player that tries every kind of action (many of
 * them refused), and after each one compare the browser's copy with a server
 * copy that, like the real server, is saved and reloaded between every action.
 */
import { describe, expect, it } from 'vitest';
import { applyAction, parseAction, runFingerprint, GAME_VERSION, type Action } from '../src/actions.js';
import { GAMBLE_SLOTS } from '../src/camp.js';
import { SKILL_TREES } from '../src/content.js';
import { EQUIP_SLOTS } from '../src/inventory.js';
import { Rng } from '../src/rng.js';
import { loadRun, newRun, saveRun, type RunState } from '../src/run.js';
import { CLASS_PLANS } from '../scripts/bot.js';

const CLASSES = Object.keys(SKILL_TREES);

/** A player who mostly does sensible things and sometimes tries nonsense. */
function nextAction(run: RunState, rng: Rng, plan: string[]): Action {
  const pick = <T>(list: T[]): T | undefined => (list.length ? list[Math.floor(rng.next() * list.length)] : undefined);
  const pack = run.inventory.backpack.map((p) => p.loot);
  const anyUid = (): string => pick(pack)?.uid ?? 'nothing';
  if (run.phase === 'starter' || run.phase === 'loot') return { t: 'open', index: Math.floor(rng.next() * Math.max(1, run.chests.length)) };
  const skills = SKILL_TREES[run.classId]!.skills.map((s) => s.id);
  const roll = rng.next();
  if (roll < 0.12) return { t: 'learn', skill: (rng.next() < 0.8 ? pick(plan) : pick(skills)) ?? 'nothing' };
  if (roll < 0.22) return { t: 'fight' };
  const options: (() => Action)[] = [
    () => ({ t: 'merchant' }),
    () => ({ t: 'buy', uid: pick(run.merchant?.stock ?? [])?.uid ?? 'nothing' }),
    () => ({ t: 'sell', uid: anyUid() }),
    () => ({ t: 'buyback', uid: pick(run.merchant?.buyback ?? [])?.uid ?? 'nothing' }),
    () => ({ t: 'identify', uid: anyUid() }),
    () => ({ t: 'equip', uid: anyUid() }),
    () => ({ t: 'equip', uid: anyUid(), slot: pick(EQUIP_SLOTS)! }),
    () => ({ t: 'unequip', slot: pick(EQUIP_SLOTS)! }),
    () => ({ t: 'gamble', slot: pick(GAMBLE_SLOTS)! }),
    () => ({ t: 'gambleRune' }),
    () => ({ t: 'socket', gear: anyUid(), rune: pick(pack.filter((l) => l.kind === 'rune'))?.uid ?? 'nothing' }),
    () => ({ t: 'scroll', scroll: pick(pack.filter((l) => l.kind === 'scroll'))?.uid ?? 'nothing', target: anyUid() }),
    () => ({ t: 'absorb', sacrifice: anyUid(), target: anyUid() }),
    () => ({ t: 'move', uid: anyUid(), x: Math.floor(rng.next() * 10), y: Math.floor(rng.next() * 6) }),
    () => ({ t: 'sort' }),
    () => ({ t: 'relics', uids: pack.filter((l) => l.kind === 'relic' && rng.next() < 0.6).map((l) => l.uid) }),
    () => ({ t: 'discard', uid: anyUid() }),
  ];
  return pick(options)!();
}

interface Totals {
  actions: number;
  fights: number;
  refused: number;
}

/** Plays one run on two copies: the browser's (kept in memory) and the server's (saved and reloaded each step). */
function playBoth(seed: number, classId: string, maxActions: number, totals: Totals): void {
  const rng = new Rng(seed * 7919 + 13);
  const plans = Object.values(CLASS_PLANS[classId] ?? {});
  const plan = plans[seed % plans.length] ?? [];
  const browser = newRun(seed, classId);
  let server = saveRun(newRun(seed, classId));
  for (let i = 0; i < maxActions && browser.phase !== 'ended'; i++) {
    const action = nextAction(browser, rng, plan);
    const sent = JSON.stringify(action);
    const mine = applyAction(browser, action);

    // The server's side: parse what arrived, load the run, apply, save.
    const parsed = parseAction(JSON.parse(sent));
    expect(parsed).toEqual(action);
    const theirs = loadRun(server);
    const result = applyAction(theirs, parsed!);
    server = saveRun(theirs);

    expect(runFingerprint(theirs)).toBe(runFingerprint(browser));
    expect(JSON.stringify(result)).toBe(JSON.stringify(mine));
    totals.actions++;
    if (action.t === 'fight' && typeof mine === 'object' && mine && 'ok' in mine && mine.ok) totals.fights++;
    if (typeof mine === 'object' && mine && 'ok' in mine && !mine.ok) totals.refused++;
  }
}

describe('server replay', () => {
  it('matches the browser after every action, over 1,000 fights', () => {
    const totals: Totals = { actions: 0, fights: 0, refused: 0 };
    let seed = 1;
    while (totals.fights < 1000) {
      playBoth(seed, CLASSES[seed % CLASSES.length]!, 400, totals);
      seed++;
    }
    console.log(`replayed ${totals.actions} actions, ${totals.fights} fights, ${totals.refused} refused, ${seed - 1} runs`);
    expect(totals.fights).toBeGreaterThanOrEqual(1000);
    expect(totals.refused).toBeGreaterThan(100); // the random player did try things the rules refuse
  }, 240_000);

  it('a saved run reloads to the very same run', () => {
    for (let seed = 1; seed <= 30; seed++) {
      const run = newRun(seed, CLASSES[seed % CLASSES.length]!);
      const text = saveRun(run);
      expect(saveRun(loadRun(text))).toBe(text);
    }
  });
});

describe('parseAction', () => {
  it('accepts every well-formed action', () => {
    const good: Action[] = [
      { t: 'learn', skill: 'frenzy' }, { t: 'equip', uid: 'u1' }, { t: 'equip', uid: 'u1', slot: 'ring2' },
      { t: 'unequip', slot: 'helm' }, { t: 'relics', uids: ['a', 'b'] }, { t: 'discard', uid: 'u1' },
      { t: 'socket', gear: 'g', rune: 'r' }, { t: 'scroll', scroll: 's', target: 'g' }, { t: 'move', uid: 'u', x: 3, y: 2 },
      { t: 'sort' }, { t: 'open', index: 2 }, { t: 'fight' }, { t: 'merchant' }, { t: 'buy', uid: 'u' }, { t: 'sell', uid: 'u' },
      { t: 'buyback', uid: 'u' }, { t: 'identify', uid: 'u' }, { t: 'gamble', slot: 'ring' }, { t: 'gambleRune' },
      { t: 'absorb', sacrifice: 'a', target: 'b' },
    ];
    for (const a of good) expect(parseAction(JSON.parse(JSON.stringify(a)))).toEqual(a);
  });

  it('refuses anything else', () => {
    const bad: unknown[] = [
      null, 3, 'fight', [], {}, { t: 'win' }, { t: 'fight', gold: 9999 }, { t: 'buy' }, { t: 'buy', uid: 7 },
      { t: 'buy', uid: 'x'.repeat(65) }, { t: 'move', uid: 'u', x: -1, y: 0 }, { t: 'move', uid: 'u', x: 1.5, y: 0 },
      { t: 'equip', uid: 'u', slot: 'tail' }, { t: 'gamble', slot: 'crown' }, { t: 'relics', uids: 'a' },
      { t: 'relics', uids: Array(9).fill('a') }, { t: 'open', index: 99 }, { t: 'unequip', slot: '__proto__' },
    ];
    for (const b of bad) expect(parseAction(b)).toBeNull();
  });

  it('names the game version', () => {
    expect(GAME_VERSION).toMatch(/^\d+-[0-9a-f]{14}$/);
  });
});
