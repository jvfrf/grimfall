/**
 * Leaderboards (bible §5): seasonal and public. Furthest round reached, most crowns, longest reign and
 * highest Reign rating; separate Hardcore boards; a filter per class. Every entry opens its build, with
 * its relics hidden. Names follow displayName (guests, "Anonymous King", the offensive-name filter).
 */
import { CLASSES, type BuildParts } from '@grimfall/core';
import type pg from 'pg';
import { currentSeason, displayName } from './throne.js';
import { bannerSql, shownBanner, titleSql } from './seasons.js';

export const BOARDS = ['round', 'crowns', 'reign', 'rating'] as const;
export type Board = (typeof BOARDS)[number];
const SIZE = 50;

export interface BoardEntry {
  rank: number;
  name: string;
  /** The King's or the run's build name, where there is one. */
  build?: string;
  classId: string;
  value: number;
  /** What opens the build: a run or a King. */
  open?: { kind: 'run' | 'king'; id: string };
  /** The player's banner (Ash shop cosmetic), if they fly one and show their name. */
  banner?: string;
}

export interface BoardQuery {
  board: Board;
  classId?: string;
  hardcore: boolean;
  season?: number;
}

export function parseBoardQuery(board: string, classId: string | undefined, hardcore: string | undefined, season: string | undefined): BoardQuery | null {
  if (!BOARDS.includes(board as Board)) return null;
  if (classId && !CLASSES[classId]) return null;
  const s = season ? Number(season) : undefined;
  if (s !== undefined && (!Number.isInteger(s) || s < 1)) return null;
  return { board: board as Board, ...(classId ? { classId } : {}), hardcore: hardcore === '1' || hardcore === 'true', ...(s ? { season: s } : {}) };
}

const NAME_COLS = `u.name AS owner, u."isAnonymous" AS anon, p.anonymous AS hidden, ${titleSql('p')}, ${bannerSql('p')}`;

export async function board(pool: pg.Pool, q: BoardQuery): Promise<{ season: number; entries: BoardEntry[] }> {
  const season = q.season ?? (await currentSeason(pool));
  const args: unknown[] = [season, q.hardcore];
  const cls = (col: string): string => {
    if (!q.classId) return '';
    args.push(q.classId);
    return ` AND ${col} = $${args.length}`;
  };
  let rows: Record<string, unknown>[] = [];
  switch (q.board) {
    case 'round': {
      // Each player's furthest run this season.
      const where = cls('r.class_id');
      rows = (await pool.query(
        `SELECT * FROM (
           SELECT DISTINCT ON (r.user_id) r.id, r.class_id, r.best_round AS value, r.updated_at, ${NAME_COLS}
           FROM runs r JOIN "user" u ON u.id = r.user_id JOIN players p ON p.user_id = r.user_id
           WHERE r.season = $1 AND r.hardcore = $2 AND r.kind = 'main' AND r.best_round > 0${where}
           ORDER BY r.user_id, r.best_round DESC, r.updated_at ASC
         ) best ORDER BY value DESC, updated_at ASC LIMIT ${SIZE}`,
        args,
      )).rows;
      return { season, entries: rows.map((r, i) => ({ rank: i + 1, name: displayName(r as never), ...(shownBanner(r) ? { banner: shownBanner(r) } : {}), classId: String(r.class_id), value: Number(r.value), open: { kind: 'run', id: String(r.id) } })) };
    }
    case 'crowns': {
      // Kings crowned this season, per player; the build shown is their latest King.
      const where = cls('t.class_id');
      rows = (await pool.query(
        `SELECT t.user_id, count(*)::int AS value, (array_agg(t.id ORDER BY t.created_at DESC))[1] AS latest,
           (array_agg(t.class_id ORDER BY t.created_at DESC))[1] AS class_id, (array_agg(t.name ORDER BY t.created_at DESC))[1] AS build,
           min(u.name) AS owner, bool_or(u."isAnonymous") AS anon, bool_or(p.anonymous) AS hidden,
           (SELECT pt.name FROM player_titles pt JOIN players pp ON pp.user_id = pt.user_id AND pt.title_id = pp.title WHERE pt.user_id = t.user_id) AS title,
           min(p.cosmetics::jsonb ->> 'banner') AS banner
         FROM throne t JOIN "user" u ON u.id = t.user_id JOIN players p ON p.user_id = t.user_id
         WHERE t.tier = 'king' AND t.season = $1 AND t.hardcore = $2${where}
         GROUP BY t.user_id ORDER BY value DESC, min(t.created_at) ASC LIMIT ${SIZE}`,
        args,
      )).rows;
      return { season, entries: rows.map((r, i) => ({ rank: i + 1, name: displayName(r as never), ...(shownBanner(r) ? { banner: shownBanner(r) } : {}), build: String(r.build), classId: String(r.class_id), value: Number(r.value), open: { kind: 'king', id: String(r.latest) } })) };
    }
    case 'reign':
    case 'rating': {
      // Single Kings: how long they held the throne (hours), or their Reign rating (reigning ones only).
      const where = cls('t.class_id');
      const value = q.board === 'reign'
        ? `floor(extract(epoch FROM coalesce(t.retired_at, now()) - t.created_at) / 3600)::int`
        : 't.reign';
      rows = (await pool.query(
        `SELECT t.id, t.class_id, t.name AS build, ${value} AS value, ${NAME_COLS}
         FROM throne t JOIN "user" u ON u.id = t.user_id JOIN players p ON p.user_id = t.user_id
         WHERE t.tier = 'king' AND t.season = $1 AND t.hardcore = $2${q.board === 'rating' ? " AND t.status = 'reigning'" : ''}${where}
         ORDER BY value DESC, t.created_at ASC LIMIT ${SIZE}`,
        args,
      )).rows;
      return { season, entries: rows.map((r, i) => ({ rank: i + 1, name: displayName(r as never), ...(shownBanner(r) ? { banner: shownBanner(r) } : {}), build: String(r.build), classId: String(r.class_id), value: Number(r.value), open: { kind: 'king', id: String(r.id) } })) };
    }
  }
}

/** A build from a board, as anyone may see it: everything but its relics. */
export async function boardBuild(pool: pg.Pool, kind: string, id: string): Promise<{ name: string; parts: BuildParts } | null> {
  if (!/^[0-9a-f-]{36}$/.test(id)) return null;
  const row = kind === 'king'
    ? (await pool.query("SELECT name, parts FROM throne WHERE id = $1 AND tier = 'king'", [id])).rows[0]
    : kind === 'run'
      ? (await pool.query('SELECT class_id AS name, final_build AS parts FROM runs WHERE id = $1 AND final_build IS NOT NULL', [id])).rows[0]
      : undefined;
  if (!row?.parts) return null;
  const parts = JSON.parse(row.parts) as BuildParts;
  return { name: kind === 'run' ? CLASSES[parts.classId]?.name ?? parts.classId : String(row.name), parts: { ...parts, relics: [] } };
}
