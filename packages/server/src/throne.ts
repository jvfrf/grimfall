/**
 * The online throne (bible §5): real players' builds in rounds 10–12 of every cycle.
 *
 * - A run's build is saved as it enters round 10 having beaten the elite boss
 *   (a Pretender) and as it enters round 11 having beaten a Pretender (a
 *   Challenger). Winning round 12 crowns it: a King, which defends while its
 *   owner is offline.
 * - In those rounds the player is offered three builds saved at the same
 *   round (stage always matches), never their own and none fought recently,
 *   closest to their hidden skill rating; Kings by Reign rating. Dev-made
 *   Kings fill in while there are too few players.
 * - A King has three crown jewels: each lost defense shatters one, and with
 *   none left it is dethroned and retires to its owner's King hall. Each
 *   defense won raises its Reign rating. A player holds up to three Kings.
 */
import { randomInt, randomUUID } from 'node:crypto';
import {
  DEV_PREFIX, KING_POOL, buildTitle, currentOpponent, partsOf, roundInCycle,
  type FightRecord, type RunState, type ThroneCandidate, type ThroneTier,
} from '@grimfall/core';
import type pg from 'pg';
import { bannerSql, shownBanner, titleSql } from './seasons.js';

export const THRONE_MIGRATIONS = [
  `CREATE TABLE IF NOT EXISTS throne (
    id uuid PRIMARY KEY,
    user_id text NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    run_id uuid,
    tier text NOT NULL,
    round integer NOT NULL,
    class_id text NOT NULL,
    name text NOT NULL,
    parts text NOT NULL,
    skill real NOT NULL DEFAULT 0,
    status text NOT NULL DEFAULT 'snapshot',
    jewels integer,
    reign integer,
    defenses integer NOT NULL DEFAULT 0,
    losses integer NOT NULL DEFAULT 0,
    season integer NOT NULL DEFAULT 1,
    hardcore boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    retired_at timestamptz
  )`,
  `CREATE INDEX IF NOT EXISTS throne_offer ON throne (tier, round, status)`,
  `CREATE INDEX IF NOT EXISTS throne_owner ON throne (user_id, status)`,
  `CREATE UNIQUE INDEX IF NOT EXISTS throne_once_per_run ON throne (run_id, tier, round) WHERE run_id IS NOT NULL`,
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS skill real NOT NULL DEFAULT 0`,
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS recent_opponents text NOT NULL DEFAULT '[]'`,
  // Ash: the currency that carries across runs (bible §3), and when the player last saw their Kings' news.
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS ash integer NOT NULL DEFAULT 0`,
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS throne_seen_at timestamptz NOT NULL DEFAULT now()`,
  // Every challenge to a real King: the outcome, the tribute, and what it takes to replay it.
  `CREATE TABLE IF NOT EXISTS king_events (
    id bigserial PRIMARY KEY,
    king_id uuid NOT NULL REFERENCES throne(id) ON DELETE CASCADE,
    owner_id text NOT NULL,
    held boolean NOT NULL,
    ash integer NOT NULL DEFAULT 0,
    challenger text NOT NULL,
    challenger_build text NOT NULL,
    seed bigint NOT NULL,
    round integer NOT NULL,
    at timestamptz NOT NULL DEFAULT now()
  )`,
  `CREATE INDEX IF NOT EXISTS king_events_owner ON king_events (owner_id, at DESC)`,
  // Who challenged (so a deleted account's name can be taken out of others' King halls).
  `ALTER TABLE king_events ADD COLUMN IF NOT EXISTS challenger_id text`,
  `CREATE INDEX IF NOT EXISTS king_events_king ON king_events (king_id, at DESC)`,
  // Hardcore and seasons on runs, the build the leaderboards show, and the "Anonymous King" choice.
  `ALTER TABLE runs ADD COLUMN IF NOT EXISTS hardcore boolean NOT NULL DEFAULT false`,
  `ALTER TABLE runs ADD COLUMN IF NOT EXISTS season integer NOT NULL DEFAULT 1`,
  `ALTER TABLE runs ADD COLUMN IF NOT EXISTS final_build text`,
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS anonymous boolean NOT NULL DEFAULT false`,
  `CREATE TABLE IF NOT EXISTS seasons (
    number integer PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT now(),
    twist text
  )`,
  `INSERT INTO seasons (number) VALUES (1) ON CONFLICT DO NOTHING`,
  // Renown: the account level (bible §3), earned every run.
  `ALTER TABLE players ADD COLUMN IF NOT EXISTS renown_xp integer NOT NULL DEFAULT 0`,
];

/**
 * Renown (bible §3; numbers are a first guess): a finished run earns its furthest round in Renown points
 * (twice in Hardcore) plus 10 per King dethroned; every 40 points is a level. Fortune is +1% better odds
 * of sparkly chests per 5 levels, at most +10%.
 */
export const RENOWN = { perLevel: 40, perCrown: 10, fortuneEvery: 5, fortuneStep: 0.01, maxFortune: 0.1 };

export function renownLevel(xp: number): number {
  return 1 + Math.floor(Math.max(0, xp) / RENOWN.perLevel);
}

export function fortuneOf(level: number): number {
  return Math.min(RENOWN.maxFortune, Math.floor(level / RENOWN.fortuneEvery) * RENOWN.fortuneStep);
}

export function renownFor(bestRound: number, crowns: number, hardcore: boolean): number {
  return bestRound * (hardcore ? 2 : 1) + crowns * RENOWN.perCrown;
}

/** The season now running (the highest started). */
export async function currentSeason(client: pg.PoolClient | pg.Pool): Promise<number> {
  return Number((await client.query('SELECT max(number) AS n FROM seasons')).rows[0]?.n ?? 1);
}

/** Whether a player has ever been crowned online (it opens Hardcore). */
export async function hasCrowned(client: pg.PoolClient | pg.Pool, userId: string): Promise<boolean> {
  return Boolean((await client.query("SELECT 1 FROM throne WHERE user_id = $1 AND tier = 'king' LIMIT 1", [userId])).rowCount);
}

/**
 * Ash payouts (the bible leaves the numbers open; kept in one place): a finished run pays 3 per round
 * reached, a crowning 75, and each defense a King holds pays its owner tribute: 10, plus 2 for every point
 * of the challenger's skill rating above 10 (stronger challengers pay more). Hardcore runs and crownings pay
 * twice as much. Against the shop (2026-12-11): a typical run (round 6-8) earns about 20, so a 300-Ash
 * starter skin is about 13 runs and a 600-Ash prestige skin about 25, plus the crown it needs.
 */
export const ASH = { perRound: 3, crown: 75, tributeBase: 10, tributePerSkill: 2, hardcore: 2 };

export function tribute(challengerSkill: number): number {
  return ASH.tributeBase + Math.max(0, Math.round((challengerSkill - 10) * ASH.tributePerSkill));
}

/** Defenses kept per King for its record and replays (the free database is small). */
const EVENTS_PER_KING = 50;

/** Kings held at once (bible: up to three; a fourth crown retires the weakest, see crown()). */
export const MAX_KINGS = 3;
export const START_JEWELS = 3;
export const START_REIGN = 1000;
/** Reign rating moves: up for every defense won (more against stronger challengers), down for every loss. */
export const REIGN_WIN = 15;
export const REIGN_LOSS = 30;
/** Throne builds fought lately that won't be offered again. */
const RECENT = 20;

const TIERS: Record<number, ThroneTier> = { 10: 'pretender', 11: 'challenger', 12: 'king' };

/** The throne tier of a round (10, 11, 12 of any cycle), if it is one. */
export function tierOf(round: number): ThroneTier | undefined {
  return TIERS[roundInCycle(round)];
}

/**
 * The hidden skill rating: how far a player's runs get, as a moving average of each finished run's furthest
 * round (new players count as their first run). Only used to match like with like.
 */
export function nextSkill(skill: number, bestRound: number): number {
  return skill <= 0 ? bestRound : Math.round((skill * 0.7 + bestRound * 0.3) * 10) / 10;
}

/** A King's Reign rating to aim for when matching a challenger: stronger players meet stronger Kings. */
function reignTarget(skill: number): number {
  return START_REIGN + Math.round(25 * (skill - 12));
}

/** Words a display name may not contain (bible §5: an offensive-name filter). Matched after folding look-alikes. */
const BLOCKED = ['fuck', 'shit', 'cunt', 'nigg', 'fag', 'retard', 'rape', 'nazi', 'hitler', 'whore', 'slut', 'bitch', 'dick', 'cock', 'pussy', 'kike', 'spic', 'chink', 'tranny'];

/** Whether a name is fit to show to everyone. */
export function cleanName(name: string): boolean {
  const folded = name.toLowerCase().replace(/[0@]/g, 'o').replace(/[1!|]/g, 'i').replace(/3/g, 'e').replace(/[4]/g, 'a').replace(/[5$]/g, 's').replace(/7/g, 't').replace(/[^a-z]/g, '');
  return !BLOCKED.some((w) => folded.includes(w));
}

/** How a player appears to others: their name, or "Anonymous King" if they chose so, if a guest, or if the name isn't fit to show. */
export function displayName(row: { owner: string | null; anon: boolean | null; hidden?: boolean | null; title?: string | null }): string {
  if (row.anon) return 'A nameless wanderer';
  if (row.hidden || !row.owner || !cleanName(row.owner)) return 'Anonymous King';
  // The worn title (Ash shop or a season placement), where the query brought it.
  return row.title ? `${row.owner.slice(0, 32)}, ${row.title}` : row.owner.slice(0, 32);
}

function ownerName(row: { owner: string | null; anon: boolean | null; hidden?: boolean | null; title?: string | null }): string {
  return displayName(row);
}

/**
 * Before a fight: saves the build entering round 10 or 11 of a cycle (if it won the round before) as a
 * Pretender or Challenger, and hands back the build as it goes into the fight (a King is crowned with it).
 */
export async function beforeFight(client: pg.PoolClient, userId: string, runId: string, state: RunState): Promise<string> {
  const parts = partsOf(state, true);
  const tier = tierOf(state.round);
  const before = [...state.history].reverse().find((h) => h.round === state.round - 1);
  if ((tier === 'pretender' || tier === 'challenger') && before?.won) {
    const skill = (await client.query('SELECT skill FROM players WHERE user_id = $1', [userId])).rows[0]?.skill ?? 0;
    await client.query(
      `INSERT INTO throne (id, user_id, run_id, tier, round, class_id, name, parts, skill, hardcore, season) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
       ON CONFLICT DO NOTHING`,
      [randomUUID(), userId, runId, tier, state.round, state.classId, buildTitle(parts), JSON.stringify(parts), skill, !!state.hardcore, await currentSeason(client)],
    );
  }
  return JSON.stringify(parts);
}

export interface FightOutcome {
  /** Set when this fight crowned the run's build. */
  crowned?: { id: string; retired?: string };
  /** Set when the opponent was a real King: whether it held. */
  defense?: { kingId: string; held: boolean; jewels: number; dethroned: boolean };
}

/** After a fight: a real King's defense is counted, the opponent is remembered, and a win at round 12 crowns. */
export async function afterFight(
  client: pg.PoolClient, userId: string, runId: string, record: FightRecord, partsText: string, challengerBuild = '{}', hardcore = false,
): Promise<FightOutcome> {
  const out: FightOutcome = {};
  const throneId = record.throneId;
  if (throneId && !throneId.startsWith(DEV_PREFIX)) {
    const recent = JSON.parse((await client.query('SELECT recent_opponents FROM players WHERE user_id = $1', [userId])).rows[0]?.recent_opponents ?? '[]') as string[];
    const next = [throneId, ...recent.filter((id) => id !== throneId)].slice(0, RECENT);
    await client.query('UPDATE players SET recent_opponents = $2 WHERE user_id = $1', [userId, JSON.stringify(next)]);
    if (record.role === 'king') {
      const king = (await client.query("SELECT id, jewels, user_id AS owner FROM throne WHERE id = $1 AND status = 'reigning' FOR UPDATE", [throneId])).rows[0];
      if (king) {
        const held = !record.won;
        const jewels = held ? king.jewels : king.jewels - 1;
        const dethroned = jewels <= 0;
        await client.query(
          `UPDATE throne SET jewels = $2, defenses = defenses + $3, losses = losses + $4, reign = GREATEST(0, reign + $5),
             status = $6, retired_at = CASE WHEN $6 = 'retired' THEN now() ELSE retired_at END WHERE id = $1`,
          [king.id, jewels, held ? 1 : 0, held ? 0 : 1, held ? REIGN_WIN : -REIGN_LOSS, dethroned ? 'retired' : 'reigning'],
        );
        // Tribute for a defense held; every challenge is kept for the owner's record and replays.
        const me = (await client.query(`SELECT p.skill, p.anonymous AS hidden, u.name, u."isAnonymous" AS anon, ${titleSql('p')} FROM players p JOIN "user" u ON u.id = p.user_id WHERE p.user_id = $1`, [userId])).rows[0];
        const ash = held ? tribute(Number(me?.skill ?? 0)) : 0;
        if (ash) await client.query('UPDATE players SET ash = ash + $2 WHERE user_id = $1', [king.owner, ash]);
        await client.query(
          'INSERT INTO king_events (king_id, owner_id, held, ash, challenger, challenger_build, seed, round, challenger_id) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)',
          [king.id, king.owner, held, ash, ownerName({ owner: me?.name ?? null, anon: me?.anon ?? null, hidden: me?.hidden ?? null, title: me?.title ?? null }), challengerBuild, record.seed, record.round, userId],
        );
        await client.query(
          `DELETE FROM king_events WHERE king_id = $1 AND id NOT IN (SELECT id FROM king_events WHERE king_id = $1 ORDER BY at DESC LIMIT ${EVENTS_PER_KING})`,
          [king.id],
        );
        out.defense = { kingId: king.id, held, jewels, dethroned };
      }
    }
  }
  if (record.won && record.role === 'king') out.crowned = await crown(client, userId, runId, record.round, partsText, hardcore);
  return out;
}

/** Crowns a build: frozen exactly as it went into the fight it won. A fourth King retires the weakest of the others. */
async function crown(client: pg.PoolClient, userId: string, runId: string, round: number, partsText: string, hardcore: boolean): Promise<{ id: string; retired?: string }> {
  const parts = JSON.parse(partsText) as ThroneCandidate['parts'];
  const skill = (await client.query('SELECT skill FROM players WHERE user_id = $1', [userId])).rows[0]?.skill ?? 0;
  const id = randomUUID();
  const inserted = await client.query(
    `INSERT INTO throne (id, user_id, run_id, tier, round, class_id, name, parts, skill, status, jewels, reign, hardcore, season)
     VALUES ($1, $2, $3, 'king', $4, $5, $6, $7, $8, 'reigning', $9, $10, $11, $12) ON CONFLICT DO NOTHING`,
    [id, userId, runId, round, parts.classId, buildTitle(parts), partsText, skill, START_JEWELS, START_REIGN, hardcore, await currentSeason(client)],
  );
  if (!inserted.rowCount) return { id: '' };
  await client.query('UPDATE players SET ash = ash + $2 WHERE user_id = $1', [userId, ASH.crown * (hardcore ? ASH.hardcore : 1)]);
  const reigning = (await client.query(
    "SELECT id FROM throne WHERE user_id = $1 AND status = 'reigning' AND id <> $2 AND hardcore = $3 ORDER BY jewels ASC, reign ASC, created_at ASC",
    [userId, id, hardcore],
  )).rows as { id: string }[];
  let retired: string | undefined;
  if (reigning.length >= MAX_KINGS) {
    retired = reigning[0]!.id;
    await client.query("UPDATE throne SET status = 'retired', retired_at = now() WHERE id = $1", [retired]);
  }
  return { id, ...(retired ? { retired } : {}) };
}

/**
 * Fills the current round's three candidates if it is a throne round that has none yet. Changes the run;
 * the caller saves it.
 */
export async function prepareThrone(client: pg.PoolClient | pg.Pool, userId: string, state: RunState): Promise<boolean> {
  if (state.phase === 'ended') return false;
  const ref = currentOpponent(state);
  const tier = ref ? tierOf(ref.round) : undefined;
  if (!ref || !tier || ref.candidates?.length) return false;
  const player = (await client.query('SELECT skill, recent_opponents FROM players WHERE user_id = $1', [userId])).rows[0];
  const skill = Number(player?.skill ?? 0);
  const recent = JSON.parse(player?.recent_opponents ?? '[]') as string[];
  const king = tier === 'king';
  const rows = (await client.query(
    `SELECT t.id, t.tier, t.round, t.name, t.parts, t.jewels, t.reign, t.defenses, p.renown_xp, u.name AS owner, u."isAnonymous" AS anon, p.anonymous AS hidden, ${titleSql('p')}, ${bannerSql('p')}
     FROM throne t JOIN "user" u ON u.id = t.user_id JOIN players p ON p.user_id = t.user_id
     WHERE t.tier = $1 AND t.round = $2 AND t.status = $3 AND t.user_id <> $4 AND NOT (t.id::text = ANY($5::text[])) AND t.hardcore = $7 AND t.season = $8
     ORDER BY ${king ? 'abs(t.reign - $6)' : 'abs(t.skill - $6)'} ASC, random() LIMIT 3`,
    [tier, ref.round, king ? 'reigning' : 'snapshot', userId, recent, king ? reignTarget(skill) : skill, !!state.hardcore, await currentSeason(client)],
  )).rows;
  const candidates: ThroneCandidate[] = rows.map((r) => ({
    id: r.id, owner: ownerName(r), ...(shownBanner(r) ? { banner: shownBanner(r) } : {}), name: r.name, tier, round: r.round, parts: JSON.parse(r.parts), renown: renownLevel(r.renown_xp),
    ...(king ? { jewels: r.jewels, reign: r.reign, defenses: r.defenses } : {}),
  }));
  // Too few players at this stage yet: the dev-made Kings fill in.
  const pool = [...KING_POOL[tier]];
  while (candidates.length < 3 && pool.length) {
    const k = pool.splice(randomInt(pool.length), 1)[0]!;
    candidates.push({
      id: `${DEV_PREFIX}${k.id}`, owner: 'The house', name: k.name, tier, round: ref.round,
      parts: { classId: k.classId, level: ref.level, skills: k.skills, equipped: k.equipped, charms: k.charms, relics: k.relics },
    });
  }
  ref.candidates = candidates;
  return true;
}

// ---------- the player's side: news, the King hall, replays ----------

export interface ThroneNews {
  defended: number;
  fell: number;
  ash: number;
  dethroned: number;
}

/** What the player's Kings did since they last looked (the login summary). */
export async function throneNews(pool: pg.Pool, userId: string): Promise<ThroneNews> {
  const row = (await pool.query(
    `SELECT count(*) FILTER (WHERE e.held)::int AS defended, count(*) FILTER (WHERE NOT e.held)::int AS fell, coalesce(sum(e.ash), 0)::int AS ash,
       (SELECT count(*)::int FROM throne t WHERE t.user_id = $1 AND t.status = 'retired' AND t.retired_at > p.throne_seen_at AND t.losses >= 3) AS dethroned
     FROM players p LEFT JOIN king_events e ON e.owner_id = p.user_id AND e.at > p.throne_seen_at
     WHERE p.user_id = $1 GROUP BY p.throne_seen_at`,
    [userId],
  )).rows[0];
  return { defended: row?.defended ?? 0, fell: row?.fell ?? 0, ash: row?.ash ?? 0, dethroned: row?.dethroned ?? 0 };
}

export async function markNewsSeen(pool: pg.Pool, userId: string): Promise<void> {
  await pool.query('UPDATE players SET throne_seen_at = now() WHERE user_id = $1', [userId]);
}

export interface HallKing {
  id: string;
  name: string;
  classId: string;
  round: number;
  status: 'reigning' | 'retired';
  jewels: number;
  reign: number;
  defenses: number;
  losses: number;
  crownedAt: string;
  retiredAt: string | null;
  events: { id: string; held: boolean; ash: number; challenger: string; at: string }[];
}

/** Every King the player crowned, reigning first, with its latest challenges. */
export async function kingHall(pool: pg.Pool, userId: string): Promise<HallKing[]> {
  const kings = (await pool.query(
    `SELECT id, name, class_id, round, status, jewels, reign, defenses, losses, created_at, retired_at FROM throne
     WHERE user_id = $1 AND tier = 'king' ORDER BY status = 'reigning' DESC, created_at DESC LIMIT 60`,
    [userId],
  )).rows;
  const events = (await pool.query(
    `SELECT id, king_id, held, ash, challenger, at FROM king_events WHERE owner_id = $1 ORDER BY at DESC LIMIT 300`,
    [userId],
  )).rows;
  return kings.map((k) => ({
    id: k.id, name: k.name, classId: k.class_id, round: k.round, status: k.status, jewels: k.jewels ?? 0, reign: k.reign ?? 0,
    defenses: k.defenses, losses: k.losses, crownedAt: new Date(k.created_at).toISOString(), retiredAt: k.retired_at ? new Date(k.retired_at).toISOString() : null,
    events: events.filter((e) => e.king_id === k.id).slice(0, 12).map((e) => ({ id: String(e.id), held: e.held, ash: e.ash, challenger: e.challenger, at: new Date(e.at).toISOString() })),
  }));
}

/** What a replay of one defense needs: both builds and the fight's seed. Only the King's owner may watch it. */
export async function defenseReplay(pool: pg.Pool, userId: string, eventId: string): Promise<{ king: string; kingName: string; challenger: string; challengerName: string; seed: number; round: number; held: boolean } | null> {
  if (!/^\d{1,18}$/.test(eventId)) return null;
  const row = (await pool.query(
    `SELECT e.challenger_build, e.challenger, e.seed, e.round, e.held, t.parts, t.name FROM king_events e JOIN throne t ON t.id = e.king_id
     WHERE e.id = $1 AND e.owner_id = $2`,
    [eventId, userId],
  )).rows[0];
  return row ? { king: row.parts, kingName: row.name, challenger: row.challenger_build, challengerName: row.challenger, seed: Number(row.seed), round: row.round, held: row.held } : null;
}
