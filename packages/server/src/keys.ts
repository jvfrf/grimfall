/**
 * Key codes: how the online game is unlocked. itch.io hands one to each buyer;
 * the same codes go to press and streamers. A code works once.
 */
import { randomInt } from 'node:crypto';
import type pg from 'pg';

/** No 0/O, 1/I/L, 5/S, 2/Z: easy to read aloud and type. 27 characters, 12 of them: about 57 bits. */
const ALPHABET = 'ABCDEFGHJKMNPQRTUVWXY346789';

export function newKeyCode(): string {
  const groups: string[] = [];
  for (let g = 0; g < 3; g++) {
    let part = '';
    for (let i = 0; i < 4; i++) part += ALPHABET[randomInt(ALPHABET.length)];
    groups.push(part);
  }
  return `GRIM-${groups.join('-')}`;
}

/** Upper case, no spaces or dashes, so "grim abcd-efgh ijkl" finds GRIM-ABCD-EFGH-IJKL. */
export function normalizeKey(input: string): string {
  const raw = input.toUpperCase().replace(/[^A-Z0-9]/g, '');
  const body = raw.startsWith('GRIM') ? raw.slice(4) : raw;
  return body.length === 12 ? `GRIM-${body.slice(0, 4)}-${body.slice(4, 8)}-${body.slice(8)}` : '';
}

export async function mintKeys(pool: pg.Pool, count: number, note?: string): Promise<string[]> {
  const out: string[] = [];
  while (out.length < count) {
    const code = newKeyCode();
    const res = await pool.query('INSERT INTO key_codes (code, note) VALUES ($1, $2) ON CONFLICT DO NOTHING', [code, note ?? null]);
    if (res.rowCount) out.push(code);
  }
  return out;
}

export type RedeemResult = { ok: true } | { ok: false; reason: string };

export async function redeemKey(pool: pg.Pool, userId: string, input: string): Promise<RedeemResult> {
  const code = normalizeKey(input);
  if (!code) return { ok: false, reason: 'That is not a Grimfall key code' };
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const row = (await client.query('SELECT redeemed_by FROM key_codes WHERE code = $1 FOR UPDATE', [code])).rows[0];
    if (!row) {
      await client.query('ROLLBACK');
      return { ok: false, reason: 'That key code does not exist' };
    }
    if (row.redeemed_by && row.redeemed_by !== userId) {
      await client.query('ROLLBACK');
      return { ok: false, reason: 'That key code has already been used' };
    }
    await client.query('UPDATE key_codes SET redeemed_by = $2, redeemed_at = COALESCE(redeemed_at, now()) WHERE code = $1', [code, userId]);
    await client.query('INSERT INTO players (user_id, owns_online) VALUES ($1, true) ON CONFLICT (user_id) DO UPDATE SET owns_online = true', [userId]);
    await client.query('COMMIT');
    return { ok: true };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}
