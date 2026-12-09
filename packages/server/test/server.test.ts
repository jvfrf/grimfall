/**
 * The server end to end, against a real (embedded) Postgres: guests, key codes,
 * server-checked runs, resyncs, and a guest keeping everything when they sign up.
 */
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { GAME_VERSION, HIDDEN_SEED, applyAction, isServerAction, loadRun, onlineFingerprint, saveRun, type Action, type RunState } from '@grimfall/core';
import { createApp } from '../src/app.js';
import { makeAuth, migrateAuth } from '../src/auth.js';
import { readConfig, type Config } from '../src/config.js';
import { migrate, openDb, type Db } from '../src/db.js';
import { mintKeys, normalizeKey } from '../src/keys.js';

const ORIGIN = 'http://localhost:5173';
let db: Db;
let app: ReturnType<typeof createApp>;
let config: Config;

beforeAll(async () => {
  config = { ...readConfig({}), proxySecret: 'test-proxy-secret', rateLimit: false };
  db = await openDb(config, { memory: true });
  await migrateAuth(config, db.pool);
  await migrate(db.pool);
  app = createApp(config, db.pool, makeAuth(config, db.pool));
}, 60_000);

afterAll(async () => {
  await db.close();
});

/** A browser: keeps cookies between calls, like the real one does on the game's own address. */
class Browser {
  cookies = new Map<string, string>();

  async call(method: string, path: string, body?: unknown, extra: Record<string, string> = {}): Promise<{ status: number; json: any }> {
    const headers: Record<string, string> = { origin: ORIGIN, 'x-proxy-secret': 'test-proxy-secret', ...extra };
    if (body !== undefined) headers['content-type'] = 'application/json';
    if (this.cookies.size) headers.cookie = [...this.cookies].map(([k, v]) => `${k}=${v}`).join('; ');
    const res = await app.request(`http://localhost${path}`, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
    for (const line of res.headers.getSetCookie()) {
      const [pair] = line.split(';');
      const eq = pair!.indexOf('=');
      const name = pair!.slice(0, eq);
      const value = pair!.slice(eq + 1);
      if (value === '' || /max-age=0/i.test(line)) this.cookies.delete(name);
      else this.cookies.set(name, value);
    }
    const text = await res.text();
    return { status: res.status, json: text ? JSON.parse(text) : null };
  }
}

/**
 * Plays a run the way the browser does: local actions are applied here and sent in a batch with the
 * fingerprint they produced; dice actions go to the server (after the batch), and its copy is taken.
 */
class OnlineRun {
  state: RunState;
  seq: number;
  pending: { seq: number; a: Action; h: string }[] = [];
  constructor(public id: string, text: string, seq: number) {
    this.state = loadRun(text);
    this.seq = seq;
  }
  sent(a: Action): { seq: number; a: Action; h: string } {
    applyAction(this.state, a);
    return { seq: this.seq++, a, h: onlineFingerprint(this.state) };
  }
  async flush(b: Browser): Promise<void> {
    if (!this.pending.length) return;
    const res = (await b.call('POST', `/api/runs/${this.id}/actions`, { version: GAME_VERSION, actions: this.pending })).json;
    expect(res.resync).toBeUndefined();
    expect(res.seq).toBe(this.seq);
    this.pending = [];
  }
  /** One action, done where the real game would do it. Returns the server's result for a dice action. */
  async play(b: Browser, a: Action): Promise<unknown> {
    if (!isServerAction(a, this.state)) {
      this.pending.push(this.sent(a));
      return undefined;
    }
    await this.flush(b);
    const res = (await b.call('POST', `/api/runs/${this.id}/do`, { version: GAME_VERSION, seq: this.seq, action: a })).json;
    expect(res.ok).toBe(true);
    this.state = loadRun(res.run.state);
    this.seq = res.seq;
    return res;
  }
}

async function guest(): Promise<Browser> {
  const b = new Browser();
  const res = await b.call('POST', '/api/auth/sign-in/anonymous', {});
  expect(res.status).toBe(200);
  return b;
}

describe('the server', () => {
  it('answers health and config without signing in', async () => {
    const b = new Browser();
    expect((await b.call('GET', '/api/health')).json.version).toBe(GAME_VERSION);
    const cfg = (await b.call('GET', '/api/config')).json;
    expect(cfg.signIn).toMatchObject({ guest: true, password: true, magicLink: false, google: false, discord: false });
  });

  it('refuses requests that did not come through the proxy', async () => {
    const res = await app.request('http://localhost/api/config', { headers: { origin: ORIGIN } });
    expect(res.status).toBe(404);
  });

  it('needs a signed-in player for everything else', async () => {
    const b = new Browser();
    expect((await b.call('GET', '/api/me')).status).toBe(401);
    expect((await b.call('POST', '/api/runs', { classId: 'reaver' })).status).toBe(401);
  });

  it('lets a guest in, but not into the online game without a key code', async () => {
    const b = await guest();
    const me = (await b.call('GET', '/api/me')).json;
    expect(me.user.guest).toBe(true);
    expect(me.ownsOnline).toBe(false);
    expect((await b.call('POST', '/api/runs', { classId: 'reaver' })).status).toBe(403);
  });

  it('unlocks the game with a key code, once', async () => {
    const [code] = await mintKeys(db.pool, 1, 'test');
    const a = await guest();
    expect((await a.call('POST', '/api/keys/redeem', { code: 'GRIM-AAAA-BBBB-CCCC' })).status).toBe(400);
    expect((await a.call('POST', '/api/keys/redeem', { code: code!.toLowerCase().replace(/-/g, ' ') })).json).toEqual({ ok: true });
    expect((await a.call('GET', '/api/me')).json.ownsOnline).toBe(true);
    const b = await guest();
    expect((await b.call('POST', '/api/keys/redeem', { code })).json.error).toMatch(/already been used/);
  });

  it('stops guessing key codes after 10 tries an hour', async () => {
    const b = await guest();
    for (let i = 0; i < 10; i++) expect((await b.call('POST', '/api/keys/redeem', { code: 'nope' })).status).toBe(400);
    expect((await b.call('POST', '/api/keys/redeem', { code: 'nope' })).status).toBe(429);
  });

  it('reads key codes however they are typed', () => {
    expect(normalizeKey('grim abcd-efgh ijkl')).toBe('GRIM-ABCD-EFGH-IJKL');
    expect(normalizeKey('ABCDEFGHIJKL')).toBe('GRIM-ABCD-EFGH-IJKL');
    expect(normalizeKey('GRIM-ABC')).toBe('');
  });
});

describe('server-checked runs', () => {
  async function owner(): Promise<Browser> {
    const b = await guest();
    const [code] = await mintKeys(db.pool, 1);
    await b.call('POST', '/api/keys/redeem', { code });
    return b;
  }

  it('starts a run with a seed the server picks, one run at a time', async () => {
    const b = await owner();
    const first = (await b.call('POST', '/api/runs', { classId: 'huntress' })).json.run;
    expect(first.seq).toBe(0);
    expect(loadRun(first.state).classId).toBe('huntress');
    expect((await b.call('POST', '/api/runs', { classId: 'reaver' })).status).toBe(409);
    const second = (await b.call('POST', '/api/runs', { classId: 'reaver', replace: true })).json.run;
    expect(second.id).not.toBe(first.id);
    expect((await b.call('GET', '/api/runs/current')).json.run.id).toBe(second.id);
    expect((await b.call('POST', '/api/runs', { classId: 'nobody', replace: true })).status).toBe(400);
  });

  it('replays a played run and agrees with the browser, through fights', async () => {
    const b = await owner();
    const view = (await b.call('POST', '/api/runs', { classId: 'reaver' })).json.run;
    const run = new OnlineRun(view.id, view.state, view.seq);
    let fights = 0;
    for (let round = 0; round < 6 && run.state.phase !== 'ended'; round++) {
      if (run.state.phase === 'starter' || run.state.phase === 'loot') await run.play(b, { t: 'open', index: 0 });
      await run.play(b, { t: 'merchant' });
      for (const skill of ['frenzy', 'toughness', 'brute_force']) await run.play(b, { t: 'learn', skill });
      for (const p of run.state.inventory.backpack) if (p.loot.kind === 'gear') await run.play(b, { t: 'equip', uid: p.loot.uid });
      await run.play(b, { t: 'sort' });
      const res = (await run.play(b, { t: 'fight' })) as { result: { ok: boolean; result: { events: unknown[] } }; fight: { left: unknown; right: unknown } };
      expect(res.result.ok).toBe(true);
      expect(res.result.result.events.length).toBeGreaterThan(0);
      expect(res.fight.left).toBeTruthy();
      fights++;
    }
    await run.flush(b);
    expect(fights).toBeGreaterThan(2);
    expect(run.state.history.length).toBeGreaterThan(2);
    const stored = (await b.call('GET', '/api/runs/current')).json.run;
    if (stored) expect(stored.state).toBe(saveRun(run.state));
  });

  it('keeps the seed, unopened chests and unidentified affixes from the browser', async () => {
    const b = await owner();
    const view = (await b.call('POST', '/api/runs', { classId: 'huntress' })).json.run;
    const copy = loadRun(view.state);
    expect(copy.seed).toBe(HIDDEN_SEED);
    expect(copy.chests.length).toBe(3);
    expect(copy.chests.every((c) => c.loot.length === 0)).toBe(true);
    const row = (await db.pool.query('SELECT seed, state FROM runs WHERE id = $1', [view.id])).rows[0];
    expect(row.seed).toMatch(/^[0-9a-f]{32}$/);
    expect(view.state.includes(row.seed)).toBe(false);
    expect(loadRun(row.state).chests.some((c) => c.loot.length > 0)).toBe(true);
    // Opening a chest shows its loot (from the server) and nothing else.
    const run = new OnlineRun(view.id, view.state, view.seq);
    const opened = (await run.play(b, { t: 'open', index: 0 })) as { result: { ok: boolean; loot: unknown[] } };
    expect(opened.result.ok).toBe(true);
    expect(opened.result.loot.length).toBeGreaterThan(0);
    expect(JSON.stringify(opened).includes(row.seed)).toBe(false);
  });

  it('refuses dice rolled in the browser and keeps its own', async () => {
    const b = await owner();
    const view = (await b.call('POST', '/api/runs', { classId: 'reaver' })).json.run;
    const run = new OnlineRun(view.id, view.state, view.seq);
    const res = (await b.call('POST', `/api/runs/${run.id}/actions`, { version: GAME_VERSION, actions: [run.sent({ t: 'open', index: 0 })] })).json;
    expect(res.why).toBe('server action');
    expect(loadRun(res.resync.state).phase).toBe('starter');
    // And a dice action asked for out of step is turned away.
    expect((await b.call('POST', `/api/runs/${run.id}/do`, { version: GAME_VERSION, seq: 7, action: { t: 'open', index: 0 } })).status).toBe(409);
  });

  it('ignores a batch sent twice (a retry after a lost reply)', async () => {
    const b = await owner();
    const view = (await b.call('POST', '/api/runs', { classId: 'templar' })).json.run;
    const run = new OnlineRun(view.id, view.state, view.seq);
    await run.play(b, { t: 'open', index: 1 });
    const batch = [run.sent({ t: 'sort' }), run.sent({ t: 'sort' })];
    const once = (await b.call('POST', `/api/runs/${run.id}/actions`, { version: GAME_VERSION, actions: batch })).json;
    const twice = (await b.call('POST', `/api/runs/${run.id}/actions`, { version: GAME_VERSION, actions: batch })).json;
    expect(once).toEqual({ ok: true, seq: 3 });
    expect(twice).toEqual({ ok: true, seq: 3 });
  });

  it('hands back its own copy when the browser\'s has been edited', async () => {
    const b = await owner();
    const view = (await b.call('POST', '/api/runs', { classId: 'reaver' })).json.run;
    const run = new OnlineRun(view.id, view.state, view.seq);
    await run.play(b, { t: 'open', index: 0 });
    run.state.gold += 5000; // edited in the browser's dev tools
    const sorting = run.sent({ t: 'sort' });
    const res = (await b.call('POST', `/api/runs/${run.id}/actions`, { version: GAME_VERSION, actions: [sorting] })).json;
    expect(res.why).toBe('mismatch');
    const truth = loadRun(res.resync.state);
    expect(truth.gold).toBe(run.state.gold - 5000);
    const row = (await db.pool.query('SELECT mismatches FROM runs WHERE id = $1', [run.id])).rows[0];
    expect(row.mismatches).toBe(1);
  });

  it('refuses made-up actions and gaps in the numbering', async () => {
    const b = await owner();
    const view = (await b.call('POST', '/api/runs', { classId: 'reaver' })).json.run;
    const bad = (await b.call('POST', `/api/runs/${view.id}/actions`, { version: GAME_VERSION, actions: [{ seq: 0, a: { t: 'win' }, h: 'x' }] })).json;
    expect(bad.why).toBe('not an action');
    const gap = (await b.call('POST', `/api/runs/${view.id}/actions`, { version: GAME_VERSION, actions: [{ seq: 5, a: { t: 'sort' }, h: 'x' }] })).json;
    expect(gap.why).toBe('gap');
    expect(gap.resync.seq).toBe(0);
  });

  it('tells an old browser to reload', async () => {
    const b = await owner();
    const view = (await b.call('POST', '/api/runs', { classId: 'reaver' })).json.run;
    const res = await b.call('POST', `/api/runs/${view.id}/actions`, { version: 'old', actions: [{ seq: 0, a: { t: 'sort' }, h: 'x' }] });
    expect(res.status).toBe(426);
  });

  it('never lets one player touch another\'s run', async () => {
    const a = await owner();
    const view = (await a.call('POST', '/api/runs', { classId: 'reaver' })).json.run;
    const b = await owner();
    expect((await b.call('POST', `/api/runs/${view.id}/actions`, { version: GAME_VERSION, actions: [{ seq: 0, a: { t: 'sort' }, h: 'x' }] })).status).toBe(404);
    expect((await b.call('POST', `/api/runs/${view.id}/abandon`)).json.ok).toBe(false);
  });
});

describe('a guest signing up keeps everything (gate 1)', () => {
  it('keeps the purchase, the run and the Codex on the new account', async () => {
    const b = await guest();
    const [code] = await mintKeys(db.pool, 1);
    await b.call('POST', '/api/keys/redeem', { code });
    const view = (await b.call('POST', '/api/runs', { classId: 'pyromancer' })).json.run;
    const run = new OnlineRun(view.id, view.state, view.seq);
    await run.play(b, { t: 'open', index: 0 });
    const guestId = (await b.call('GET', '/api/me')).json.user.id;

    const signUp = await b.call('POST', '/api/auth/sign-up/email', { email: 'ash@example.com', password: 'correct horse', name: 'Ash' });
    expect(signUp.status).toBe(200);
    const me = (await b.call('GET', '/api/me')).json;
    expect(me.user.guest).toBe(false);
    expect(me.user.id).not.toBe(guestId);
    expect(me.ownsOnline).toBe(true);
    expect((await b.call('GET', '/api/runs/current')).json.run.id).toBe(run.id);

    // The guest account is gone; signing in again later finds the same account.
    expect((await db.pool.query('SELECT 1 FROM "user" WHERE id = $1', [guestId])).rowCount).toBe(0);
    const later = new Browser();
    expect((await later.call('POST', '/api/auth/sign-in/email', { email: 'ash@example.com', password: 'correct horse' })).status).toBe(200);
    expect((await later.call('GET', '/api/runs/current')).json.run.id).toBe(run.id);
    expect((await later.call('GET', '/api/me')).json.ownsOnline).toBe(true);
  });
});
