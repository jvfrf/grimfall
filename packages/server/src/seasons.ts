/**
 * Seasons (bible §3) and the Ash shop's titles.
 *
 * A season lasts SEASON_DAYS (the bible says 10–12 weeks). When it ends, the next starts by itself the
 * first time the server is asked after the end: every reigning King retires to its owner's King hall,
 * the throne and leaderboards start empty for the new season (they are kept per season), a new twist
 * is drawn (never the same twice running), and the old season's top ten on the furthest-round board, in
 * each mode, get a title for their placement. Renown, Fortune, Codex, Ash and titles carry over.
 *
 * Titles: bought with Ash in the shop (data/shop.json) or earned by placement. One is worn at a time and
 * shows beside the player's name on the leaderboards and to challengers.
 */
import { randomInt } from 'node:crypto';
import { CLASSES, SHOP_TITLES, SKINS, TWISTS } from '@grimfall/core';
import type pg from 'pg';
import { hasCrowned } from './throne.js';

export const SEASON_DAYS = 77;
const FIRST_TWIST = 'corrupted_tide';
const PLACED = 10;

export const SEASON_MIGRATIONS = [
  `ALTER TABLE seasons ADD COLUMN IF NOT EXISTS ends_at timestamptz`,
  `UPDATE seasons SET twist = '${FIRST_TWIST}' WHERE number = 1 AND twist IS NULL`,
  `UPDATE seasons SET ends_at = started_at + interval '${SEASON_DAYS} days' WHERE ends_at IS NULL`,
  // Titles owned (bought or earned) and the one worn.
  `CREATE TABLE IF NOT EXISTS player_titles (
    user_id text NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    title_id text NOT NULL,
    name text NOT NULL,
    source text NOT NULL,
    at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, title_id)
  )`,
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS title text`,
  // Skins owned, and the one worn for each class ({ classId: skinId }).
  `CREATE TABLE IF NOT EXISTS player_skins (
    user_id text NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    skin_id text NOT NULL,
    at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, skin_id)
  )`,
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS skins text NOT NULL DEFAULT '{}'`,
  // Admins can also be named in the database (players.admin), besides ADMIN_USER_IDS.
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS admin boolean NOT NULL DEFAULT false`,
];

export interface SeasonInfo {
  number: number;
  startedAt: string;
  endsAt: string;
  twist: { id: string; name: string; text: string } | null;
}

export async function seasonInfo(client: pg.Pool | pg.PoolClient): Promise<SeasonInfo> {
  const row = (await client.query('SELECT number, started_at, ends_at, twist FROM seasons ORDER BY number DESC LIMIT 1')).rows[0];
  const t = row?.twist ? TWISTS[row.twist] : undefined;
  return {
    number: Number(row?.number ?? 1),
    startedAt: new Date(row?.started_at ?? Date.now()).toISOString(),
    endsAt: new Date(row?.ends_at ?? Date.now()).toISOString(),
    twist: t ? { id: row.twist, name: t.name, text: t.text } : null,
  };
}

/** The current season's twist id, for a new run. */
export async function currentTwist(client: pg.Pool | pg.PoolClient): Promise<string | undefined> {
  return (await client.query('SELECT twist FROM seasons ORDER BY number DESC LIMIT 1')).rows[0]?.twist ?? undefined;
}

let lastCheck = 0;

/** Starts the next season if this one is over. Cheap: looks at most once a minute. */
export async function rolloverIfDue(pool: pg.Pool, now = Date.now()): Promise<boolean> {
  if (now - lastCheck < 60_000) return false;
  lastCheck = now;
  const due = (await pool.query('SELECT 1 FROM seasons WHERE number = (SELECT max(number) FROM seasons) AND ends_at <= $1', [new Date(now)])).rowCount;
  return due ? startSeason(pool, { onlyIfDue: new Date(now) }) : false;
}

/** For tests: forget when the season was last checked. */
export function resetSeasonCheck(): void {
  lastCheck = 0;
}

/**
 * Starts a new season now. With onlyIfDue, does nothing unless the current one has ended by then
 * (two servers or two requests can't both start one: the row lock decides).
 */
export async function startSeason(pool: pg.Pool, opts: { onlyIfDue?: Date; twist?: string } = {}): Promise<boolean> {
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const cur = (await client.query('SELECT number, twist, ends_at FROM seasons ORDER BY number DESC LIMIT 1 FOR UPDATE')).rows[0];
    if (opts.onlyIfDue && cur && new Date(cur.ends_at) > opts.onlyIfDue) {
      await client.query('ROLLBACK');
      return false;
    }
    const old = Number(cur?.number ?? 0);
    // Placement titles for the season ending: the top ten on the furthest-round board, in each mode.
    if (old) {
      for (const hardcore of [false, true]) {
        const top = (await client.query(
          `SELECT user_id, max(best_round) AS best FROM runs WHERE season = $1 AND hardcore = $2 AND kind = 'main' AND best_round > 0
           GROUP BY user_id ORDER BY best DESC, min(updated_at) ASC LIMIT ${PLACED}`,
          [old, hardcore],
        )).rows as { user_id: string }[];
        for (const [i, row] of top.entries()) {
          const place = i === 0 ? 'Champion' : i < 3 ? 'Top 3' : 'Top 10';
          const name = `Season ${old}${hardcore ? ' Hardcore' : ''} ${place}`;
          await client.query(
            "INSERT INTO player_titles (user_id, title_id, name, source) VALUES ($1, $2, $3, 'season') ON CONFLICT DO NOTHING",
            [row.user_id, `season-${old}${hardcore ? '-hc' : ''}`, name],
          );
        }
      }
    }
    // Every King retires to its owner's King hall.
    await client.query("UPDATE throne SET status = 'retired', retired_at = now() WHERE status = 'reigning'");
    const ids = Object.keys(TWISTS).filter((id) => id !== cur?.twist);
    const twist = opts.twist && TWISTS[opts.twist] ? opts.twist : ids[randomInt(ids.length)] ?? null;
    await client.query(
      `INSERT INTO seasons (number, started_at, ends_at, twist) VALUES ($1, now(), now() + interval '${SEASON_DAYS} days', $2)`,
      [old + 1, twist],
    );
    await client.query('COMMIT');
    return true;
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

// ---------- the Ash shop: titles ----------

export interface ShopView {
  ash: number;
  worn: string | null;
  titles: { id: string; name: string; price: number | null; owned: boolean; locked: string | null }[];
  /** Skins on sale (and any owned), with the one worn for each class. */
  skins: { id: string; name: string; classId: string; price: number; owned: boolean; worn: boolean }[];
}

async function hasHardcoreCrown(client: pg.Pool | pg.PoolClient, userId: string): Promise<boolean> {
  return Boolean((await client.query("SELECT 1 FROM throne WHERE user_id = $1 AND tier = 'king' AND hardcore LIMIT 1", [userId])).rowCount);
}

async function lockReason(client: pg.Pool | pg.PoolClient, userId: string, needs: string | undefined): Promise<string | null> {
  if (needs === 'crown' && !(await hasCrowned(client, userId))) return 'Needs a crown';
  if (needs === 'hardcoreCrown' && !(await hasHardcoreCrown(client, userId))) return 'Needs a Hardcore crown';
  return null;
}

export async function shopView(pool: pg.Pool, userId: string): Promise<ShopView> {
  const player = (await pool.query('SELECT ash, title, skins FROM players WHERE user_id = $1', [userId])).rows[0];
  const owned = (await pool.query('SELECT title_id, name FROM player_titles WHERE user_id = $1 ORDER BY at', [userId])).rows as { title_id: string; name: string }[];
  const ownedIds = new Set(owned.map((o) => o.title_id));
  const titles: ShopView['titles'] = [];
  for (const [id, t] of Object.entries(SHOP_TITLES)) {
    titles.push({ id, name: t.name, price: t.price, owned: ownedIds.has(id), locked: ownedIds.has(id) ? null : await lockReason(pool, userId, t.needs) });
  }
  // Earned titles (season placements) are owned, never sold.
  for (const o of owned) if (!SHOP_TITLES[o.title_id]) titles.push({ id: o.title_id, name: o.name, price: null, owned: true, locked: null });
  const ownedSkins = new Set(((await pool.query('SELECT skin_id FROM player_skins WHERE user_id = $1', [userId])).rows as { skin_id: string }[]).map((r) => r.skin_id));
  const wornSkins = JSON.parse(player?.skins ?? '{}') as Record<string, string>;
  const skins = Object.entries(SKINS)
    .filter(([id, k]) => k.forSale || ownedSkins.has(id))
    .map(([id, k]) => ({ id, name: k.name, classId: k.class, price: k.price, owned: ownedSkins.has(id), worn: wornSkins[k.class] === id }));
  return { ash: Number(player?.ash ?? 0), worn: player?.title ?? null, titles, skins };
}

/** The skin a player wears for a class (one they own), for a new run. */
export async function wornSkin(client: pg.Pool | pg.PoolClient, userId: string, classId: string): Promise<string | undefined> {
  const row = (await client.query('SELECT skins FROM players WHERE user_id = $1', [userId])).rows[0];
  const id = (JSON.parse(row?.skins ?? '{}') as Record<string, string>)[classId];
  if (!id || SKINS[id]?.class !== classId) return undefined;
  return (await client.query('SELECT 1 FROM player_skins WHERE user_id = $1 AND skin_id = $2', [userId, id])).rowCount ? id : undefined;
}

export async function buySkin(pool: pg.Pool, userId: string, skinId: string): Promise<ShopResult> {
  const k = SKINS[skinId];
  if (!k || !k.forSale) return { ok: false, status: 400, reason: 'No such skin for sale' };
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const player = (await client.query('SELECT owns_online, ash, skins FROM players WHERE user_id = $1 FOR UPDATE', [userId])).rows[0];
    const fail = async (status: number, reason: string): Promise<ShopResult> => {
      await client.query('ROLLBACK');
      return { ok: false, status, reason };
    };
    if (!player?.owns_online) return await fail(403, 'The online game needs a key code');
    if ((await client.query('SELECT 1 FROM player_skins WHERE user_id = $1 AND skin_id = $2', [userId, skinId])).rowCount) return await fail(409, 'You already have it');
    if (Number(player.ash) < k.price) return await fail(402, 'Not enough Ash');
    // Bought means worn, for its class, from the next run.
    const worn = { ...(JSON.parse(player.skins ?? '{}') as Record<string, string>), [k.class]: skinId };
    await client.query('UPDATE players SET ash = ash - $2, skins = $3 WHERE user_id = $1', [userId, k.price, JSON.stringify(worn)]);
    await client.query('INSERT INTO player_skins (user_id, skin_id) VALUES ($1, $2)', [userId, skinId]);
    await client.query('COMMIT');
    return { ok: true };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

/** Wears an owned skin for its class, or the class's own look again (skinId null). */
export async function wearSkin(pool: pg.Pool, userId: string, classId: string, skinId: string | null): Promise<ShopResult> {
  if (!CLASSES[classId]) return { ok: false, status: 400, reason: 'No such class' };
  if (skinId !== null) {
    if (SKINS[skinId]?.class !== classId) return { ok: false, status: 400, reason: 'That skin is for another class' };
    if (!(await pool.query('SELECT 1 FROM player_skins WHERE user_id = $1 AND skin_id = $2', [userId, skinId])).rowCount) {
      return { ok: false, status: 400, reason: 'You don\'t have that skin' };
    }
  }
  const row = (await pool.query('SELECT skins FROM players WHERE user_id = $1', [userId])).rows[0];
  const worn = JSON.parse(row?.skins ?? '{}') as Record<string, string>;
  if (skinId) worn[classId] = skinId;
  else delete worn[classId];
  await pool.query('UPDATE players SET skins = $2 WHERE user_id = $1', [userId, JSON.stringify(worn)]);
  return { ok: true };
}

export type ShopResult = { ok: true } | { ok: false; status: number; reason: string };

export async function buyTitle(pool: pg.Pool, userId: string, titleId: string): Promise<ShopResult> {
  const t = SHOP_TITLES[titleId];
  if (!t) return { ok: false, status: 400, reason: 'No such title' };
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const player = (await client.query('SELECT owns_online, ash FROM players WHERE user_id = $1 FOR UPDATE', [userId])).rows[0];
    const fail = async (status: number, reason: string): Promise<ShopResult> => {
      await client.query('ROLLBACK');
      return { ok: false, status, reason };
    };
    if (!player?.owns_online) return await fail(403, 'The online game needs a key code');
    if ((await client.query('SELECT 1 FROM player_titles WHERE user_id = $1 AND title_id = $2', [userId, titleId])).rowCount) return await fail(409, 'You already have it');
    const locked = await lockReason(client, userId, t.needs);
    if (locked) return await fail(403, locked);
    if (Number(player.ash) < t.price) return await fail(402, 'Not enough Ash');
    await client.query('UPDATE players SET ash = ash - $2, title = $3 WHERE user_id = $1', [userId, t.price, titleId]);
    await client.query("INSERT INTO player_titles (user_id, title_id, name, source) VALUES ($1, $2, $3, 'shop')", [userId, titleId, t.name]);
    await client.query('COMMIT');
    return { ok: true };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

/** Wears an owned title, or none (null). */
export async function wearTitle(pool: pg.Pool, userId: string, titleId: string | null): Promise<ShopResult> {
  if (titleId !== null && !(await pool.query('SELECT 1 FROM player_titles WHERE user_id = $1 AND title_id = $2', [userId, titleId])).rowCount) {
    return { ok: false, status: 400, reason: 'You don\'t have that title' };
  }
  await pool.query('UPDATE players SET title = $2 WHERE user_id = $1', [userId, titleId]);
  return { ok: true };
}

/** SQL for the worn title's name, given the players table's alias (joined where names are shown). */
export function titleSql(p: string): string {
  return `(SELECT pt.name FROM player_titles pt WHERE pt.user_id = ${p}.user_id AND pt.title_id = ${p}.title) AS title`;
}

