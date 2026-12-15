/**
 * The HTTP API. Everything lives under /api, so the Cloudflare proxy can pass
 * /api/* through and serve the game files itself.
 *
 *   GET  /api/health                  is the server up (and, with ?db=1, the database)
 *   GET  /api/config                  the game version and which sign-in methods are on
 *   *    /api/auth/*                  Better Auth: sign in, sign up, sign out, session
 *   GET  /api/me                      the signed-in player: ownership, lifetime numbers
 *   POST /api/keys/redeem             { code } unlocks the online game
 *   GET  /api/runs/current            the run in progress, if any
 *   POST /api/runs                    { classId, replace? } starts a run
 *   POST /api/runs/:id/actions        { version, actions: [{ seq, a, h }] }  actions the browser already applied
 *   POST /api/runs/:id/do             { version, seq, action }  a dice action only the server can do
 *   POST /api/runs/:id/abandon
 *   GET  /api/daily                   today's Daily Run: the one in progress, or how it went
 *   POST /api/daily                   { classId } starts today's Daily Run (once a day)
 *   GET  /api/boards/daily            the day's board (?day=YYYY-MM-DD), display only
 *   GET  /api/season                  the season: number, end, twist
 *   GET  /api/shop                    the Ash shop's titles, owned and worn
 *   POST /api/shop/buy                { id } buys a title with Ash (and wears it)
 *   POST /api/shop/wear               { id | null } wears an owned title, or none
 *   POST /api/shop/buy-skin           { id } buys a skin with Ash (and wears it for its class)
 *   POST /api/shop/wear-skin          { classId, id | null } wears an owned skin, or the class's own look
 *   POST /api/shop/buy-cosmetic       { id } buys a dye, camp fire, chest look or banner with Ash (and wears it)
 *   POST /api/shop/wear-cosmetic      { kind, id | null } wears an owned cosmetic of that kind, or none
 *   GET  /api/me/export               a copy of everything kept about the player (JSON)
 *   POST /api/me/delete               { confirm: 'DELETE' } deletes the account and all its data
 *   *    /api/admin/*                 the admin page (ADMIN_USER_IDS or players.admin): stats, flags, find, rename, ash, skins, retire, season
 */
import { Hono, type Context } from 'hono';
import { bodyLimit } from 'hono/body-limit';
import { GAME_VERSION } from '@grimfall/core';
import type pg from 'pg';
import type { Auth } from './auth.js';
import type { Config } from './config.js';
import { redeemKey } from './keys.js';
import { abandonRun, applyActions, currentRun, doAction, startRun } from './runs.js';
import { board, boardBuild, parseBoardQuery } from './boards.js';
import { dailyBoard, dailyInfo, startDaily } from './daily.js';
import { deleteAccount, exportAccount } from './account.js';
import { adminFind, adminFlags, adminGiveAsh, adminGiveSkins, isAdmin, adminNewSeason, adminRename, adminRetireKing, adminStats, type AdminResult } from './admin.js';
import { buyCosmetic, buySkin, buyTitle, rolloverIfDue, wearCosmetic, wearSkin, seasonInfo, shopView, wearTitle, wornCosmetics } from './seasons.js';
import { RENOWN, defenseReplay, fortuneOf, hasCrowned, kingHall, markNewsSeen, renownLevel, throneNews } from './throne.js';

/** Renown as the profile shows it: level, progress to the next, and the Fortune it gives. */
function renownView(xp: number): { level: number; xp: number; next: number; fortune: number } {
  const level = renownLevel(xp);
  return { level, xp: xp - (level - 1) * RENOWN.perLevel, next: RENOWN.perLevel, fortune: fortuneOf(level) };
}

interface Env {
  Variables: { userId: string; user: { id: string; name: string; email: string; isAnonymous?: boolean | null } };
}

/** At most 10 key-code tries per account per hour: codes can't be guessed by brute force. */
const KEY_TRIES = 10;
const keyTries = new Map<string, { count: number; since: number }>();

function allowKeyTry(userId: string): boolean {
  const now = Date.now();
  const entry = keyTries.get(userId);
  if (!entry || now - entry.since > 3_600_000) {
    keyTries.set(userId, { count: 1, since: now });
    return true;
  }
  entry.count++;
  return entry.count <= KEY_TRIES;
}

export function createApp(config: Config, pool: pg.Pool, auth: Auth): Hono<Env> {
  const app = new Hono<Env>();

  // Only our Cloudflare proxy may talk to the server directly (health checks excepted).
  app.use('/api/*', async (c, next) => {
    if (config.proxySecret && c.req.path !== '/api/health' && c.req.header('x-proxy-secret') !== config.proxySecret) {
      return c.json({ error: 'Not found' }, 404);
    }
    await next();
  });
  app.use('/api/*', bodyLimit({ maxSize: 256 * 1024, onError: (c) => c.json({ error: 'Too large' }, 413) }));

  app.get('/api/health', async (c) => {
    if (c.req.query('db')) await pool.query('SELECT 1');
    return c.json({ ok: true, version: GAME_VERSION });
  });

  app.get('/api/config', (c) =>
    c.json({
      version: GAME_VERSION,
      signIn: { guest: true, password: true, magicLink: Boolean(config.email), passwordReset: Boolean(config.email), google: Boolean(config.google), discord: Boolean(config.discord) },
      ...(config.buyUrl ? { buyUrl: config.buyUrl } : {}),
    }),
  );

  app.on(['GET', 'POST'], '/api/auth/*', (c) => auth.handler(c.req.raw));

  // Everything below needs a signed-in player.
  const signedIn = async (c: Context<Env>, next: () => Promise<void>) => {
    const session = await auth.api.getSession({ headers: c.req.raw.headers });
    if (!session) return c.json({ error: 'Sign in first' }, 401);
    c.set('userId', session.user.id);
    c.set('user', session.user as Env['Variables']['user']);
    await pool.query('INSERT INTO players (user_id) VALUES ($1) ON CONFLICT DO NOTHING', [session.user.id]);
    await next();
  };
  app.use('/api/me', signedIn);
  app.use('/api/me/*', signedIn);
  app.use('/api/keys/*', signedIn);
  app.use('/api/runs', signedIn);
  app.use('/api/runs/*', signedIn);
  app.use('/api/daily', signedIn);
  app.use('/api/shop', signedIn);
  app.use('/api/shop/*', signedIn);
  app.use('/api/admin/*', signedIn);
  app.use('/api/admin/*', async (c, next) => {
    if (!(await isAdmin(pool, config.admins, c.get('userId')))) return c.json({ error: 'Not an admin' }, 403);
    await next();
  });

  app.get('/api/me', async (c) => {
    // A season that has ended rolls over the first time anyone looks after its end.
    await rolloverIfDue(pool);
    const user = c.get('user');
    const p = (await pool.query(
      `SELECT owns_online, codex, runs, crowns, best_round, ash, anonymous, renown_xp,
         (SELECT count(*)::int FROM throne t WHERE t.user_id = players.user_id AND t.status = 'reigning') AS reigning,
         (SELECT pt.name FROM player_titles pt WHERE pt.user_id = players.user_id AND pt.title_id = players.title) AS title_name
       FROM players WHERE user_id = $1`,
      [user.id],
    )).rows[0];
    return c.json({
      user: { id: user.id, name: user.name, email: user.isAnonymous ? null : user.email, guest: Boolean(user.isAnonymous) },
      ownsOnline: Boolean(p?.owns_online),
      stats: { runs: p?.runs ?? 0, crowns: p?.crowns ?? 0, bestRound: p?.best_round ?? 0, codex: JSON.parse(p?.codex ?? '[]').length, ash: p?.ash ?? 0, reigning: p?.reigning ?? 0 },
      hardcoreOpen: p?.owns_online ? await hasCrowned(pool, user.id) : false,
      renown: renownView(p?.renown_xp ?? 0),
      anonymous: Boolean(p?.anonymous),
      news: p?.owns_online ? await throneNews(pool, user.id) : null,
      // what they wear from the Ash shop: { dye, fire, chest, banner } (the client shows the fire, chests and banner)
      cosmetics: p?.owns_online ? await wornCosmetics(pool, user.id) : {},
      title: p?.title_name ?? null,
      ...((await isAdmin(pool, config.admins, user.id)) ? { admin: true } : {}),
    });
  });

  // The player's own data: a copy of all of it, or deleting it all.
  app.get('/api/me/export', async (c) => {
    c.header('Content-Disposition', 'attachment; filename="grimfall-my-data.json"');
    return c.json(await exportAccount(pool, c.get('userId')));
  });
  app.post('/api/me/delete', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    if (body.confirm !== 'DELETE') return c.json({ error: 'Type DELETE to confirm' }, 400);
    await deleteAccount(pool, c.get('userId'));
    return c.json({ ok: true });
  });

  // The admin page.
  const done = (c: Context<Env>, r: AdminResult) => (r.ok ? c.json({ ok: true }) : c.json({ error: r.reason }, r.status as 400));
  app.get('/api/admin/stats', async (c) => c.json(await adminStats(pool)));
  app.get('/api/admin/flags', async (c) => c.json({ runs: await adminFlags(pool) }));
  app.get('/api/admin/find', async (c) => c.json({ players: await adminFind(pool, (c.req.query('q') ?? '').slice(0, 100)) }));
  app.post('/api/admin/rename', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    return done(c, await adminRename(pool, String(body.userId ?? ''), String(body.name ?? '')));
  });
  app.post('/api/admin/ash', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    return done(c, await adminGiveAsh(pool, String(body.userId ?? ''), Number(body.amount)));
  });
  app.post('/api/admin/skins', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    return done(c, await adminGiveSkins(pool, String(body.userId ?? ''), String(body.skinId ?? 'all')));
  });
  app.post('/api/admin/retire', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    return done(c, await adminRetireKing(pool, String(body.kingId ?? '')));
  });
  app.post('/api/admin/season', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    if (body.confirm !== 'NEW SEASON') return c.json({ error: 'Type NEW SEASON to confirm' }, 400);
    return done(c, await adminNewSeason(pool, typeof body.twist === 'string' && body.twist ? body.twist : undefined));
  });

  app.post('/api/keys/redeem', async (c) => {
    const userId = c.get('userId');
    if (!allowKeyTry(userId)) return c.json({ error: 'Too many tries: wait an hour' }, 429);
    const body = await c.req.json().catch(() => ({}));
    const result = await redeemKey(pool, userId, typeof body.code === 'string' ? body.code : '');
    return result.ok ? c.json({ ok: true }) : c.json({ error: result.reason }, 400);
  });

  app.get('/api/runs/current', async (c) => c.json({ run: await currentRun(pool, c.get('userId')) }));

  app.post('/api/runs', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await startRun(pool, c.get('userId'), String(body.classId ?? ''), body.replace === true, body.hardcore === true);
    return result.ok ? c.json({ run: result.run }) : c.json({ error: result.reason }, result.status as 400);
  });

  app.post('/api/runs/:id/actions', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await applyActions(pool, c.get('userId'), c.req.param('id'), String(body.version ?? ''), body.actions);
    if (!result.ok) return c.json({ error: result.reason }, result.status as 400);
    return c.json(result);
  });

  app.post('/api/runs/:id/do', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await doAction(pool, c.get('userId'), c.req.param('id'), String(body.version ?? ''), body.seq, body.action);
    if (!result.ok) return c.json({ error: result.reason }, result.status as 400);
    return c.json(result);
  });

  // The Daily Run: beside the main run, once a day, the same seed for everyone.
  app.get('/api/daily', async (c) => c.json(await dailyInfo(pool, c.get('userId'))));
  app.post('/api/daily', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await startDaily(pool, c.get('userId'), String(body.classId ?? ''));
    return result.ok ? c.json({ run: result.run }) : c.json({ error: result.reason }, result.status as 400);
  });

  // The season and its twist: public.
  app.get('/api/season', async (c) => {
    await rolloverIfDue(pool);
    return c.json(await seasonInfo(pool));
  });

  // The Ash shop: titles, skins and other cosmetics (looks only).
  app.get('/api/shop', async (c) => c.json(await shopView(pool, c.get('userId'))));
  app.post('/api/shop/buy', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await buyTitle(pool, c.get('userId'), String(body.id ?? ''));
    return result.ok ? c.json({ ok: true }) : c.json({ error: result.reason }, result.status as 400);
  });
  app.post('/api/shop/wear', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await wearTitle(pool, c.get('userId'), typeof body.id === 'string' ? body.id : null);
    return result.ok ? c.json({ ok: true }) : c.json({ error: result.reason }, result.status as 400);
  });

  app.post('/api/shop/buy-skin', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await buySkin(pool, c.get('userId'), String(body.id ?? ''));
    return result.ok ? c.json({ ok: true }) : c.json({ error: result.reason }, result.status as 400);
  });
  app.post('/api/shop/wear-skin', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await wearSkin(pool, c.get('userId'), String(body.classId ?? ''), typeof body.id === 'string' ? body.id : null);
    return result.ok ? c.json({ ok: true }) : c.json({ error: result.reason }, result.status as 400);
  });
  app.post('/api/shop/buy-cosmetic', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await buyCosmetic(pool, c.get('userId'), String(body.id ?? ''));
    return result.ok ? c.json({ ok: true }) : c.json({ error: result.reason }, result.status as 400);
  });
  app.post('/api/shop/wear-cosmetic', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    const result = await wearCosmetic(pool, c.get('userId'), String(body.kind ?? ''), typeof body.id === 'string' ? body.id : null);
    return result.ok ? c.json({ ok: true }) : c.json({ error: result.reason }, result.status as 400);
  });

  // Leaderboards: public, no sign-in needed.
  app.get('/api/boards/daily', async (c) => {
    const day = c.req.query('day');
    if (day && !/^\d{4}-\d{2}-\d{2}$/.test(day)) return c.json({ error: 'Bad day' }, 400);
    return c.json(await dailyBoard(pool, day || undefined));
  });
  app.get('/api/boards/:board', async (c) => {
    const q = parseBoardQuery(c.req.param('board'), c.req.query('class') || undefined, c.req.query('hardcore'), c.req.query('season'));
    return q ? c.json(await board(pool, q)) : c.json({ error: 'No such board' }, 400);
  });
  app.get('/api/boards/build/:kind/:id', async (c) => {
    const b = await boardBuild(pool, c.req.param('kind'), c.req.param('id'));
    return b ? c.json(b) : c.json({ error: 'No such build' }, 404);
  });

  // The player's own settings: appear as "Anonymous King" on boards and to challengers.
  app.post('/api/me/anonymous', async (c) => {
    const body = await c.req.json().catch(() => ({}));
    await pool.query('UPDATE players SET anonymous = $2 WHERE user_id = $1', [c.get('userId'), body.on === true]);
    return c.json({ ok: true });
  });

  // The King hall: every King crowned, its record, and replays of its defenses (owner only).
  app.use('/api/kings', signedIn);
  app.use('/api/kings/*', signedIn);
  app.get('/api/kings', async (c) => c.json({ kings: await kingHall(pool, c.get('userId')) }));
  app.post('/api/kings/seen', async (c) => {
    await markNewsSeen(pool, c.get('userId'));
    return c.json({ ok: true });
  });
  app.get('/api/kings/replay/:id', async (c) => {
    const replay = await defenseReplay(pool, c.get('userId'), c.req.param('id'));
    return replay ? c.json(replay) : c.json({ error: 'No such defense' }, 404);
  });

  app.post('/api/runs/:id/abandon', async (c) => c.json({ ok: await abandonRun(pool, c.get('userId'), c.req.param('id')) }));

  app.onError((err, c) => {
    console.error(err);
    return c.json({ error: 'Server error' }, 500);
  });

  return app;
}
