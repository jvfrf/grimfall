/**
 * Seasons roll over by themselves (Kings retire, a new twist, placement titles), and the Ash shop sells
 * titles that show beside a name.
 */
import { describe, expect, it } from 'vitest';
import { TWISTS, loadRun } from '@grimfall/core';
import { resetSeasonCheck, rolloverIfDue, SEASON_DAYS } from '../src/seasons.js';
import { Browser, db, owner } from './helpers.js';

async function userId(b: Browser): Promise<string> {
  return (await b.call('GET', '/api/me')).json.user.id;
}

describe('seasons', () => {
  it('has a twist, gives it to new runs, and rolls over when the season ends', async () => {
    const before = (await new Browser().call('GET', '/api/season')).json;
    expect(TWISTS[before.twist.id]).toBeTruthy();
    expect(new Date(before.endsAt).getTime() - new Date(before.startedAt).getTime()).toBe(SEASON_DAYS * 86400_000);

    const a = await owner();
    const id = await userId(a);
    const run = (await a.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run;
    expect(loadRun(run.state).twist).toBe(before.twist.id);
    // A reigning King and a furthest round this season.
    await db.pool.query(
      `INSERT INTO throne (id, user_id, tier, round, class_id, name, parts, skill, status, jewels, reign, season)
       VALUES (gen_random_uuid(), $1, 'king', 12, 'reaver', 'Test Reaver', '{}', 0, 'reigning', 3, 1000, $2)`,
      [id, before.number],
    );
    await db.pool.query('UPDATE runs SET best_round = 40 WHERE id = $1', [run.id]);

    // Not over yet: nothing happens.
    resetSeasonCheck();
    expect(await rolloverIfDue(db.pool)).toBe(false);
    // Past its end: the next season starts.
    await db.pool.query('UPDATE seasons SET ends_at = now() - interval \'1 minute\' WHERE number = $1', [before.number]);
    resetSeasonCheck();
    expect(await rolloverIfDue(db.pool)).toBe(true);
    const after = (await new Browser().call('GET', '/api/season')).json;
    expect(after.number).toBe(before.number + 1);
    expect(after.twist.id).not.toBe(before.twist.id);
    expect((await db.pool.query("SELECT count(*)::int AS n FROM throne WHERE status = 'reigning'")).rows[0].n).toBe(0);
    // The best of the old season got a placement title; this season's board starts empty.
    const titles = (await db.pool.query('SELECT name FROM player_titles WHERE user_id = $1', [id])).rows.map((r) => r.name);
    expect(titles).toContain(`Season ${before.number} Champion`);
    expect((await a.call('GET', '/api/boards/round')).json.entries).toEqual([]);
    expect((await a.call('GET', `/api/boards/round?season=${before.number}`)).json.entries[0].name).toMatch(/A nameless wanderer|.+/);
  });
});

describe('the Ash shop', () => {
  it('sells titles for Ash, keeps locked ones locked, and shows the worn one beside the name', async () => {
    const a = await owner();
    const id = await userId(a);
    let shop = (await a.call('GET', '/api/shop')).json;
    expect(shop.ash).toBe(0);
    expect(shop.titles.find((t: { id: string }) => t.id === 'kingslayer').locked).toBe('Needs a crown');
    expect((await a.call('POST', '/api/shop/buy', { id: 'the_ashen' })).status).toBe(402);

    await db.pool.query('UPDATE players SET ash = 100 WHERE user_id = $1', [id]);
    expect((await a.call('POST', '/api/shop/buy', { id: 'kingslayer' })).status).toBe(403);
    expect((await a.call('POST', '/api/shop/buy', { id: 'the_ashen' })).status).toBe(200);
    expect((await a.call('POST', '/api/shop/buy', { id: 'the_ashen' })).status).toBe(409);
    shop = (await a.call('GET', '/api/shop')).json;
    expect(shop.ash).toBe(40);
    expect(shop.worn).toBe('the_ashen');
    expect((await a.call('POST', '/api/shop/wear', { id: 'grave_walker' })).status).toBe(400);
    expect((await a.call('POST', '/api/shop/wear', { id: null })).status).toBe(200);
    expect((await a.call('GET', '/api/shop')).json.worn).toBe(null);
    await a.call('POST', '/api/shop/wear', { id: 'the_ashen' });

    // On the boards: a signed-up player's name, then the title.
    await db.pool.query(`UPDATE "user" SET name = 'Mira', "isAnonymous" = false WHERE id = $1`, [id]);
    const run = (await a.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run;
    await db.pool.query('UPDATE runs SET best_round = 99 WHERE id = $1', [run.id]);
    const top = (await a.call('GET', '/api/boards/round')).json.entries[0];
    expect(top.name).toBe('Mira, the Ashen');
  });
});

describe('skins in the Ash shop', () => {
  it('shows unreleased skins as coming soon, sells only those marked for sale, wears a bought one for its class, and new runs and Kings show it', async () => {
    const { SKINS, partsOf } = await import('@grimfall/core');
    const a = await owner();
    const id = await userId(a);
    await db.pool.query('UPDATE players SET ash = 1000 WHERE user_id = $1', [id]);
    expect((await a.call('GET', '/api/shop')).json.skins.find((k: { id: string }) => k.id === 'skin_000')).toMatchObject({ forSale: false, owned: false, look: SKINS.skin_000!.look });
    expect((await a.call('POST', '/api/shop/buy-skin', { id: 'skin_000' })).status).toBe(400);

    SKINS.skin_000!.forSale = true;
    try {
      const listed = (await a.call('GET', '/api/shop')).json.skins.find((k: { id: string }) => k.id === 'skin_000');
      expect(listed).toMatchObject({ classId: 'reaver', owned: false, worn: false });
      expect((await a.call('POST', '/api/shop/buy-skin', { id: 'skin_000' })).status).toBe(200);
      expect((await a.call('POST', '/api/shop/buy-skin', { id: 'skin_000' })).status).toBe(409);
      const shop = (await a.call('GET', '/api/shop')).json;
      expect(shop.ash).toBe(1000 - SKINS.skin_000!.price);
      expect(shop.skins.find((k: { id: string }) => k.id === 'skin_000')).toMatchObject({ owned: true, worn: true });

      // A Reaver run wears it (and its build carries it); another class doesn't.
      const reaver = loadRun((await a.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run.state);
      expect(reaver.skin).toBe('skin_000');
      expect(partsOf(reaver).skin).toBe('skin_000');
      const templar = loadRun((await a.call('POST', '/api/runs', { classId: 'templar', replace: true })).json.run.state);
      expect(templar.skin).toBeUndefined();

      // Taken off, the class's own look comes back; it can't be worn on another class.
      expect((await a.call('POST', '/api/shop/wear-skin', { classId: 'templar', id: 'skin_000' })).status).toBe(400);
      expect((await a.call('POST', '/api/shop/wear-skin', { classId: 'reaver', id: null })).status).toBe(200);
      expect(loadRun((await a.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run.state).skin).toBeUndefined();
    } finally {
      SKINS.skin_000!.forSale = false;
    }
  });
});

describe('cosmetics in the Ash shop', () => {
  it('sells dyes, fires, chest looks and banners, wears one per kind, and dyes reach runs and Kings', async () => {
    const { COSMETICS, partsOf } = await import('@grimfall/core');
    const a = await owner();
    const id = await userId(a);
    await db.pool.query('UPDATE players SET ash = 1000 WHERE user_id = $1', [id]);
    const listed = (await a.call('GET', '/api/shop')).json.cosmetics as { id: string; kind: string; locked: string | null; filter?: object }[];
    expect(listed.length).toBe(Object.keys(COSMETICS).length);
    expect(listed.find((c) => c.id === 'dye_crimson')).toMatchObject({ kind: 'dye', owned: false, worn: false, locked: null, filter: COSMETICS.dye_crimson!.filter });
    expect(listed.find((c) => c.id === 'dye_bloodmoon')!.locked).toBe('Needs a Hardcore crown');
    expect((await a.call('POST', '/api/shop/buy-cosmetic', { id: 'dye_bloodmoon' })).status).toBe(403);
    expect((await a.call('POST', '/api/shop/buy-cosmetic', { id: 'nope' })).status).toBe(400);

    expect((await a.call('POST', '/api/shop/buy-cosmetic', { id: 'dye_crimson' })).status).toBe(200);
    expect((await a.call('POST', '/api/shop/buy-cosmetic', { id: 'dye_crimson' })).status).toBe(409);
    expect((await a.call('POST', '/api/shop/buy-cosmetic', { id: 'banner_skull' })).status).toBe(200);
    const shop = (await a.call('GET', '/api/shop')).json;
    expect(shop.ash).toBe(1000 - COSMETICS.dye_crimson!.price - COSMETICS.banner_skull!.price);
    expect(shop.cosmetics.find((c: { id: string }) => c.id === 'dye_crimson')).toMatchObject({ owned: true, worn: true });

    // A new run wears the dye, and so does the build a King is made from.
    const run = loadRun((await a.call('POST', '/api/runs', { classId: 'templar', replace: true })).json.run.state);
    expect(run.dye).toBe('dye_crimson');
    expect(partsOf(run).dye).toBe('dye_crimson');

    // One per kind; not across kinds; not one you don't own; and none at all.
    expect((await a.call('POST', '/api/shop/wear-cosmetic', { kind: 'fire', id: 'dye_crimson' })).status).toBe(400);
    expect((await a.call('POST', '/api/shop/wear-cosmetic', { kind: 'dye', id: 'dye_gilded' })).status).toBe(400);
    expect((await a.call('POST', '/api/shop/wear-cosmetic', { kind: 'hat', id: null })).status).toBe(400);
    expect((await a.call('POST', '/api/shop/wear-cosmetic', { kind: 'dye', id: null })).status).toBe(200);
    expect(loadRun((await a.call('POST', '/api/runs', { classId: 'templar', replace: true })).json.run.state).dye).toBeUndefined();

    // The banner flies beside the name on the boards, but not for a player who hides their name.
    await db.pool.query(`UPDATE "user" SET name = 'Corvin', "isAnonymous" = false WHERE id = $1`, [id]);
    const best = (await a.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run;
    await db.pool.query('UPDATE runs SET best_round = 999 WHERE id = $1', [best.id]);
    expect((await a.call('GET', '/api/boards/round')).json.entries[0]).toMatchObject({ name: 'Corvin', banner: 'banner_skull' });
    await db.pool.query('UPDATE players SET anonymous = true WHERE user_id = $1', [id]);
    expect((await a.call('GET', '/api/boards/round')).json.entries[0].banner).toBeUndefined();
  });
});
