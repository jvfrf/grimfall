/**
 * Server-checked runs. The server starts every online run and keeps the
 * authoritative copy. Its seed is a 128-bit secret that never leaves the
 * server: the browser gets a redacted copy (core/redact.ts) without the seed,
 * unopened chests or unidentified affixes, so nothing can be foreseen.
 *
 * Two ways actions arrive:
 *  - most (equip, move, sell...) the browser applies itself and sends in
 *    batches; the server replays each and compares fingerprints of the
 *    redacted copy, and if the browser's differs it is told to take the
 *    server's;
 *  - actions that roll dice or reveal something (open a chest, fight, gamble,
 *    identify...) only the server can do: the browser asks (doAction) and
 *    takes the server's new copy and a redacted result.
 */
import { randomBytes, randomUUID } from 'node:crypto';
import {
  CLASSES, GAME_VERSION, applyAction, currentOpponent, isServerAction, loadRun, mergeHints, newRun, onlineFingerprint, opponentTeam,
  parseAction, partsOf, redactDeep, redactRun, runBuild, saveRun, type Action, type Hints, type RunState, type Team,
} from '@grimfall/core';
import type pg from 'pg';
import { prepareDailyThrone } from './daily.js';
import { currentTwist, wornCosmetics, wornSkin } from './seasons.js';
import { ASH, afterFight, beforeFight, currentSeason, fortuneOf, hasCrowned, nextSkill, prepareThrone, renownFor, renownLevel, type FightOutcome } from './throne.js';

export const MAX_BATCH = 200;

export interface RunView {
  id: string;
  seq: number;
  version: string;
  /** The browser's copy of the run (redacted), as saveRun wrote it. */
  state: string;
}

/** What the browser may see of a run. */
export function viewOf(id: string, seq: number, version: string, state: RunState): RunView {
  return { id, seq, version, state: saveRun(redactRun(state)) };
}

export type StartResult = { ok: true; run: RunView } | { ok: false; status: number; reason: string };

export async function startRun(pool: pg.Pool, userId: string, classId: string, replace: boolean, hardcore = false): Promise<StartResult> {
  if (!CLASSES[classId]) return { ok: false, status: 400, reason: 'No such class' };
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const player = (await client.query('SELECT owns_online, codex, hints, renown_xp FROM players WHERE user_id = $1 FOR UPDATE', [userId])).rows[0];
    if (!player?.owns_online) {
      await client.query('ROLLBACK');
      return { ok: false, status: 403, reason: 'The online game needs a key code' };
    }
    // Hardcore is unlocked by a first crown (bible §3).
    if (hardcore && !(await hasCrowned(client, userId))) {
      await client.query('ROLLBACK');
      return { ok: false, status: 403, reason: 'Hardcore opens after your first crown' };
    }
    const active = (await client.query("SELECT id FROM runs WHERE user_id = $1 AND status = 'active' AND kind = 'main'", [userId])).rows[0];
    if (active && !replace) {
      await client.query('ROLLBACK');
      return { ok: false, status: 409, reason: 'You already have a run in progress' };
    }
    if (active) await client.query("UPDATE runs SET status = 'abandoned', updated_at = now() WHERE id = $1", [active.id]);
    const seed = randomBytes(16).toString('hex');
    const codex = JSON.parse(player.codex) as string[];
    const hints = JSON.parse(player.hints) as Hints;
    // Online lifetime rewards: Fortune from Renown, and one starter reroll per run (bible §3).
    const twist = await currentTwist(client);
    const skin = await wornSkin(client, userId, classId);
    const dye = (await wornCosmetics(client, userId)).dye;
    const run = newRun(seed, classId, { codex, hints, hardcore, ...(twist ? { twist } : {}), ...(skin ? { skin } : {}), ...(dye ? { dye } : {}), fortune: fortuneOf(renownLevel(player.renown_xp ?? 0)), rerolls: 1 });
    const id = randomUUID();
    await client.query(
      'INSERT INTO runs (id, user_id, game_version, class_id, seed, state, hardcore, season) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)',
      [id, userId, GAME_VERSION, classId, seed, saveRun(run), hardcore, await currentSeason(client)],
    );
    await client.query('UPDATE players SET runs = runs + 1 WHERE user_id = $1', [userId]);
    await client.query('COMMIT');
    return { ok: true, run: viewOf(id, 0, GAME_VERSION, run) };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

export async function currentRun(pool: pg.Pool, userId: string): Promise<RunView | null> {
  const row = (await pool.query("SELECT id, seq, game_version, state FROM runs WHERE user_id = $1 AND status = 'active' AND kind = 'main'", [userId])).rows[0];
  if (!row) return null;
  const state = loadRun(row.state);
  // A run that reached a throne round before its candidates could be chosen gets them now.
  if (row.game_version === GAME_VERSION && (await prepareThrone(pool, userId, state))) {
    await pool.query('UPDATE runs SET state = $2, updated_at = now() WHERE id = $1 AND seq = $3', [row.id, saveRun(state), row.seq]);
  }
  return viewOf(row.id, row.seq, row.game_version, state);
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

type Locked = { ok: true; state: RunState; seq: number } | { ok: false; status: number; reason: string };

/** Locks a run for changes and loads it, after checking it's this player's, still going, and on this version. */
async function lockRun(client: pg.PoolClient, userId: string, runId: string, version: string): Promise<Locked> {
  const row = (await client.query('SELECT * FROM runs WHERE id = $1 AND user_id = $2 FOR UPDATE', [runId, userId])).rows[0];
  if (!row) return { ok: false, status: 404, reason: 'No such run' };
  if (row.status !== 'active') return { ok: false, status: 409, reason: 'That run is over' };
  if (row.game_version !== GAME_VERSION) return { ok: false, status: 409, reason: 'This run was started on an older version of the game' };
  if (version !== GAME_VERSION) return { ok: false, status: 426, reason: 'A new version of Grimfall is out: reload the page' };
  return { ok: true, state: loadRun(row.state), seq: row.seq };
}

/** Saves a run after changes, and what it means for the player (Codex, totals when it ended). */
async function storeRun(client: pg.PoolClient, userId: string, runId: string, state: RunState, seq: number, mismatch: boolean, fought = false): Promise<void> {
  const ended = state.phase === 'ended';
  const bestRound = Math.max(0, ...state.history.map((h) => h.round));
  await client.query(
    `UPDATE runs SET state = $2, seq = $3, status = $4, best_round = $5, crowns = $6, mismatches = mismatches + $7, updated_at = now() WHERE id = $1`,
    [runId, saveRun(state), seq, ended ? 'ended' : 'active', bestRound, state.crowns ?? 0, mismatch ? 1 : 0],
  );
  // The build as it stands after each fight: what the leaderboards show for this run (relics hidden there).
  if (fought || ended) await client.query('UPDATE runs SET final_build = $2 WHERE id = $1', [runId, JSON.stringify(partsOf(state, true))]);
  await recordKnowledge(client, userId, state);
  if (ended && state.daily) {
    // The Daily Run pays Ash only (bible §3): nothing else about the account moves.
    await client.query('UPDATE players SET ash = ash + $2 WHERE user_id = $1', [userId, bestRound * ASH.perRound + (state.crowns ?? 0) * ASH.crown]);
    await client.query('DELETE FROM run_actions WHERE run_id = $1', [runId]);
  } else if (ended) {
    const skill = Number((await client.query('SELECT skill FROM players WHERE user_id = $1', [userId])).rows[0]?.skill ?? 0);
    // A finished run pays Ash for how far it got (bible §3); Hardcore pays more.
    const ash = bestRound * ASH.perRound * (state.hardcore ? ASH.hardcore : 1);
    const renown = renownFor(bestRound, state.crowns ?? 0, !!state.hardcore);
    await client.query(
      'UPDATE players SET crowns = crowns + $2, best_round = GREATEST(best_round, $3), skill = $4, ash = ash + $5, renown_xp = renown_xp + $6 WHERE user_id = $1',
      [userId, state.crowns ?? 0, bestRound, nextSkill(skill, bestRound), ash, renown],
    );
    await client.query('DELETE FROM run_actions WHERE run_id = $1', [runId]);
  }
}

async function logAction(client: pg.PoolClient, runId: string, seq: number, action: Action): Promise<void> {
  await client.query('INSERT INTO run_actions (run_id, seq, action) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING', [runId, seq, JSON.stringify(action)]);
}

/** Actions the browser already applied to its copy: replayed here and compared. */
export async function applyActions(pool: pg.Pool, userId: string, runId: string, version: string, sent: unknown): Promise<ActResult> {
  if (!Array.isArray(sent) || sent.length === 0 || sent.length > MAX_BATCH) return { ok: false, status: 400, reason: 'Bad batch' };
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const locked = await lockRun(client, userId, runId, version);
    if (!locked.ok) {
      await client.query('ROLLBACK');
      return locked;
    }
    const { state } = locked;
    let seq = locked.seq;
    let why = '';
    for (const item of sent as SentAction[]) {
      if (!item || typeof item !== 'object' || !Number.isInteger(item.seq)) { why = 'malformed'; break; }
      if (item.seq < seq) continue; // already applied (a retry after a lost reply)
      if (item.seq > seq) { why = 'gap'; break; }
      const action = parseAction(item.a);
      if (!action) { why = 'not an action'; break; }
      // Dice and secrets are the server's alone: a browser that rolled for itself is simply corrected.
      if (isServerAction(action, state)) { why = 'server action'; break; }
      applyAction(state, action);
      await logAction(client, runId, seq, action);
      seq++;
      if (onlineFingerprint(state) !== item.h) { why = 'mismatch'; break; }
    }
    await storeRun(client, userId, runId, state, seq, why === 'mismatch');
    await client.query('COMMIT');
    if (why) return { ok: true, seq, why, resync: viewOf(runId, seq, GAME_VERSION, state) };
    return { ok: true, seq };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

/** A fight as the browser needs it to play it out: both sides, with the opponent's unused relics kept hidden. */
export interface FightShow {
  left: Team;
  right: Team;
}

export type DoResult =
  | { ok: true; seq: number; run: RunView; result: unknown; fight?: FightShow; throne?: FightOutcome }
  | { ok: false; status: number; reason: string };

/**
 * An action only the server can do (it rolls dice or reveals something). The
 * browser must have sent everything before it (seq says where it stands); it
 * gets back the new copy of its run and the action's result, both redacted.
 */
export async function doAction(pool: pg.Pool, userId: string, runId: string, version: string, seqSent: unknown, raw: unknown): Promise<DoResult> {
  const action = parseAction(raw);
  if (!action) return { ok: false, status: 400, reason: 'Not an action' };
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const locked = await lockRun(client, userId, runId, version);
    if (!locked.ok) {
      await client.query('ROLLBACK');
      return locked;
    }
    const { state, seq } = locked;
    if (seqSent !== seq) {
      await client.query('ROLLBACK');
      return { ok: false, status: 409, reason: 'Out of step with the server: reload the run' };
    }
    // Both sides of a fight, as they stand before it: the browser plays the fight from these.
    const opponent = action.t === 'fight' ? currentOpponent(state) : undefined;
    const fight = opponent && state.phase === 'camp'
      ? { left: runBuild(redactRun(state)), right: hideRelics(opponentTeam(opponent, state.seed)) }
      : undefined;
    // The throne: a build entering round 10 or 11 is saved for others to meet; a King's defense is counted;
    // a win at round 12 crowns. Then the next throne round gets its three candidates.
    // A Daily Run never touches the throne: its Kings are the house's, the same for everyone.
    const daily = !!state.daily;
    const partsBefore = fight && !daily ? await beforeFight(client, userId, runId, state) : '';
    // The challenger exactly as it fought (for a King's defense replay).
    const buildBefore = fight ? JSON.stringify(runBuild(state)) : '';
    const raw = applyAction(state, action);
    const throne: FightOutcome | undefined = fight && !daily && raw && typeof raw === 'object' && 'record' in raw && raw.ok
      ? await afterFight(client, userId, runId, raw.record, partsBefore, buildBefore, !!state.hardcore)
      : undefined;
    if (daily) prepareDailyThrone(state);
    else await prepareThrone(client, userId, state);
    const result = redactDeep(raw);
    await logAction(client, runId, seq, action);
    await storeRun(client, userId, runId, state, seq + 1, false, !!fight);
    await client.query('COMMIT');
    return { ok: true, seq: seq + 1, run: viewOf(runId, seq + 1, GAME_VERSION, state), result, ...(fight ? { fight } : {}), ...(throne ? { throne } : {}) };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

/** An opponent's relics stay secret (the fight's events show the ones that fire). */
function hideRelics(team: Team): Team {
  return Array.isArray(team) ? team.map((b) => ({ ...b, relics: [] })) : { ...team, relics: [] };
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
