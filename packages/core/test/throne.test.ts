/**
 * Online throne rounds: the server offers three builds (real players' or dev-made Kings filling in), the
 * player scouts them without their relics and picks one, and that exact build is fought.
 */
import { describe, expect, it } from 'vitest';
import { applyAction, parseAction } from '../src/actions.js';
import { onlineFingerprint, redactRun } from '../src/redact.js';
import {
  DEV_PREFIX, KING_POOL, currentOpponent, fightRound, newRun, opponentTeam, partsOf, pickOpponent, roundInCycle,
  type RunState, type ThroneCandidate,
} from '../src/run.js';

/** Plays a run with no fights lost on paper: jumps it to a throne round (as if it got there). */
function atThrone(round: number): RunState {
  const run = newRun('aa11bb22cc33dd44ee55ff6600112233', 'templar');
  run.phase = 'camp';
  run.round = round;
  run.level = round;
  return run;
}

/** A real player's build as the server would offer it: another run's parts, with relics slotted. */
function playerCandidate(round: number, owner: string): ThroneCandidate {
  const other = newRun(`${owner}0000000000000000000000000000`.slice(0, 32), 'reaver');
  const parts = partsOf(other, true);
  parts.level = round;
  parts.relics = ['vial_of_mending', 'rage_draught'];
  return { id: `id-${owner}`, owner, name: `${owner}'s Reaver`, tier: 'pretender', round, parts };
}

function devCandidate(round: number): ThroneCandidate {
  const k = KING_POOL.pretender[0]!;
  return { id: `${DEV_PREFIX}${k.id}`, owner: 'The house', name: k.name, tier: 'pretender', round, parts: { classId: k.classId, level: k.level, skills: k.skills, equipped: k.equipped, charms: k.charms, relics: k.relics } };
}

describe('online throne rounds', () => {
  it('waits for a pick, then fights exactly the picked build', () => {
    const run = atThrone(10);
    const ref = currentOpponent(run)!;
    expect(roundInCycle(ref.round)).toBe(10);
    ref.candidates = [playerCandidate(10, 'ash'), playerCandidate(10, 'bone'), devCandidate(10)];
    expect(fightRound(run)).toEqual({ ok: false, reason: 'Choose your opponent first' });
    expect(pickOpponent(run, 5).ok).toBe(false);
    expect(pickOpponent(run, 1).ok).toBe(true);
    expect(ref.name).toBe("Pretender: bone's Reaver");
    const team = opponentTeam(ref);
    expect(Array.isArray(team)).toBe(false);
    expect((team as { relics: unknown[] }).relics.length).toBe(2);
    const fought = fightRound(run);
    expect(fought.ok).toBe(true);
    expect(fought.ok && fought.record.throneId).toBe('id-bone');
  });

  it('a dev-made King filling in fights as the offline one does', () => {
    const run = atThrone(10);
    const ref = currentOpponent(run)!;
    const offline = JSON.stringify(opponentTeam({ ...ref, id: KING_POOL.pretender[0]!.id }));
    ref.candidates = [devCandidate(10)];
    pickOpponent(run, 0);
    expect(JSON.stringify(opponentTeam(ref))).toBe(offline);
  });

  it('shows candidates to the browser without their relics, unless the Eye saw one', () => {
    const run = atThrone(11);
    const ref = currentOpponent(run)!;
    const seen = playerCandidate(11, 'cinder');
    seen.seen = ['rage_draught'];
    ref.candidates = [playerCandidate(11, 'dusk'), seen];
    const copy = redactRun(run);
    const cands = currentOpponent(copy)!.candidates!;
    expect(cands[0]!.parts.relics).toEqual([]);
    expect(cands[1]!.parts.relics).toEqual(['rage_draught']);
    expect(run.schedule[10]!.candidates![0]!.parts.relics.length).toBe(2);
    // Everything else is scouted: class, level, gear, skills.
    expect(cands[0]!.parts.equipped).toEqual(ref.candidates[0]!.parts.equipped);
  });

  it('picking is the browser\'s to do, and the server agrees', () => {
    const real = atThrone(12);
    currentOpponent(real)!.candidates = [playerCandidate(12, 'ember'), playerCandidate(12, 'frost')];
    const browser = redactRun(real);
    const a = parseAction(JSON.parse(JSON.stringify({ t: 'pick', index: 1 })))!;
    expect(a).toEqual({ t: 'pick', index: 1 });
    applyAction(browser, a);
    applyAction(real, a);
    expect(onlineFingerprint(browser)).toBe(onlineFingerprint(real));
    expect(parseAction({ t: 'pick', index: 3 })).toBeNull();
  });

  it('leaves offline throne rounds as they were', () => {
    const run = atThrone(10);
    expect(currentOpponent(run)!.candidates).toBeUndefined();
    expect(fightRound(run).ok).toBe(true);
  });
});

describe('Hardcore', () => {
  it('starts with one soul stone, so the first loss ends the run', () => {
    const run = newRun('77777777777777777777777777777777', 'pyromancer', { hardcore: true });
    expect(run.hardcore).toBe(true);
    expect(run.soulStones).toBe(1);
    run.phase = 'camp';
    run.round = 9;
    run.level = 1; // far too weak for the elite: it loses
    const fought = fightRound(run);
    expect(fought.ok && fought.record.won).toBe(false);
    expect(run.phase).toBe('ended');
    expect(newRun('77777777777777777777777777777777', 'pyromancer').hardcore).toBeUndefined();
  });

  it('feeds the hero better: an extra scroll, charm or relic in every chest, and more gold for a win', async () => {
    const { HARDCORE, rollChests, fightGold } = await import('../src/run.js');
    const seed = '12121212121212121212121212121212';
    const extra = (l: { kind: string; slot?: string }): boolean => l.kind === 'scroll' || l.kind === 'relic' || (l.kind === 'gear' && l.slot === 'charm');
    const hc = newRun(seed, 'reaver', { hardcore: true });
    expect(hc.chests.every((c) => c.loot.some(extra))).toBe(true); // starter chests too
    hc.level = 5;
    const chests = rollChests(hc, 4);
    const plain = newRun(seed, 'reaver');
    plain.level = 5;
    const before = rollChests(plain, 4);
    chests.forEach((c, i) => {
      expect(c.loot.some(extra)).toBe(true);
      expect(c.loot.length).toBeGreaterThanOrEqual(before[i]!.loot.length);
    });
    // a won round pays Hardcore's share more gold
    for (const run of [hc, plain]) {
      run.phase = 'camp';
      run.round = 1;
      run.level = 30; // strong enough to win round 1
    }
    const g0 = [hc.gold, plain.gold];
    fightRound(hc);
    fightRound(plain);
    expect(hc.gold - g0[0]!).toBe(Math.round(fightGold(1, true) * HARDCORE.gold));
    expect(plain.gold - g0[1]!).toBe(fightGold(1, true));
  });
});

describe('Fortune and the starter reroll', () => {
  it('Fortune makes sparkly chests likelier, up to +10%, and leaves Dull alone', async () => {
    const { sparkleWeights, SPARKLE_WEIGHTS } = await import('../src/run.js');
    expect(sparkleWeights(0)).toEqual(SPARKLE_WEIGHTS);
    const w = sparkleWeights(0.05);
    expect(w[0]).toBe(SPARKLE_WEIGHTS[0]);
    expect(w[4]).toBeCloseTo(SPARKLE_WEIGHTS[4]! * 1.05);
    expect(sparkleWeights(0.5)[4]).toBeCloseTo(SPARKLE_WEIGHTS[4]! * 1.1);
    expect(newRun('aa', 'reaver', { fortune: 0.5 }).fortune).toBe(0.1);
  });

  it('rerolls the starter chests once, online only, on a stream of its own', async () => {
    const { rerollStarters } = await import('../src/run.js');
    const offline = newRun('8888888888888888888888888888888a', 'huntress');
    expect(rerollStarters(offline).ok).toBe(false);
    const run = newRun('8888888888888888888888888888888a', 'huntress', { rerolls: 1 });
    const before = JSON.stringify(run.chests);
    expect(JSON.stringify(offline.chests)).toBe(before);
    expect(rerollStarters(run).ok).toBe(true);
    expect(JSON.stringify(run.chests)).not.toBe(before);
    expect(run.chests.length).toBe(3);
    expect(rerollStarters(run)).toEqual({ ok: false, reason: 'No rerolls left' });
    run.phase = 'camp';
    expect(rerollStarters({ ...run, rerolls: 1 }).ok).toBe(false);
  });
});

describe('seasonal twists', () => {
  it('loads the twists from data and applies them to chest rolls', async () => {
    const { TWISTS, twistedRarities, rollChests } = await import('../src/run.js').then(async (m) => ({ ...m, ...(await import('../src/content.js')) }));
    expect(Object.keys(TWISTS).length).toBeGreaterThan(0);
    const tide = TWISTS.corrupted_tide!;
    const w = twistedRarities(4, tide);
    expect(w.find(([r]) => r === 'corrupted')![1]).toBe(22);
    expect(w.find(([r]) => r === 'rare')![1]).toBe(45);
    expect(newRun('ab', 'reaver', { twist: 'corrupted_tide' }).twist).toBe('corrupted_tide');
    expect(newRun('ab', 'reaver', { twist: 'nonsense' }).twist).toBeUndefined();
    // Over many chests, the Corrupted Tide gives more Corrupted gear.
    const count = (twist?: string): number => {
      let n = 0;
      for (let s = 0; s < 300; s++) {
        const run = newRun(`twist-${s}`, 'reaver', twist ? { twist } : {});
        run.level = 10;
        for (const c of rollChests(run, 10, 2)) n += c.loot.filter((l) => l.kind === 'gear' && l.rarity === 'corrupted').length;
      }
      return n;
    };
    expect(count('corrupted_tide')).toBeGreaterThan(count());
  });
});
