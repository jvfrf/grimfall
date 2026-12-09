/**
 * Online runs hide the seed, unopened chests and unidentified affixes from the
 * browser (redact.ts). This only works if every action the browser does on its
 * own gives, on its redacted copy, exactly the redacted version of what the
 * server gets on the real run. These tests play many runs with a random player
 * and check that after every single action, and that nothing hidden leaks.
 */
import { describe, expect, it } from 'vitest';
import { applyAction, type Action } from '../src/actions.js';
import { GAMBLE_SLOTS } from '../src/camp.js';
import { SKILL_TREES } from '../src/content.js';
import { EQUIP_SLOTS } from '../src/inventory.js';
import { HIDDEN_SEED, isServerAction, onlineFingerprint, redactDeep, redactRun } from '../src/redact.js';
import { Rng } from '../src/rng.js';
import { loadRun, newRun, saveRun, type RunState } from '../src/run.js';
import { CLASS_PLANS } from '../scripts/bot.js';

const CLASSES = Object.keys(SKILL_TREES);

function nextAction(run: RunState, rng: Rng, plan: string[]): Action {
  const pick = <T>(list: T[]): T | undefined => (list.length ? list[Math.floor(rng.next() * list.length)] : undefined);
  const pack = run.inventory.backpack.map((p) => p.loot);
  const worn = Object.values(run.inventory.equipped).flatMap((g) => (g ? [g] : []));
  const anyUid = (): string => pick([...pack, ...worn])?.uid ?? 'nothing';
  if (run.phase === 'starter' || run.phase === 'loot') return { t: 'open', index: Math.floor(rng.next() * Math.max(1, run.chests.length)) };
  const skills = SKILL_TREES[run.classId]!.skills.map((s) => s.id);
  const roll = rng.next();
  if (roll < 0.12) return { t: 'learn', skill: (rng.next() < 0.8 ? pick(plan) : pick(skills)) ?? 'nothing' };
  if (roll < 0.2) return { t: 'fight' };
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

/** Nothing the browser holds may carry a hidden thing. */
function assertNothingHidden(copy: RunState, real: RunState): void {
  expect(copy.seed).toBe(HIDDEN_SEED);
  for (const c of copy.chests) expect(c.loot).toEqual([]);
  const text = saveRun(copy);
  // The real seed never appears, and no unidentified item's real name or affixes do.
  expect(text.includes(`"seed":${JSON.stringify(real.seed)}`)).toBe(false);
  const all = [...Object.values(real.inventory.equipped), ...real.inventory.backpack.map((p) => p.loot)];
  for (const g of all) {
    if (g?.kind !== 'gear' || g.identified || g.affixes.length === 0) continue;
    for (const a of g.affixes) expect(text.includes(`"id":"${a.id}"`) && !copyHasIdentified(copy, a.id)).toBe(false);
  }
}

function copyHasIdentified(copy: RunState, affixId: string): boolean {
  const all = [...Object.values(copy.inventory.equipped), ...copy.inventory.backpack.map((p) => p.loot), ...(copy.merchant?.stock ?? []), ...(copy.merchant?.buyback ?? [])];
  return all.some((g) => g?.kind === 'gear' && (g.identified || g.affixes.length === 0) && g.affixes.some((a) => a.id === affixId));
}

interface Totals {
  local: number;
  server: number;
}

/** The real game's split: the server holds the run; the browser holds the redacted copy and does only local actions itself. */
function playSplit(seed: string, classId: string, maxActions: number, totals: Totals): void {
  const rng = new Rng(Number.parseInt(seed.slice(0, 8), 16));
  const plans = Object.values(CLASS_PLANS[classId] ?? {});
  const plan = plans[totals.server % Math.max(1, plans.length)] ?? [];
  let real = newRun(seed, classId);
  let browser = redactRun(real);
  for (let i = 0; i < maxActions && real.phase !== 'ended'; i++) {
    const action = nextAction(browser, rng, plan);
    real = loadRun(saveRun(real));
    if (isServerAction(action, browser)) {
      // Sent to the server: it acts on the real run, and the browser takes the new copy and a redacted result.
      const result = redactDeep(applyAction(real, action));
      browser = loadRun(saveRun(redactRun(real)));
      expect(JSON.stringify(result).includes(`"seed":${JSON.stringify(seed)}`)).toBe(false);
      totals.server++;
    } else {
      applyAction(browser, action);
      applyAction(real, action);
      totals.local++;
    }
    expect(onlineFingerprint(browser)).toBe(onlineFingerprint(real));
    assertNothingHidden(browser, real);
  }
}

describe('online runs: the browser copy', () => {
  it('stays the redacted copy of the real run through hundreds of runs', () => {
    const totals: Totals = { local: 0, server: 0 };
    for (let n = 0; n < 150; n++) {
      const seed = (0x9e3779b9 * (n + 1) >>> 0).toString(16).padStart(8, '0') + 'a1b2c3d4e5f60718293a4b5c';
      playSplit(seed, CLASSES[n % CLASSES.length]!, 160, totals);
    }
    expect(totals.local).toBeGreaterThan(4000);
    expect(totals.server).toBeGreaterThan(3000);
  });

  it('hides chests, the seed and unidentified items', () => {
    const real = newRun('0123456789abcdef0123456789abcdef', 'reaver');
    const copy = redactRun(real);
    expect(copy.seed).toBe(HIDDEN_SEED);
    expect(copy.chests.length).toBe(real.chests.length);
    expect(copy.chests.every((c, i) => c.loot.length === 0 && c.sparkle === real.chests[i]!.sparkle)).toBe(true);
    expect(real.chests.some((c) => c.loot.length > 0)).toBe(true);
  });

  it('a long string seed plays the same every time', () => {
    const a = newRun('feedfacecafebeef0011223344556677', 'templar');
    const b = newRun('feedfacecafebeef0011223344556677', 'templar');
    expect(saveRun(a)).toBe(saveRun(b));
    expect(saveRun(newRun('feedfacecafebeef0011223344556678', 'templar'))).not.toBe(saveRun(a));
  });
});
