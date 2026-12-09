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
];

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

function ownerName(row: { owner: string | null; anon: boolean | null }): string {
  return row.anon || !row.owner ? 'A nameless wanderer' : row.owner;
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
      `INSERT INTO throne (id, user_id, run_id, tier, round, class_id, name, parts, skill) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
       ON CONFLICT DO NOTHING`,
      [randomUUID(), userId, runId, tier, state.round, state.classId, buildTitle(parts), JSON.stringify(parts), skill],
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
export async function afterFight(client: pg.PoolClient, userId: string, runId: string, record: FightRecord, partsText: string): Promise<FightOutcome> {
  const out: FightOutcome = {};
  const throneId = record.throneId;
  if (throneId && !throneId.startsWith(DEV_PREFIX)) {
    const recent = JSON.parse((await client.query('SELECT recent_opponents FROM players WHERE user_id = $1', [userId])).rows[0]?.recent_opponents ?? '[]') as string[];
    const next = [throneId, ...recent.filter((id) => id !== throneId)].slice(0, RECENT);
    await client.query('UPDATE players SET recent_opponents = $2 WHERE user_id = $1', [userId, JSON.stringify(next)]);
    if (record.role === 'king') {
      const king = (await client.query("SELECT id, jewels FROM throne WHERE id = $1 AND status = 'reigning' FOR UPDATE", [throneId])).rows[0];
      if (king) {
        const held = !record.won;
        const jewels = held ? king.jewels : king.jewels - 1;
        const dethroned = jewels <= 0;
        await client.query(
          `UPDATE throne SET jewels = $2, defenses = defenses + $3, losses = losses + $4, reign = GREATEST(0, reign + $5),
             status = $6, retired_at = CASE WHEN $6 = 'retired' THEN now() ELSE retired_at END WHERE id = $1`,
          [king.id, jewels, held ? 1 : 0, held ? 0 : 1, held ? REIGN_WIN : -REIGN_LOSS, dethroned ? 'retired' : 'reigning'],
        );
        out.defense = { kingId: king.id, held, jewels, dethroned };
      }
    }
  }
  if (record.won && record.role === 'king') out.crowned = await crown(client, userId, runId, record.round, partsText);
  return out;
}

/** Crowns a build: frozen exactly as it went into the fight it won. A fourth King retires the weakest of the others. */
async function crown(client: pg.PoolClient, userId: string, runId: string, round: number, partsText: string): Promise<{ id: string; retired?: string }> {
  const parts = JSON.parse(partsText) as ThroneCandidate['parts'];
  const skill = (await client.query('SELECT skill FROM players WHERE user_id = $1', [userId])).rows[0]?.skill ?? 0;
  const id = randomUUID();
  const inserted = await client.query(
    `INSERT INTO throne (id, user_id, run_id, tier, round, class_id, name, parts, skill, status, jewels, reign)
     VALUES ($1, $2, $3, 'king', $4, $5, $6, $7, $8, 'reigning', $9, $10) ON CONFLICT DO NOTHING`,
    [id, userId, runId, round, parts.classId, buildTitle(parts), partsText, skill, START_JEWELS, START_REIGN],
  );
  if (!inserted.rowCount) return { id: '' };
  const reigning = (await client.query(
    "SELECT id FROM throne WHERE user_id = $1 AND status = 'reigning' AND id <> $2 ORDER BY jewels ASC, reign ASC, created_at ASC",
    [userId, id],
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
    `SELECT t.id, t.tier, t.round, t.name, t.parts, t.jewels, t.reign, t.defenses, u.name AS owner, u."isAnonymous" AS anon
     FROM throne t JOIN "user" u ON u.id = t.user_id
     WHERE t.tier = $1 AND t.round = $2 AND t.status = $3 AND t.user_id <> $4 AND NOT (t.id::text = ANY($5::text[])) AND NOT t.hardcore
     ORDER BY ${king ? 'abs(t.reign - $6)' : 'abs(t.skill - $6)'} ASC, random() LIMIT 3`,
    [tier, ref.round, king ? 'reigning' : 'snapshot', userId, recent, king ? reignTarget(skill) : skill],
  )).rows;
  const candidates: ThroneCandidate[] = rows.map((r) => ({
    id: r.id, owner: ownerName(r), name: r.name, tier, round: r.round, parts: JSON.parse(r.parts),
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
