/**
 * The Daily Run (bible §3): optional, one attempt a day, the same seed for everyone (the same starter
 * chests, chest contents, monsters and bosses), Ash only, and a daily board shown for display with no
 * rewards. It runs beside the player's main run, so starting one never costs the other.
 *
 * To keep it the same for everyone: no Fortune, no starter reroll, and the throne rounds offer the same
 * three dev-made Kings to all (real players' builds change minute to minute). Nothing from a Daily Run
 * is saved to the throne, and it doesn't move the player's skill rating, Renown or season boards.
 */
import { randomBytes, randomUUID } from 'node:crypto';
import { CLASSES, DEV_PREFIX, GAME_VERSION, KING_POOL, Rng, currentOpponent, loadRun, newRun, saveRun, seedFromString, type Hints, type RunState, type ThroneCandidate } from '@grimfall/core';
import type pg from 'pg';
import { displayName, tierOf } from './throne.js';
import { currentTwist, titleSql, wornCosmetics, wornSkin } from './seasons.js';
import { viewOf, type RunView, type StartResult } from './runs.js';

export const DAILY_MIGRATIONS = [
  // A run is the main one or a Daily Run; each kind may have one in progress.
  `ALTER TABLE runs ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'main'`,
  `ALTER TABLE runs ADD COLUMN IF NOT EXISTS daily date`,
  `DROP INDEX IF EXISTS runs_one_active`,
  `CREATE UNIQUE INDEX IF NOT EXISTS runs_one_active_kind ON runs (user_id, kind) WHERE status = 'active'`,
  `CREATE UNIQUE INDEX IF NOT EXISTS runs_daily_once ON runs (user_id, daily) WHERE daily IS NOT NULL`,
  `CREATE INDEX IF NOT EXISTS runs_daily_board ON runs (daily, best_round DESC) WHERE daily IS NOT NULL`,
  // Each day's secret seed, made the first time anyone asks for that day.
  `CREATE TABLE IF NOT EXISTS dailies (
    day date PRIMARY KEY,
    seed text NOT NULL
  )`,
];

/** Today in UTC, as YYYY-MM-DD: the Daily Run turns over at midnight UTC. */
export function today(now = new Date()): string {
  return now.toISOString().slice(0, 10);
}

async function dailySeed(client: pg.PoolClient, day: string): Promise<string> {
  await client.query('INSERT INTO dailies (day, seed) VALUES ($1, $2) ON CONFLICT DO NOTHING', [day, randomBytes(16).toString('hex')]);
  return String((await client.query('SELECT seed FROM dailies WHERE day = $1', [day])).rows[0].seed);
}

export interface DailyInfo {
  day: string;
  /** The Daily Run in progress, if any. */
  run: RunView | null;
  /** How today's attempt went, once it is over. */
  result: { classId: string; round: number; crowns: number } | null;
}

export async function dailyInfo(pool: pg.Pool, userId: string): Promise<DailyInfo> {
  const day = today();
  const row = (await pool.query(
    "SELECT id, seq, game_version, state, status, class_id, best_round, crowns FROM runs WHERE user_id = $1 AND daily = $2",
    [userId, day],
  )).rows[0];
  if (!row) return { day, run: null, result: null };
  if (row.status === 'active') {
    const state = loadRun(row.state);
    if (row.game_version === GAME_VERSION && prepareDailyThrone(state)) {
      await pool.query('UPDATE runs SET state = $2, updated_at = now() WHERE id = $1 AND seq = $3', [row.id, saveRun(state), row.seq]);
    }
    return { day, run: viewOf(row.id, row.seq, row.game_version, state), result: null };
  }
  return { day, run: null, result: { classId: row.class_id, round: row.best_round, crowns: row.crowns } };
}

export async function startDaily(pool: pg.Pool, userId: string, classId: string): Promise<StartResult> {
  if (!CLASSES[classId]) return { ok: false, status: 400, reason: 'No such class' };
  const day = today();
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const player = (await client.query('SELECT owns_online, codex, hints FROM players WHERE user_id = $1 FOR UPDATE', [userId])).rows[0];
    if (!player?.owns_online) {
      await client.query('ROLLBACK');
      return { ok: false, status: 403, reason: 'The online game needs a key code' };
    }
    if ((await client.query('SELECT 1 FROM runs WHERE user_id = $1 AND daily = $2', [userId, day])).rowCount) {
      await client.query('ROLLBACK');
      return { ok: false, status: 409, reason: 'You have had today\'s Daily Run. A new one starts at midnight UTC.' };
    }
    // Yesterday's Daily Run, if left unfinished, ends where it stands.
    await client.query("UPDATE runs SET status = 'abandoned', updated_at = now() WHERE user_id = $1 AND kind = 'daily' AND status = 'active'", [userId]);
    const seed = await dailySeed(client, day);
    const twist = await currentTwist(client);
    const skin = await wornSkin(client, userId, classId);
    const dye = (await wornCosmetics(client, userId)).dye;
    const run = newRun(seed, classId, {
      ...(twist ? { twist } : {}),
      ...(skin ? { skin } : {}),
      ...(dye ? { dye } : {}),
      codex: JSON.parse(player.codex) as string[],
      hints: JSON.parse(player.hints) as Hints,
      daily: day,
    });
    const id = randomUUID();
    await client.query(
      "INSERT INTO runs (id, user_id, game_version, class_id, seed, state, kind, daily) VALUES ($1, $2, $3, $4, $5, $6, 'daily', $7)",
      [id, userId, GAME_VERSION, classId, seed, saveRun(run), day],
    );
    await client.query('COMMIT');
    return { ok: true, run: viewOf(id, 0, GAME_VERSION, run) };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

/** A Daily Run's throne round: the same three dev-made Kings for everyone that day. */
export function prepareDailyThrone(state: RunState): boolean {
  if (state.phase === 'ended' || !state.daily) return false;
  const ref = currentOpponent(state);
  const tier = ref ? tierOf(ref.round) : undefined;
  if (!ref || !tier || ref.candidates?.length) return false;
  const rng = new Rng(seedFromString(`${state.seed}:daily-throne:${ref.round}`));
  const pool = [...KING_POOL[tier]];
  const candidates: ThroneCandidate[] = [];
  while (candidates.length < 3 && pool.length) {
    const k = pool.splice(Math.floor(rng.next() * pool.length), 1)[0]!;
    candidates.push({
      id: `${DEV_PREFIX}${k.id}`, owner: 'The house', name: k.name, tier, round: ref.round,
      parts: { classId: k.classId, level: ref.level, skills: k.skills, equipped: k.equipped, charms: k.charms, relics: k.relics },
    });
  }
  ref.candidates = candidates;
  return true;
}

export interface DailyEntry {
  rank: number;
  name: string;
  classId: string;
  round: number;
  crowns: number;
  /** Still being played. */
  live: boolean;
  open: { kind: 'run'; id: string };
}

/** The day's board: furthest round, then a crown, then who got there first. Display only. */
export async function dailyBoard(pool: pg.Pool, day = today()): Promise<{ day: string; entries: DailyEntry[] }> {
  const rows = (await pool.query(
    `SELECT r.id, r.class_id, r.best_round, r.crowns, r.status, u.name AS owner, u."isAnonymous" AS anon, p.anonymous AS hidden, ${titleSql('p')}
     FROM runs r JOIN "user" u ON u.id = r.user_id JOIN players p ON p.user_id = r.user_id
     WHERE r.daily = $1 AND r.best_round > 0
     ORDER BY r.best_round DESC, r.crowns DESC, r.updated_at ASC LIMIT 50`,
    [day],
  )).rows;
  return {
    day,
    entries: rows.map((r, i) => ({
      rank: i + 1, name: displayName(r as never), classId: String(r.class_id), round: Number(r.best_round), crowns: Number(r.crowns),
      live: r.status === 'active', open: { kind: 'run', id: String(r.id) },
    })),
  };
}
