/**
 * The Daily Run: beside the main run, once a day, the same seed (and the same throne) for everyone,
 * Ash only, nothing saved to the throne, its own board.
 */
import { describe, expect, it } from 'vitest';
import { DEV_PREFIX, currentOpponent, loadRun, needsPick, saveRun, type RunState } from '@grimfall/core';
import { today } from '../src/daily.js';
import { ASH } from '../src/throne.js';
import { Browser, OnlineRun, db, owner } from './helpers.js';

async function userId(b: Browser): Promise<string> {
  return (await b.call('GET', '/api/me')).json.user.id;
}

describe('the Daily Run', () => {
  it('runs beside the main run, once a day, on the same seed for everyone', async () => {
    const a = await owner();
    const b = await owner();
    const main = (await a.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run;
    expect((await a.call('GET', '/api/daily')).json).toEqual({ day: today(), run: null, result: null });

    const da = (await a.call('POST', '/api/daily', { classId: 'huntress' })).json.run;
    const db_ = (await b.call('POST', '/api/daily', { classId: 'huntress' })).json.run;
    const sa = loadRun(da.state);
    const sb = loadRun(db_.state);
    expect(sa.daily).toBe(today());
    expect(sa.seed).toBe('hidden');
    expect(sa.rerolls).toBeUndefined();
    expect(sa.fortune).toBeUndefined();
    // Same starter chests and schedule for both players.
    expect(sa.chests.map((c) => c.sparkle)).toEqual(sb.chests.map((c) => c.sparkle));
    expect(JSON.stringify(sa.schedule)).toBe(JSON.stringify(sb.schedule));
    const seeds = (await db.pool.query('SELECT DISTINCT seed FROM runs WHERE daily = $1', [today()])).rows;
    expect(seeds.length).toBe(1);

    // The main run is still there, untouched; a second daily today is refused.
    expect((await a.call('GET', '/api/runs/current')).json.run.id).toBe(main.id);
    expect((await a.call('GET', '/api/daily')).json.run.id).toBe(da.id);
    expect((await a.call('POST', '/api/daily', { classId: 'reaver' })).status).toBe(409);
    // A new main run doesn't touch the daily.
    await a.call('POST', '/api/runs', { classId: 'templar', replace: true });
    expect((await a.call('GET', '/api/daily')).json.run.id).toBe(da.id);
  });

  it('offers the same house Kings at the throne, saves nothing there, and pays Ash only', async () => {
    const a = await owner();
    const id = await userId(a);
    const view = (await a.call('POST', '/api/daily', { classId: 'reaver' })).json.run;
    const row = (await db.pool.query('SELECT state FROM runs WHERE id = $1', [view.id])).rows[0];
    const state = loadRun(row.state) as RunState;
    state.phase = 'camp';
    state.chests = [];
    state.round = 10;
    state.level = 10;
    state.soulStones = 1;
    for (let r = 1; r < 10; r++) state.history.push({ round: r, opponent: 'x', role: 'mob', won: true, durationMs: 1000, seed: 1, relicsUsed: [] });
    await db.pool.query('UPDATE runs SET state = $2 WHERE id = $1', [view.id, saveRun(state)]);
    await db.pool.query('UPDATE players SET skill = 7 WHERE user_id = $1', [id]);

    const info = (await a.call('GET', '/api/daily')).json;
    const run = new OnlineRun(info.run.id, info.run.state, info.run.seq);
    const offered = currentOpponent(run.state)!.candidates!;
    expect(offered.length).toBe(3);
    expect(offered.every((c) => c.id.startsWith(DEV_PREFIX))).toBe(true);
    // The same three for everyone: worked out from the day's seed, not drawn at random.
    const again = (await a.call('GET', '/api/daily')).json;
    expect(currentOpponent(loadRun(again.run.state))!.candidates!.map((c) => c.id)).toEqual(offered.map((c) => c.id));

    for (let i = 0; i < 20 && run.state.phase !== 'ended'; i++) {
      if (run.state.phase === 'loot') await run.play(a, { t: 'open', index: 0 });
      else if (needsPick(currentOpponent(run.state))) await run.play(a, { t: 'pick', index: 0 });
      else await run.play(a, { t: 'fight' });
    }
    expect(run.state.phase).toBe('ended');
    expect((await db.pool.query('SELECT count(*)::int AS n FROM throne WHERE user_id = $1', [id])).rows[0].n).toBe(0);
    const best = Math.max(...run.state.history.map((h) => h.round));
    const p = (await db.pool.query('SELECT ash, renown_xp, skill, best_round, runs FROM players WHERE user_id = $1', [id])).rows[0];
    expect(p).toEqual({ ash: best * ASH.perRound + (run.state.crowns ?? 0) * ASH.crown, renown_xp: 0, skill: 7, best_round: 0, runs: 0 });

    // The day's board shows it; the season's round board doesn't.
    const board = (await a.call('GET', '/api/boards/daily')).json;
    expect(board.entries.some((e: { open: { id: string } }) => e.open.id === view.id)).toBe(true);
    const round = (await a.call('GET', '/api/boards/round')).json;
    expect(round.entries.some((e: { open: { id: string } }) => e.open.id === view.id)).toBe(false);
    expect((await a.call('GET', '/api/daily')).json.result).toMatchObject({ classId: 'reaver', round: best });
  });
});

describe('migrations', () => {
  it('run again safely on a database that has a main run and a Daily Run in progress', async () => {
    const { migrate } = await import('../src/db.js');
    const a = await owner();
    await a.call('POST', '/api/runs', { classId: 'reaver', replace: true });
    await a.call('POST', '/api/daily', { classId: 'reaver' });
    await migrate(db.pool);
    await migrate(db.pool);
    expect((await a.call('GET', '/api/daily')).json.run).toBeTruthy();
  });
});
