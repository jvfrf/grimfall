/**
 * What the server tests share: an app on an embedded Postgres, a browser that keeps cookies, and an online
 * run played the way the real browser plays it.
 */
import { afterAll, beforeAll, expect } from 'vitest';
import { GAME_VERSION, applyAction, isServerAction, loadRun, onlineFingerprint, type Action, type RunState } from '@grimfall/core';
import { createApp } from '../src/app.js';
import { makeAuth, migrateAuth } from '../src/auth.js';
import { readConfig, type Config } from '../src/config.js';
import { migrate, openDb, type Db } from '../src/db.js';
import { mintKeys } from '../src/keys.js';

export const ORIGIN = 'http://localhost:5173';
export let db: Db;
export let app: ReturnType<typeof createApp>;
export let config: Config;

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
export class Browser {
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
export class OnlineRun {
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

export async function guest(): Promise<Browser> {
  const b = new Browser();
  const res = await b.call('POST', '/api/auth/sign-in/anonymous', {});
  expect(res.status).toBe(200);
  return b;
}


/** A guest who has redeemed a key code. */
export async function owner(): Promise<Browser> {
  const b = await guest();
  const [code] = await mintKeys(db.pool, 1);
  await b.call('POST', '/api/keys/redeem', { code });
  return b;
}
