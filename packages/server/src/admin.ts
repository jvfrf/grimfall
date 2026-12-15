/**
 * The admin page's numbers and tools: how many play and own the game, key codes left, runs the server
 * had to correct (a sign of tampering, or of a bug), and moderation (rename a player, retire a King,
 * start the next season early, give Ash or skins for testing). Admins: account ids in ADMIN_USER_IDS, or players
 * with admin = true in the database.
 */
import { SKINS, TWISTS } from '@grimfall/core';
import type pg from 'pg';
import { seasonInfo, startSeason } from './seasons.js';
import { cleanName } from './throne.js';

export async function adminStats(pool: pg.Pool): Promise<Record<string, unknown>> {
  const one = async (sql: string): Promise<Record<string, unknown>> => (await pool.query(sql)).rows[0] ?? {};
  const all = async (sql: string): Promise<Record<string, unknown>[]> => (await pool.query(sql)).rows;
  return {
    season: await seasonInfo(pool),
    twists: Object.entries(TWISTS).map(([id, t]) => ({ id, name: t.name })),
    players: await one(
      `SELECT count(*)::int AS accounts,
         count(*) FILTER (WHERE u."isAnonymous")::int AS guests,
         count(*) FILTER (WHERE p.owns_online)::int AS owners,
         count(*) FILTER (WHERE u."createdAt" > now() - interval '7 days')::int AS new_this_week
       FROM "user" u LEFT JOIN players p ON p.user_id = u.id`,
    ),
    runs: await one(
      `SELECT count(*) FILTER (WHERE created_at > now() - interval '1 day')::int AS started_today,
         count(*) FILTER (WHERE created_at > now() - interval '7 days')::int AS started_this_week,
         count(*) FILTER (WHERE status = 'active')::int AS in_progress,
         count(*) FILTER (WHERE kind = 'daily' AND daily = (now() AT TIME ZONE 'utc')::date)::int AS daily_today,
         count(*) FILTER (WHERE mismatches > 0 AND updated_at > now() - interval '7 days')::int AS corrected_this_week
       FROM runs`,
    ),
    throne: await one(
      `SELECT count(*) FILTER (WHERE status = 'reigning')::int AS reigning,
         count(*) FILTER (WHERE tier <> 'king')::int AS snapshots
       FROM throne`,
    ),
    keys: await all(
      `SELECT coalesce(note, '') AS batch, count(*)::int AS total, count(*) FILTER (WHERE redeemed_by IS NULL AND redeemed_at IS NULL)::int AS unused
       FROM key_codes GROUP BY note ORDER BY min(created_at)`,
    ),
  };
}

/** Runs the server had to correct most often lately (its copy wins; repeated corrections are worth a look). */
export async function adminFlags(pool: pg.Pool): Promise<Record<string, unknown>[]> {
  return (await pool.query(
    `SELECT r.id, r.user_id, u.name, r.class_id, r.mismatches, r.best_round, r.status, r.updated_at
     FROM runs r JOIN "user" u ON u.id = r.user_id
     WHERE r.mismatches > 0 ORDER BY r.updated_at DESC LIMIT 30`,
  )).rows;
}

/** Players by name, email or id (for moderation). */
export async function adminFind(pool: pg.Pool, q: string): Promise<Record<string, unknown>[]> {
  const like = `%${q.replace(/[%_\\]/g, (c) => `\\${c}`)}%`;
  return (await pool.query(
    `SELECT u.id, u.name, u.email, u."isAnonymous" AS guest, u."createdAt" AS created, p.owns_online, p.runs, p.crowns, p.ash, p.anonymous
     FROM "user" u LEFT JOIN players p ON p.user_id = u.id
     WHERE u.id = $1 OR u.name ILIKE $2 OR u.email ILIKE $2 ORDER BY u."createdAt" DESC LIMIT 30`,
    [q, like],
  )).rows;
}

/** Whether an account may use the admin page. */
export async function isAdmin(pool: pg.Pool, envAdmins: string[], userId: string): Promise<boolean> {
  if (envAdmins.includes(userId)) return true;
  return Boolean((await pool.query('SELECT admin FROM players WHERE user_id = $1', [userId])).rows[0]?.admin);
}

export type AdminResult = { ok: true } | { ok: false; status: number; reason: string };

export async function adminRename(pool: pg.Pool, userId: string, name: string): Promise<AdminResult> {
  const clean = name.trim().slice(0, 32);
  if (!clean || !cleanName(clean)) return { ok: false, status: 400, reason: 'Not an acceptable name' };
  const res = await pool.query('UPDATE "user" SET name = $2 WHERE id = $1', [userId, clean]);
  return res.rowCount ? { ok: true } : { ok: false, status: 404, reason: 'No such player' };
}

/** Gives (or with a negative amount, takes) Ash: for testing the shop, or making good a lost reward. */
export async function adminGiveAsh(pool: pg.Pool, userId: string, amount: number): Promise<AdminResult> {
  if (!Number.isInteger(amount) || amount === 0 || Math.abs(amount) > 100_000) return { ok: false, status: 400, reason: 'Give a whole number of Ash, at most 100000' };
  const res = await pool.query('UPDATE players SET ash = GREATEST(0, ash + $2) WHERE user_id = $1', [userId, amount]);
  return res.rowCount ? { ok: true } : { ok: false, status: 404, reason: 'No such player' };
}

/** Gives a player a skin, or every skin ('all'), for testing: even ones not on sale or behind a crown. Nothing is
 * worn by this; they pick it in the Ash store ("Use it"). */
export async function adminGiveSkins(pool: pg.Pool, userId: string, skinId: string): Promise<AdminResult> {
  const ids = skinId === 'all' ? Object.keys(SKINS) : SKINS[skinId] ? [skinId] : [];
  if (!ids.length) return { ok: false, status: 400, reason: 'No such skin' };
  if (!(await pool.query('SELECT 1 FROM players WHERE user_id = $1', [userId])).rowCount) return { ok: false, status: 404, reason: 'No such player' };
  await pool.query('INSERT INTO player_skins (user_id, skin_id) SELECT $1, unnest($2::text[]) ON CONFLICT DO NOTHING', [userId, ids]);
  return { ok: true };
}

export async function adminRetireKing(pool: pg.Pool, kingId: string): Promise<AdminResult> {
  if (!/^[0-9a-f-]{36}$/.test(kingId)) return { ok: false, status: 400, reason: 'Bad id' };
  const res = await pool.query("UPDATE throne SET status = 'retired', retired_at = now() WHERE id = $1 AND status = 'reigning'", [kingId]);
  return res.rowCount ? { ok: true } : { ok: false, status: 404, reason: 'No reigning King with that id' };
}

export async function adminNewSeason(pool: pg.Pool, twist: string | undefined): Promise<AdminResult> {
  if (twist && !TWISTS[twist]) return { ok: false, status: 400, reason: 'No such twist' };
  await startSeason(pool, twist ? { twist } : {});
  return { ok: true };
}
