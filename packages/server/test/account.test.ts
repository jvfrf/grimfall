/**
 * A player's own data (export, delete) and the admin page.
 */
import { describe, expect, it } from 'vitest';
import { DEPARTED } from '../src/account.js';
import { afterFight } from '../src/throne.js';
import { Browser, config, db, owner } from './helpers.js';

async function userId(b: Browser): Promise<string> {
  return (await b.call('GET', '/api/me')).json.user.id;
}

describe('your data', () => {
  it('exports everything kept about you, and deletes it all on request', async () => {
    const a = await owner();
    const id = await userId(a);
    await a.call('POST', '/api/runs', { classId: 'reaver', replace: true });
    const code = (await db.pool.query('SELECT code FROM key_codes WHERE redeemed_by = $1', [id])).rows[0]?.code;
    const data = (await a.call('GET', '/api/me/export')).json;
    expect(data.user.id).toBe(id);
    expect(data.player.owns_online).toBe(true);
    expect(data.runs.length).toBe(1);
    expect(JSON.stringify(data)).not.toMatch(/password|token/i);
    expect(data.runs[0].final_state).toBe(null); // still in progress: its secrets stay secret

    // A King of A's that B challenged, and one of B's that A challenged.
    const b = await owner();
    const bId = await userId(b);
    const client = await db.pool.connect();
    try {
      const parts = JSON.stringify({ classId: 'reaver', level: 12, skills: {}, equipped: {}, charms: [], relics: [] });
      const bKing = (await afterFight(client, bId, '00000000-0000-0000-0000-000000000301', { round: 12, opponent: 'K', role: 'king', won: true, durationMs: 1, seed: 1, relicsUsed: [] }, parts)).crowned!.id;
      await afterFight(client, id, '00000000-0000-0000-0000-000000000302', { round: 12, opponent: 'K', role: 'king', won: false, durationMs: 1, seed: 2, relicsUsed: [], throneId: bKing }, '{}', '{}');
    } finally {
      client.release();
    }
    expect((await a.call('POST', '/api/me/delete', {})).status).toBe(400);
    expect((await a.call('POST', '/api/me/delete', { confirm: 'DELETE' })).status).toBe(200);
    expect((await a.call('GET', '/api/me')).status).toBe(401);
    for (const table of ['players', 'runs', 'throne', 'player_titles']) {
      expect((await db.pool.query(`SELECT count(*)::int AS n FROM ${table} WHERE user_id = $1`, [id])).rows[0].n).toBe(0);
    }
    expect((await db.pool.query('SELECT count(*)::int AS n FROM session WHERE "userId" = $1', [id])).rows[0].n).toBe(0);
    // B's King hall keeps the fight, without A's name.
    const events = (await db.pool.query('SELECT challenger, challenger_id FROM king_events WHERE owner_id = $1', [bId])).rows;
    expect(events).toEqual([{ challenger: DEPARTED, challenger_id: null }]);
    // A's key code is free again for the same buyer.
    if (code) expect((await db.pool.query('SELECT redeemed_by FROM key_codes WHERE code = $1', [code])).rows[0].redeemed_by).toBe(null);
  });
});

describe('the admin page', () => {
  it('can also be opened by players marked admin in the database', async () => {
    const b = await owner();
    const id = await userId(b);
    expect((await b.call('GET', '/api/admin/stats')).status).toBe(403);
    await db.pool.query('UPDATE players SET admin = true WHERE user_id = $1', [id]);
    expect((await b.call('GET', '/api/me')).json.admin).toBe(true);
    expect((await b.call('GET', '/api/admin/stats')).status).toBe(200);
  });

  it('is for admins only, and gives numbers and moderation tools', async () => {
    const a = await owner();
    expect((await a.call('GET', '/api/admin/stats')).status).toBe(403);
    expect((await a.call('GET', '/api/me')).json.admin).toBeUndefined();
    const id = await userId(a);
    config.admins.push(id);
    try {
      expect((await a.call('GET', '/api/me')).json.admin).toBe(true);
      const stats = (await a.call('GET', '/api/admin/stats')).json;
      expect(stats.players.accounts).toBeGreaterThan(0);
      expect(stats.players.owners).toBeGreaterThan(0);
      expect(Array.isArray(stats.keys)).toBe(true);
      expect((await a.call('GET', '/api/admin/flags')).status).toBe(200);
      const found = (await a.call('GET', `/api/admin/find?q=${id}`)).json.players;
      expect(found[0].id).toBe(id);
      expect((await a.call('POST', '/api/admin/rename', { userId: id, name: 'Renamed Player' })).status).toBe(200);
      expect((await db.pool.query('SELECT name FROM "user" WHERE id = $1', [id])).rows[0].name).toBe('Renamed Player');
      expect((await a.call('POST', '/api/admin/retire', { kingId: '00000000-0000-0000-0000-000000000000' })).status).toBe(404);
      expect((await a.call('POST', '/api/admin/ash', { userId: id, amount: 500 })).status).toBe(200);
      expect((await a.call('POST', '/api/admin/ash', { userId: id, amount: 1.5 })).status).toBe(400);
      expect((await a.call('GET', '/api/shop')).json.ash).toBe(500);
      const before = stats.season.number;
      expect((await a.call('POST', '/api/admin/season', { twist: 'season_of_sets' })).status).toBe(400);
      expect((await a.call('POST', '/api/admin/season', { confirm: 'NEW SEASON', twist: 'season_of_sets' })).status).toBe(200);
      const after = (await a.call('GET', '/api/season')).json;
      expect(after.number).toBe(before + 1);
      expect(after.twist.id).toBe('season_of_sets');
    } finally {
      config.admins.length = 0;
    }
  });
});
