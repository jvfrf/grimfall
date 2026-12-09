/**
 * Sign-in, by Better Auth: guest, email and password, magic link (when an email
 * service is set up), Google and Discord (when their keys are set). Sessions are
 * cookies on the game's own address: the Cloudflare proxy makes the API look
 * like part of the site, so no third-party cookies are involved.
 *
 * A guest who later signs in properly keeps everything: linkGuest moves the
 * guest's purchase, Codex and runs onto the real account before the guest
 * account is deleted.
 */
import { betterAuth } from 'better-auth';
import { getMigrations } from 'better-auth/db/migration';
import { anonymous, magicLink } from 'better-auth/plugins';
import { mergeHints } from '@grimfall/core';
import type pg from 'pg';
import type { Config } from './config.js';

export function authOptions(config: Config, pool: pg.Pool) {
  return {
    database: pool,
    baseURL: config.publicUrl,
    secret: config.secret,
    trustedOrigins: [config.publicUrl],
    emailAndPassword: {
      enabled: true,
      minPasswordLength: 8,
      autoSignIn: true,
      ...(config.email
        ? { sendResetPassword: async ({ user, url }: { user: { email: string }; url: string }) => sendEmail(config, user.email, 'Reset your Grimfall password', `Reset your password: ${url}`) }
        : {}),
    },
    socialProviders: {
      ...(config.google ? { google: config.google } : {}),
      ...(config.discord ? { discord: config.discord } : {}),
    },
    account: { accountLinking: { enabled: true } },
    user: { deleteUser: { enabled: true } },
    rateLimit: { enabled: config.rateLimit, window: 60, max: 60 },
    advanced: { ipAddress: { ipAddressHeaders: ['x-client-ip'] } },
    plugins: [
      anonymous({
        onLinkAccount: async ({ anonymousUser, newUser }) => {
          await linkGuest(pool, anonymousUser.user.id, newUser.user.id);
        },
      }),
      ...(config.email
        ? [magicLink({ sendMagicLink: async ({ email, url }) => sendEmail(config, email, 'Sign in to Grimfall', `Sign in to Grimfall: ${url}\n\nThe link works once, for 5 minutes.`) })]
        : []),
    ],
  };
}

export function makeAuth(config: Config, pool: pg.Pool) {
  return betterAuth(authOptions(config, pool));
}

export type Auth = ReturnType<typeof makeAuth>;

/** Creates or updates Better Auth's own tables. */
export async function migrateAuth(config: Config, pool: pg.Pool): Promise<void> {
  const { runMigrations } = await getMigrations(authOptions(config, pool));
  await runMigrations();
}

/** Moves a guest's ownership, Codex and runs onto the account they signed in with. */
export async function linkGuest(pool: pg.Pool, guestId: string, userId: string): Promise<void> {
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    await client.query('INSERT INTO players (user_id) VALUES ($1) ON CONFLICT DO NOTHING', [userId]);
    const guest = (await client.query('SELECT * FROM players WHERE user_id = $1', [guestId])).rows[0];
    if (guest) {
      const mine = (await client.query('SELECT * FROM players WHERE user_id = $1 FOR UPDATE', [userId])).rows[0];
      const codex = [...new Set([...JSON.parse(mine.codex), ...JSON.parse(guest.codex)])];
      const hints = mergeHints(JSON.parse(mine.hints), JSON.parse(guest.hints));
      await client.query(
        `UPDATE players SET owns_online = owns_online OR $2, codex = $3, hints = $4,
           runs = runs + $5, crowns = crowns + $6, best_round = GREATEST(best_round, $7) WHERE user_id = $1`,
        [userId, guest.owns_online, JSON.stringify(codex), JSON.stringify(hints), guest.runs, guest.crowns, guest.best_round],
      );
    }
    // The account keeps its own run in progress if it has one; otherwise it takes the guest's.
    // (Per kind: the main run and the Daily Run.) A Daily Run both played on the same day keeps the account's.
    await client.query(
      `UPDATE runs SET status = 'abandoned' WHERE user_id = $1 AND status = 'active'
         AND kind IN (SELECT kind FROM runs WHERE user_id = $2 AND status = 'active')`,
      [guestId, userId],
    );
    await client.query(
      `UPDATE runs SET status = CASE WHEN status = 'active' THEN 'abandoned' ELSE status END, daily = NULL
       WHERE user_id = $1 AND daily IN (SELECT daily FROM runs WHERE user_id = $2 AND daily IS NOT NULL)`,
      [guestId, userId],
    );
    await client.query('UPDATE runs SET user_id = $2 WHERE user_id = $1', [guestId, userId]);
    await client.query('UPDATE key_codes SET redeemed_by = $2 WHERE redeemed_by = $1', [guestId, userId]);
    await client.query('COMMIT');
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

async function sendEmail(config: Config, to: string, subject: string, text: string): Promise<void> {
  if (!config.email) return;
  const res = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { Authorization: `Bearer ${config.email.apiKey}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ from: config.email.from, to, subject, text }),
  });
  if (!res.ok) throw new Error(`Email failed: ${res.status} ${await res.text()}`);
}
