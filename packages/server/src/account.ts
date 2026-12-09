/**
 * The player's own data: a copy of everything kept about them (export), and deleting the account.
 *
 * Deleting removes the account and everything tied to it: sign-in methods and sessions, the player
 * record (purchase, Codex, Ash, Renown, titles), runs, and every throne build and King (with the
 * challenges they kept). In other players' King halls, challenges they made stay (the fights happened)
 * but their name becomes "A departed wanderer". A key code they redeemed becomes free again, so the
 * same buyer can redeem it on a new account.
 */
import type pg from 'pg';

export const DEPARTED = 'A departed wanderer';

export async function deleteAccount(pool: pg.Pool, userId: string): Promise<void> {
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const user = (await client.query('SELECT email FROM "user" WHERE id = $1 FOR UPDATE', [userId])).rows[0];
    if (!user) {
      await client.query('ROLLBACK');
      return;
    }
    await client.query("UPDATE king_events SET challenger = $2, challenger_id = NULL WHERE challenger_id = $1", [userId, DEPARTED]);
    await client.query('DELETE FROM session WHERE "userId" = $1', [userId]);
    await client.query('DELETE FROM account WHERE "userId" = $1', [userId]);
    if (user.email) await client.query('DELETE FROM verification WHERE identifier = $1', [user.email]);
    // The rest goes with the user row (ON DELETE CASCADE): players, runs, throne and its events, titles.
    await client.query('DELETE FROM "user" WHERE id = $1', [userId]);
    await client.query('COMMIT');
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

/** Everything kept about a player, as JSON (secrets and other players' data left out). */
export async function exportAccount(pool: pg.Pool, userId: string): Promise<Record<string, unknown>> {
  const q = async (sql: string): Promise<Record<string, unknown>[]> => (await pool.query(sql, [userId])).rows;
  const [user] = await q('SELECT id, name, email, "emailVerified", "isAnonymous", "createdAt", "updatedAt" FROM "user" WHERE id = $1');
  return {
    exportedAt: new Date().toISOString(),
    user,
    signInMethods: await q('SELECT "providerId", "accountId", "createdAt" FROM account WHERE "userId" = $1'),
    sessions: await q('SELECT "createdAt", "expiresAt", "ipAddress", "userAgent" FROM session WHERE "userId" = $1'),
    player: (await q('SELECT * FROM players WHERE user_id = $1'))[0] ?? null,
    keyCodes: await q('SELECT code, redeemed_at FROM key_codes WHERE redeemed_by = $1'),
    titles: await q('SELECT title_id, name, source, at FROM player_titles WHERE user_id = $1'),
    runs: await q(
      // A run in progress keeps its secrets (unopened chests, the seed) until it's over.
      "SELECT id, kind, daily, class_id, status, best_round, crowns, hardcore, season, final_build, CASE WHEN status <> 'active' THEN state END AS final_state, created_at, updated_at FROM runs WHERE user_id = $1 ORDER BY created_at",
    ),
    throne: await q(
      'SELECT id, tier, round, class_id, name, parts, status, jewels, reign, defenses, losses, season, hardcore, created_at, retired_at FROM throne WHERE user_id = $1 ORDER BY created_at',
    ),
    challengesToYourKings: await q('SELECT king_id, held, ash, challenger, round, at FROM king_events WHERE owner_id = $1 ORDER BY at'),
  };
}
