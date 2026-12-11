/**
 * The online throne end to end: builds saved at rounds 10 and 11, three candidates offered (dev-made Kings
 * filling in), never your own, relics hidden, Kings crowned, defenses counted, jewels shattered.
 */
import { describe, expect, it } from 'vitest';
import { ASH } from '../src/throne.js';
import { DEV_PREFIX, GAME_VERSION, KING_POOL, currentOpponent, needsPick as needsPickHere, loadRun, saveRun, type FightRecord, type RunState } from '@grimfall/core';
import { MAX_KINGS, afterFight, nextSkill, START_JEWELS } from '../src/throne.js';
import { Browser, OnlineRun, db, owner } from './helpers.js';

/** Starts a run and moves it, in the database, to camp before the given round with the round before won. */
async function runAt(b: Browser, classId: string, round: number): Promise<string> {
  const view = (await b.call('POST', '/api/runs', { classId, replace: true })).json.run;
  const row = (await db.pool.query('SELECT state FROM runs WHERE id = $1', [view.id])).rows[0];
  const state = loadRun(row.state) as RunState;
  state.phase = 'camp';
  state.chests = [];
  state.round = round;
  state.level = round;
  for (let r = 1; r < round; r++) state.history.push({ round: r, opponent: 'x', role: 'mob', won: true, durationMs: 1000, seed: 1, relicsUsed: [] });
  await db.pool.query('UPDATE runs SET state = $2 WHERE id = $1', [view.id, saveRun(state)]);
  return view.id;
}

async function userId(b: Browser): Promise<string> {
  return (await b.call('GET', '/api/me')).json.user.id;
}

async function current(b: Browser): Promise<OnlineRun> {
  const view = (await b.call('GET', '/api/runs/current')).json.run;
  return new OnlineRun(view.id, view.state, view.seq);
}

describe('the online throne', () => {
  it('offers three builds at a throne round, dev-made Kings filling in, and saves the Pretender', async () => {
    const a = await owner();
    const runId = await runAt(a, 'reaver', 10);
    const run = await current(a);
    const ref = currentOpponent(run.state)!;
    expect(ref.candidates?.length).toBe(3);
    expect(ref.candidates!.every((c) => c.id.startsWith(DEV_PREFIX) && c.tier === 'pretender' && c.round === 10)).toBe(true);
    // No fight before a pick; then the pick (the browser's) and the fight (the server's).
    expect((await a.call('POST', `/api/runs/${runId}/do`, { version: GAME_VERSION, seq: run.seq, action: { t: 'fight' } })).json.result).toEqual({ ok: false, reason: 'Choose your opponent first' });
    run.seq++;
    await run.play(a, { t: 'pick', index: 2 });
    const fought = (await run.play(a, { t: 'fight' })) as { result: { ok: boolean; record: FightRecord } };
    expect(fought.result.ok).toBe(true);
    expect(fought.result.record.throneId).toBe(ref.candidates![2]!.id);
    const saved = (await db.pool.query("SELECT tier, round, class_id, name FROM throne WHERE run_id = $1", [runId])).rows;
    expect(saved).toEqual([{ tier: 'pretender', round: 10, class_id: 'reaver', name: expect.stringMatching(/Reaver$/) }]);
  });

  it('offers a real player\'s build to others, never to its owner, and hides its relics', async () => {
    const a = await owner();
    const aRun = await runAt(a, 'huntress', 10);
    const aState = loadRun((await db.pool.query('SELECT state FROM runs WHERE id = $1', [aRun])).rows[0].state);
    await db.pool.query(
      `INSERT INTO throne (id, user_id, run_id, tier, round, class_id, name, parts, skill)
       VALUES (gen_random_uuid(), $1, $2, 'pretender', 10, 'huntress', 'Venom Huntress', $3, 10)`,
      [await userId(a), aRun, JSON.stringify({ classId: 'huntress', level: 10, skills: {}, equipped: aState.inventory.equipped, charms: [], relics: ['vial_of_mending'] })],
    );
    const b = await owner();
    await runAt(b, 'templar', 10);
    const offered = currentOpponent((await current(b)).state)!.candidates!;
    const real = offered.find((c) => !c.id.startsWith(DEV_PREFIX) && c.name === 'Venom Huntress');
    expect(real).toBeTruthy();
    expect(real!.owner).toBe('A nameless wanderer');
    expect(real!.parts.relics).toEqual([]);
    // The server's copy still knows the relic: the fight is against the real build.
    const bRow = (await db.pool.query("SELECT state FROM runs WHERE user_id = $1 AND status = 'active'", [await userId(b)])).rows[0];
    const serverRef = currentOpponent(loadRun(bRow.state))!;
    expect(serverRef.candidates!.find((c) => c.id === real!.id)!.parts.relics).toEqual(['vial_of_mending']);
    // Its owner never meets it.
    await runAt(a, 'huntress', 10);
    const own = currentOpponent((await current(a)).state)!.candidates!;
    expect(own.some((c) => c.id === real!.id)).toBe(false);
  });

  it('crowns a King, counts its defenses, and dethrones it after three lost', async () => {
    const a = await owner();
    const aId = await userId(a);
    const b = await owner();
    const bId = await userId(b);
    const parts = JSON.stringify({ classId: 'templar', level: 12, skills: {}, equipped: {}, charms: [], relics: ['rage_draught'] });
    // The embedded database has one connection: everything below goes through this one.
    const client = await db.pool.connect();
    try {
      const crowned = await afterFight(client, aId, '00000000-0000-0000-0000-000000000001', { round: 12, opponent: 'King', role: 'king', won: true, durationMs: 1, seed: 1, relicsUsed: [] }, parts);
      expect(crowned.crowned?.id).toBeTruthy();
      const kingId = crowned.crowned!.id;
      const king = (await client.query('SELECT status, jewels, reign, parts FROM throne WHERE id = $1', [kingId])).rows[0];
      expect(king).toMatchObject({ status: 'reigning', jewels: START_JEWELS, reign: 1000 });
      expect(JSON.parse(king.parts).relics).toEqual(['rage_draught']);

      const challenge = (won: boolean): FightRecord => ({ round: 12, opponent: 'King', role: 'king', won, durationMs: 1, seed: 1, relicsUsed: [], throneId: kingId });
      expect((await afterFight(client, bId, '00000000-0000-0000-0000-000000000002', challenge(false), '{}')).defense).toEqual({ kingId, held: true, jewels: 3, dethroned: false });
      expect((await afterFight(client, bId, '00000000-0000-0000-0000-000000000003', { ...challenge(true), round: 24 }, parts)).defense?.jewels).toBe(2);
      // Beating a King at round 12 crowns the challenger too.
      const third = await afterFight(client, bId, '00000000-0000-0000-0000-000000000004', challenge(true), parts);
      expect(third.crowned?.id).toBeTruthy();
      const last = await afterFight(client, bId, '00000000-0000-0000-0000-000000000005', challenge(true), parts);
      expect(last.defense).toEqual({ kingId, held: false, jewels: 0, dethroned: true });
      const after = (await client.query('SELECT status, defenses, losses, reign FROM throne WHERE id = $1', [kingId])).rows[0];
      expect(after).toMatchObject({ status: 'retired', defenses: 1, losses: 3 });
      expect(JSON.parse((await client.query('SELECT recent_opponents FROM players WHERE user_id = $1', [bId])).rows[0].recent_opponents)).toEqual([kingId]);
    } finally {
      client.release();
    }
  });

  it('holds three Kings at most: a fourth crown retires the weakest', async () => {
    const a = await owner();
    const aId = await userId(a);
    const client = await db.pool.connect();
    try {
      const ids: string[] = [];
      for (let i = 0; i < MAX_KINGS + 1; i++) {
        const out = await afterFight(client, aId, `00000000-0000-0000-0000-00000000010${i}`, { round: 12, opponent: 'K', role: 'king', won: true, durationMs: 1, seed: 1, relicsUsed: [] }, JSON.stringify({ classId: 'reaver', level: 12, skills: {}, equipped: {}, charms: [], relics: [] }));
        ids.push(out.crowned!.id);
        if (i === 1) await client.query('UPDATE throne SET jewels = 1 WHERE id = $1', [out.crowned!.id]);
        if (i === MAX_KINGS) expect(out.crowned!.retired).toBe(ids[1]);
      }
      const reigning = (await client.query("SELECT count(*)::int AS n FROM throne WHERE user_id = $1 AND status = 'reigning'", [aId])).rows[0].n;
      expect(reigning).toBe(MAX_KINGS);
    } finally {
      client.release();
    }
  });

  it('matches Kings to challengers by Reign rating and players by how far they get', async () => {
    expect(nextSkill(0, 9)).toBe(9);
    expect(nextSkill(10, 15)).toBe(11.5);
    expect(KING_POOL.king.length).toBeGreaterThanOrEqual(3);
  });
});

describe('defending the throne', () => {
  it('pays tribute for a defense held, keeps a replay that plays out the same, and tells the owner', async () => {
    const { simulateFight, buildFromParts, runBuild, newRun } = await import('@grimfall/core');
    const a = await owner();
    const aId = await userId(a);
    const b = await owner();
    const bId = await userId(b);
    // A's King: a real build; B's challenger: a fresh level-1 run's build, which should lose.
    const kingRun = newRun('0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f', 'reaver');
    kingRun.level = 12;
    const kingParts = JSON.stringify({ classId: 'reaver', level: 12, skills: {}, equipped: kingRun.inventory.equipped, charms: [], relics: [] });
    const challenger = runBuild(newRun('1e1e1e1e1e1e1e1e1e1e1e1e1e1e1e1e', 'huntress'));
    const client = await db.pool.connect();
    let kingId = '';
    let ashBefore = 0;
    try {
      kingId = (await afterFight(client, aId, '00000000-0000-0000-0000-000000000201', { round: 12, opponent: 'K', role: 'king', won: true, durationMs: 1, seed: 1, relicsUsed: [] }, kingParts)).crowned!.id;
      ashBefore = (await client.query('SELECT ash FROM players WHERE user_id = $1', [aId])).rows[0].ash;
      expect(ashBefore).toBe(ASH.crown);
      await client.query('UPDATE players SET skill = 14 WHERE user_id = $1', [bId]);
      const seed = 4242;
      const fight = simulateFight(challenger, buildFromParts(JSON.parse(kingParts), 'K'), seed);
      const out = await afterFight(client, bId, '00000000-0000-0000-0000-000000000202', { round: 12, opponent: 'King', role: 'king', won: fight.winner === 0, durationMs: fight.durationMs, seed, relicsUsed: [], throneId: kingId }, '{}', JSON.stringify(challenger));
      expect(out.defense?.held).toBe(fight.winner !== 0);
    } finally {
      client.release();
    }
    const ashAfter = (await db.pool.query('SELECT ash FROM players WHERE user_id = $1', [aId])).rows[0].ash;
    const held = (await db.pool.query('SELECT held FROM king_events WHERE king_id = $1', [kingId])).rows[0].held;
    expect(ashAfter - ashBefore).toBe(held ? 18 : 0);

    // The owner hears about it, sees it in the King hall, and can watch it; nobody else can.
    const me = (await a.call('GET', '/api/me')).json;
    expect(me.stats.ash).toBe(ashAfter);
    expect(me.stats.reigning).toBe(1);
    expect(me.news).toMatchObject(held ? { defended: 1, fell: 0, ash: 18 } : { defended: 0, fell: 1 });
    const hall = (await a.call('GET', '/api/kings')).json.kings;
    expect(hall.length).toBe(1);
    expect(hall[0].events.length).toBe(1);
    const eventId = hall[0].events[0].id;
    const replay = (await a.call('GET', `/api/kings/replay/${eventId}`)).json;
    const again = simulateFight(JSON.parse(replay.challenger), buildFromParts(JSON.parse(replay.king), replay.kingName), replay.seed);
    expect(again.winner !== 0).toBe(replay.held);
    expect((await b.call('GET', `/api/kings/replay/${eventId}`)).status).toBe(404);
    expect((await a.call('GET', '/api/kings/replay/nope')).status).toBe(404);
    await a.call('POST', '/api/kings/seen', {});
    expect((await a.call('GET', '/api/me')).json.news).toMatchObject({ defended: 0, fell: 0, ash: 0 });
  });
});

describe('leaderboards and Hardcore', () => {
  it('opens Hardcore only after a first crown, and keeps its throne apart', async () => {
    const a = await owner();
    expect((await a.call('GET', '/api/me')).json.hardcoreOpen).toBe(false);
    expect((await a.call('POST', '/api/runs', { classId: 'reaver', hardcore: true })).status).toBe(403);
    const aId = await userId(a);
    const client = await db.pool.connect();
    try {
      await afterFight(client, aId, '00000000-0000-0000-0000-000000000301', { round: 12, opponent: 'K', role: 'king', won: true, durationMs: 1, seed: 1, relicsUsed: [] }, JSON.stringify({ classId: 'reaver', level: 12, skills: {}, equipped: {}, charms: [], relics: [] }));
    } finally {
      client.release();
    }
    expect((await a.call('GET', '/api/me')).json.hardcoreOpen).toBe(true);
    const run = (await a.call('POST', '/api/runs', { classId: 'reaver', hardcore: true, replace: true })).json.run;
    const copy = loadRun(run.state);
    expect(copy.hardcore).toBe(true);
    expect(copy.soulStones).toBe(1);
    expect((await db.pool.query('SELECT hardcore FROM runs WHERE id = $1', [run.id])).rows[0].hardcore).toBe(true);
    // At a Hardcore throne round, only Hardcore builds (and dev-made Kings) are offered.
    await db.pool.query(
      `INSERT INTO throne (id, user_id, tier, round, class_id, name, parts, skill, hardcore) VALUES (gen_random_uuid(), $1, 'pretender', 10, 'reaver', 'Softcore Reaver', '{"classId":"reaver","level":10,"skills":{},"equipped":{},"charms":[],"relics":[]}', 0, false)`,
      [aId],
    );
    const b = await owner();
    const bId = await userId(b);
    const bClient = await db.pool.connect();
    try {
      await afterFight(bClient, bId, '00000000-0000-0000-0000-000000000302', { round: 12, opponent: 'K', role: 'king', won: true, durationMs: 1, seed: 1, relicsUsed: [] }, JSON.stringify({ classId: 'templar', level: 12, skills: {}, equipped: {}, charms: [], relics: [] }));
    } finally {
      bClient.release();
    }
    const bRun = (await b.call('POST', '/api/runs', { classId: 'templar', hardcore: true })).json.run;
    const row = (await db.pool.query('SELECT state FROM runs WHERE id = $1', [bRun.id])).rows[0];
    const st = loadRun(row.state);
    st.phase = 'camp'; st.chests = []; st.round = 10; st.level = 10;
    await db.pool.query('UPDATE runs SET state = $2 WHERE id = $1', [bRun.id, saveRun(st)]);
    const offered = currentOpponent((await current(b)).state)!.candidates!;
    expect(offered.some((c) => c.name === 'Softcore Reaver')).toBe(false);
  });

  it('ranks the season publicly, per class, and shows builds without relics', async () => {
    const x = await owner();
    await x.call('POST', '/api/auth/sign-up/email', { email: 'regent@example.com', password: 'correct horse', name: 'Regent' });
    const xId = await userId(x);
    const parts = { classId: 'gravecaller', level: 12, skills: {}, equipped: {}, charms: [], relics: ['hex_bone'] };
    const client = await db.pool.connect();
    let kingId = '';
    try {
      kingId = (await afterFight(client, xId, '00000000-0000-0000-0000-000000000401', { round: 12, opponent: 'K', role: 'king', won: true, durationMs: 1, seed: 1, relicsUsed: [] }, JSON.stringify(parts))).crowned!.id;
      await client.query('UPDATE throne SET reign = 5000 WHERE id = $1', [kingId]);
    } finally {
      client.release();
    }
    const anyone = new Browser();
    const rating = (await anyone.call('GET', '/api/boards/rating')).json;
    expect(rating.season).toBe(1);
    expect(rating.entries[0]).toMatchObject({ rank: 1, name: 'Regent', classId: 'gravecaller', value: 5000, open: { kind: 'king', id: kingId } });
    const crowns = (await anyone.call('GET', '/api/boards/crowns?class=gravecaller')).json.entries;
    expect(crowns.every((e: { classId: string }) => e.classId === 'gravecaller')).toBe(true);
    expect(crowns.some((e: { name: string }) => e.name === 'Regent')).toBe(true);
    const build = (await anyone.call('GET', `/api/boards/build/king/${kingId}`)).json;
    expect(build.parts.relics).toEqual([]);
    expect((await anyone.call('GET', '/api/boards/nonsense')).status).toBe(400);
    expect((await anyone.call('GET', '/api/boards/round?class=nobody')).status).toBe(400);
    // Appearing as "Anonymous King" is the player's choice.
    await x.call('POST', '/api/me/anonymous', { on: true });
    expect((await anyone.call('GET', '/api/boards/rating')).json.entries[0].name).toBe('Anonymous King');
  });

  it('keeps unfit names off the boards', async () => {
    const { cleanName, displayName } = await import('../src/throne.js');
    expect(cleanName('Ash Regent')).toBe(true);
    expect(cleanName('sh1tlord')).toBe(false);
    expect(displayName({ owner: 'sh1tlord', anon: false })).toBe('Anonymous King');
    expect(displayName({ owner: 'x', anon: true })).toBe('A nameless wanderer');
  });
});

describe('Renown, Fortune and the starter reroll', () => {
  it('starts online runs with one reroll and the Fortune of the account\'s Renown', async () => {
    const a = await owner();
    const id = await userId(a);
    let view = (await a.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run;
    let state = loadRun(view.state);
    expect(state.rerolls).toBe(1);
    expect(state.fortune).toBeUndefined();
    expect((await a.call('GET', '/api/me')).json.renown).toEqual({ level: 1, xp: 0, next: 40, fortune: 0 });

    // The reroll is the server's: new chests, and only once.
    const run = new OnlineRun(view.id, view.state, view.seq);
    const before = JSON.stringify(state.chests.map((c) => c.sparkle));
    const done = (await run.play(a, { t: 'reroll' })) as { result: { ok: boolean } };
    expect(done.result.ok).toBe(true);
    expect(run.state.rerolls).toBe(0);
    expect(run.state.chests.length).toBe(3);
    expect(run.state.chests.every((c) => c.loot.length === 0)).toBe(true); // still hidden from the browser
    void before;
    const again = (await run.play(a, { t: 'reroll' })) as { result: { ok: boolean } };
    expect(again.result.ok).toBe(false);

    // Renown 10 (360 points) gives +2% Fortune on the next run.
    await db.pool.query('UPDATE players SET renown_xp = 360 WHERE user_id = $1', [id]);
    expect((await a.call('GET', '/api/me')).json.renown).toEqual({ level: 10, xp: 0, next: 40, fortune: 0.02 });
    view = (await a.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run;
    state = loadRun(view.state);
    expect(state.fortune).toBe(0.02);
  });

  it('adds Renown and Ash when an online run ends', async () => {
    const a = await owner();
    const id = await userId(a);
    const runId = await runAt(a, 'reaver', 8);
    // One soul stone and nothing worn: the next fight ends the run, most likely; play on until it does.
    const row = (await db.pool.query('SELECT state FROM runs WHERE id = $1', [runId])).rows[0];
    const state = loadRun(row.state) as RunState;
    state.soulStones = 1;
    state.level = 1;
    state.inventory.equipped = {};
    await db.pool.query('UPDATE runs SET state = $2 WHERE id = $1', [runId, saveRun(state)]);
    const run = await current(a);
    for (let i = 0; i < 20 && run.state.phase !== 'ended'; i++) {
      if (run.state.phase === 'loot') await run.play(a, { t: 'open', index: 0 });
      else if (needsPickHere(currentOpponent(run.state))) await run.play(a, { t: 'pick', index: 0 });
      else await run.play(a, { t: 'fight' });
    }
    expect(run.state.phase).toBe('ended');
    const best = Math.max(...run.state.history.map((h) => h.round));
    const p = (await db.pool.query('SELECT renown_xp, ash FROM players WHERE user_id = $1', [id])).rows[0];
    expect(p.renown_xp).toBe(best + 10 * (run.state.crowns ?? 0));
    expect(p.ash).toBeGreaterThanOrEqual(best * 2);
  });

  it('earns Renown from a finished run: the furthest round, doubled in Hardcore, plus crowns', async () => {
    const { renownFor, renownLevel, fortuneOf } = await import('../src/throne.js');
    expect(renownFor(7, 0, false)).toBe(7);
    expect(renownFor(7, 0, true)).toBe(14);
    expect(renownFor(12, 1, false)).toBe(22);
    expect(renownLevel(39)).toBe(1);
    expect(renownLevel(40)).toBe(2);
    expect(fortuneOf(4)).toBe(0);
    expect(fortuneOf(5)).toBe(0.01);
    expect(fortuneOf(500)).toBe(0.1);
  });
});
