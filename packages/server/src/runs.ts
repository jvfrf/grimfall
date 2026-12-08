/**
 * Server-checked runs. The server starts every online run (so it picks the
 * seed), keeps the authoritative copy, and replays each action the browser
 * sends with the shared core. After each action it compares fingerprints: if
 * the browser's copy differs (a bug, an edited browser, an old version), the
 * browser is told to take the server's copy.
 */
import { randomInt, randomUUID } from 'node:crypto';
import { CLASSES, GAME_VERSION, applyAction, loadRun, mergeHints, newRun, parseAction, runFingerprint, saveRun, type Hints, type RunState } from '@grimfall/core';
import type pg from 'pg';

export const MAX_BATCH = 200;

export interface RunView {
  id: string;
  seq: number;
  version: string;
  /** The run exactly as saveRun wrote it. */
  state: string;
}

export type StartResult = { ok: true; run: RunView } | { ok: false; status: number; reason: string };

export async function startRun(pool: pg.Pool, userId: string, classId: string, replace: boolean): Promise<StartResult> {
  if (!CLASSES[classId]) return { ok: false, status: 400, reason: 'No such class' };
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const player = (await client.query('SELECT owns_online, codex, hints FROM players WHERE user_id = $1 FOR UPDATE', [userId])).rows[0];
    if (!player?.owns_online) {
      await client.query('ROLLBACK');
      return { ok: false, status: 403, reason: 'The online game needs a key code' };
    }
    const active = (await client.query("SELECT id FROM runs WHERE user_id = $1 AND status = 'active'", [userId])).rows[0];
    if (active && !replace) {
      await client.query('ROLLBACK');
      return { ok: false, status: 409, reason: 'You already have a run in progress' };
    }
    if (active) await client.query("UPDATE runs SET status = 'abandoned', updated_at = now() WHERE id = $1", [active.id]);
    const seed = randomInt(1, 2 ** 31);
    const codex = JSON.parse(player.codex) as string[];
    const hints = JSON.parse(player.hints) as Hints;
    const state = saveRun(newRun(seed, classId, { codex, hints }));
    const id = randomUUID();
    await client.query('INSERT INTO runs (id, user_id, game_version, class_id, seed, state) VALUES ($1, $2, $3, $4, $5, $6)', [id, userId, GAME_VERSION, classId, seed, state]);
    await client.query('UPDATE players SET runs = runs + 1 WHERE user_id = $1', [userId]);
    await client.query('COMMIT');
    return { ok: true, run: { id, seq: 0, version: GAME_VERSION, state } };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

export async function currentRun(pool: pg.Pool, userId: string): Promise<RunView | null> {
  const row = (await pool.query("SELECT id, seq, game_version, state FROM runs WHERE user_id = $1 AND status = 'active'", [userId])).rows[0];
  return row ? { id: row.id, seq: row.seq, version: row.game_version, state: row.state } : null;
}

export async function abandonRun(pool: pg.Pool, userId: string, runId: string): Promise<boolean> {
  const res = await pool.query("UPDATE runs SET status = 'abandoned', updated_at = now() WHERE id = $1 AND user_id = $2 AND status = 'active'", [runId, userId]);
  if (res.rowCount) await pool.query('DELETE FROM run_actions WHERE run_id = $1', [runId]);
  return Boolean(res.rowCount);
}

/** One action as the browser sends it: its number in the run, the action, and the fingerprint the browser got after it. */
export interface SentAction {
  seq: number;
  a: unknown;
  h: string;
}

export type ActResult =
  | { ok: true; seq: number }
  | { ok: false; status: number; reason: string }
  /** The browser's copy is wrong: it must replace it with this one. */
  | { ok: true; seq: number; resync: RunView; why: string };

export async function applyActions(pool: pg.Pool, userId: string, runId: string, version: string, sent: unknown): Promise<ActResult> {
  if (!Array.isArray(sent) || sent.length === 0 || sent.length > MAX_BATCH) return { ok: false, status: 400, reason: 'Bad batch' };
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const row = (await client.query('SELECT * FROM runs WHERE id = $1 AND user_id = $2 FOR UPDATE', [runId, userId])).rows[0];
    if (!row) {
      await client.query('ROLLBACK');
      return { ok: false, status: 404, reason: 'No such run' };
    }
    if (row.status !== 'active') {
      await client.query('ROLLBACK');
      return { ok: false, status: 409, reason: 'That run is over' };
    }
    if (row.game_version !== GAME_VERSION) {
      await client.query('ROLLBACK');
      return { ok: false, status: 409, reason: 'This run was started on an older version of the game' };
    }
    if (version !== GAME_VERSION) {
      await client.query('ROLLBACK');
      return { ok: false, status: 426, reason: 'A new version of Grimfall is out: reload the page' };
    }

    let state: RunState = loadRun(row.state);
    let seq: number = row.seq;
    let why = '';
    for (const item of sent as SentAction[]) {
      if (!item || typeof item !== 'object' || !Number.isInteger(item.seq)) { why = 'malformed'; break; }
      if (item.seq < seq) continue; // already applied (a retry after a lost reply)
      if (item.seq > seq) { why = 'gap'; break; }
      const action = parseAction(item.a);
      if (!action) { why = 'not an action'; break; }
      applyAction(state, action);
      await client.query('INSERT INTO run_actions (run_id, seq, action) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING', [runId, seq, JSON.stringify(action)]);
      seq++;
      if (runFingerprint(state) !== item.h) { why = 'mismatch'; break; }
    }

    const text = saveRun(state);
    const ended = state.phase === 'ended';
    const bestRound = Math.max(0, ...state.history.map((h) => h.round));
    await client.query(
      `UPDATE runs SET state = $2, seq = $3, status = $4, best_round = $5, crowns = $6, mismatches = mismatches + $7, updated_at = now() WHERE id = $1`,
      [runId, text, seq, ended ? 'ended' : 'active', bestRound, state.crowns ?? 0, why === 'mismatch' ? 1 : 0],
    );
    await recordKnowledge(client, userId, state);
    if (ended) {
      await client.query('UPDATE players SET crowns = crowns + $2, best_round = GREATEST(best_round, $3) WHERE user_id = $1', [userId, state.crowns ?? 0, bestRound]);
      await client.query('DELETE FROM run_actions WHERE run_id = $1', [runId]);
    }
    await client.query('COMMIT');
    if (why) return { ok: true, seq, why, resync: { id: runId, seq, version: GAME_VERSION, state: text } };
    return { ok: true, seq };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

/** Runewords found and hints heard in an online run join the account's Codex for good. */
async function recordKnowledge(client: pg.PoolClient, userId: string, state: RunState): Promise<void> {
  const row = (await client.query('SELECT codex, hints FROM players WHERE user_id = $1 FOR UPDATE', [userId])).rows[0];
  if (!row) return;
  const codex = [...new Set([...(JSON.parse(row.codex) as string[]), ...state.codex])];
  const hints = mergeHints(JSON.parse(row.hints) as Hints, state.hints);
  const codexText = JSON.stringify(codex);
  const hintsText = JSON.stringify(hints);
  if (codexText !== row.codex || hintsText !== row.hints) {
    await client.query('UPDATE players SET codex = $2, hints = $3 WHERE user_id = $1', [userId, codexText, hintsText]);
  }
}
