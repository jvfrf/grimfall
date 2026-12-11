/**
 * The online game's side of the browser: the account, and the queue of actions
 * on their way to the server.
 *
 * In an online run every change goes through act() (act.ts): it is applied here
 * at once, then queued with the run's fingerprint after it. The queue is sent in
 * small batches. The server replays each action on its own copy; if its copy
 * comes out different, it sends that copy back and the browser takes it.
 *
 * The server sleeps when nobody has played for 15 minutes (free hosting), so
 * the first call after a quiet spell can take about a minute. Nothing waits on
 * the queue: play goes on, and the queue catches up.
 */
import type { ThroneOutcome } from './nav';
import { GAME_VERSION, loadRun, onlineFingerprint, type Action, type Build, type RunState, type Team } from '@grimfall/core';

export interface OnlineConfig {
  version: string;
  signIn: { guest: boolean; password: boolean; magicLink: boolean; passwordReset?: boolean; google: boolean; discord: boolean };
  buyUrl?: string;
}

export interface Me {
  user: { id: string; name: string; email: string | null; guest: boolean };
  ownsOnline: boolean;
  stats: { runs: number; crowns: number; bestRound: number; codex: number; ash: number; reigning: number };
  /** What the player's Kings did since they last looked (online owners only). */
  news: { defended: number; fell: number; ash: number; dethroned: number } | null;
  /** Hardcore opens after the first crown online. */
  hardcoreOpen: boolean;
  anonymous: boolean;
  /** Renown (online accounts): level, points into this level, points per level, and the Fortune it gives. */
  renown: { level: number; xp: number; next: number; fortune: number };
  /** The admin page is open to this account. */
  admin?: true;
  /** What they wear from the Ash shop, one per kind: { dye, fire, chest, banner } (cosmetic ids). */
  cosmetics?: Record<string, string>;
  /** The worn title's name ("the Ashen"), if any. */
  title?: string | null;
}

export interface RunView {
  id: string;
  seq: number;
  version: string;
  state: string;
}

interface Sent {
  seq: number;
  a: Action;
  h: string;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** Shown while a call takes long: the server waking up. */
const WAKING_AFTER_MS = 3000;
/** Actions wait this long for company before being sent. */
const BATCH_DELAY_MS = 1500;
/** Sent at once: socketing can complete a runeword, which is worth saving straight away. */
const SEND_NOW = new Set<Action['t']>(['socket']);

type Listener = () => void;

export const online = {
  config: null as OnlineConfig | null,
  me: null as Me | null,
  /** The online run being played (null when playing offline). */
  runId: null as string | null,
  /** The next action's number in the run. */
  seq: 0,
  queue: [] as Sent[],
  /** A call is taking long enough that the server must be waking up. */
  waking: false,
  /** Set when the queue can't reach the server; it keeps retrying. */
  trouble: '' as string,
  /** Called when the server replaced the run (resync) or the status line changed. */
  onChange: (() => {}) as Listener,
  /** Called with the server's copy of the run when the browser's was wrong. */
  onResync: ((_state: RunState) => {}) as (state: RunState) => void,
  /** Called when the run can't go on online (an old version of the page, a run already over). */
  onFatal: ((_message: string) => {}) as (message: string) => void,

  get active(): boolean {
    return this.runId !== null;
  },
};

let timer: ReturnType<typeof setTimeout> | null = null;
let sending: Promise<void> | null = null;
let retryMs = 2000;

/** One call to the API, on the game's own address (the Cloudflare proxy, or Vite's in development). */
export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  const slow = setTimeout(() => {
    online.waking = true;
    online.onChange();
  }, WAKING_AFTER_MS);
  try {
    const res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    });
    const text = await res.text();
    const json = text ? (JSON.parse(text) as Record<string, unknown>) : {};
    if (!res.ok) throw new ApiError(res.status, String(json.error ?? json.message ?? `Error ${res.status}`));
    return json as T;
  } finally {
    clearTimeout(slow);
    if (online.waking) {
      online.waking = false;
      online.onChange();
    }
  }
}

export async function loadConfig(): Promise<OnlineConfig> {
  online.config = await api<OnlineConfig>('GET', '/config');
  return online.config;
}

/** Who is signed in (null if no one). */
export async function refreshMe(): Promise<Me | null> {
  try {
    online.me = await api<Me>('GET', '/me');
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) online.me = null;
    else throw err;
  }
  return online.me;
}

// ---------- signing in ----------

export async function signInGuest(): Promise<void> {
  await api('POST', '/auth/sign-in/anonymous', {});
  await refreshMe();
}

export async function signUp(name: string, email: string, password: string): Promise<void> {
  await api('POST', '/auth/sign-up/email', { name: name || email.split('@')[0], email, password });
  await refreshMe();
}

export async function signIn(email: string, password: string): Promise<void> {
  await api('POST', '/auth/sign-in/email', { email, password });
  await refreshMe();
}

export async function sendMagicLink(email: string): Promise<void> {
  await api('POST', '/auth/sign-in/magic-link', { email, callbackURL: returnUrl() });
}

/** Forgot password: emails a link that brings the player back here (?reset=1&token=…) to choose a new one. */
export async function requestPasswordReset(email: string): Promise<void> {
  await api('POST', '/auth/request-password-reset', { email, redirectTo: `${window.location.origin}/?reset=1` });
}

/** Sets a new password from a reset link's token. */
export async function resetPassword(token: string, newPassword: string): Promise<void> {
  await api('POST', '/auth/reset-password', { token, newPassword });
}

/** A signed-in player changes their password (signing out their other devices). */
export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  await api('POST', '/auth/change-password', { currentPassword, newPassword, revokeOtherSessions: true });
}

/** Google or Discord: the browser leaves for the provider and comes back signed in. */
export async function signInWith(provider: 'google' | 'discord'): Promise<void> {
  const res = await api<{ url?: string }>('POST', '/auth/sign-in/social', { provider, callbackURL: returnUrl() });
  if (res.url) window.location.href = res.url;
}

export async function signOut(): Promise<void> {
  await flush();
  await api('POST', '/auth/sign-out', {});
  online.me = null;
  leaveRun();
}

export async function redeemKey(code: string): Promise<void> {
  await api('POST', '/keys/redeem', { code });
  await refreshMe();
}

/** Back to this page, opened on the online screen, after a sign-in elsewhere. */
function returnUrl(): string {
  return `${window.location.origin}${window.location.pathname}#online`;
}

// ---------- runs ----------

export async function currentRun(): Promise<RunView | null> {
  return (await api<{ run: RunView | null }>('GET', '/runs/current')).run;
}

export async function startOnlineRun(classId: string, replace: boolean, hardcore = false): Promise<RunState> {
  const { run } = await api<{ run: RunView }>('POST', '/runs', { classId, replace, ...(hardcore ? { hardcore: true } : {}) });
  return enterRun(run);
}

export interface DailyInfo {
  day: string;
  run: RunView | null;
  result: { classId: string; round: number; crowns: number } | null;
}

/** Today's Daily Run: the one in progress, or how it went. */
export async function dailyInfo(): Promise<DailyInfo> {
  return api<DailyInfo>('GET', '/daily');
}

export async function startDaily(classId: string): Promise<RunState> {
  const { run } = await api<{ run: RunView }>('POST', '/daily', { classId });
  return enterRun(run);
}

/** Starts playing a run the server sent: from here on, act() queues every action for it. */
export function enterRun(view: RunView): RunState {
  if (view.version !== GAME_VERSION) throw new ApiError(426, 'This run belongs to another version of the game');
  online.runId = view.id;
  online.seq = view.seq;
  online.queue = [];
  online.trouble = '';
  return loadRun(view.state);
}

/** Stops sending actions (the run was left, finished or abandoned). */
export function leaveRun(): void {
  online.runId = null;
  online.queue = [];
  if (timer) clearTimeout(timer);
  timer = null;
}

export async function abandonOnlineRun(): Promise<void> {
  const id = online.runId;
  if (!id) return;
  await flush();
  leaveRun();
  await api('POST', `/runs/${id}/abandon`, {});
}

/** Queues an action that was just applied to the run, with the run's fingerprint after it. */
export function record(state: RunState, a: Action): void {
  if (!online.runId) return;
  online.queue.push({ seq: online.seq++, a, h: onlineFingerprint(state) });
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => void flush(), SEND_NOW.has(a.t) ? 0 : BATCH_DELAY_MS);
}

/** Puts the server's copy of the run in place of the browser's, in the same object (the screens hold on to it). */
export function replaceRun(run: RunState, fresh: RunState): void {
  for (const key of Object.keys(run)) delete (run as unknown as Record<string, unknown>)[key];
  Object.assign(run, fresh);
}

/**
 * An action only the server can do (it rolls dice or reveals something): everything queued goes first, then
 * the server does it and sends back its copy of the run, which replaces the browser's, with the action's result.
 */
export async function doOnServer(run: RunState, a: Action): Promise<{ result: unknown; fight?: { left: Build; right: Team }; throne?: ThroneOutcome }> {
  await flush();
  const runId = online.runId;
  if (!runId) throw new ApiError(409, 'Not in an online run');
  if (online.trouble) throw new ApiError(503, 'Can\'t reach the server right now; try again in a moment');
  try {
    const res = await api<{ seq: number; run: RunView; result: unknown; fight?: { left: Build; right: Team }; throne?: ThroneOutcome }>(
      'POST', `/runs/${runId}/do`, { version: GAME_VERSION, seq: online.seq, action: a },
    );
    if (online.runId !== runId) throw new ApiError(409, 'The run was left');
    online.seq = res.seq;
    replaceRun(run, loadRun(res.run.state));
    return { result: res.result, ...(res.fight ? { fight: res.fight } : {}), ...(res.throne ? { throne: res.throne } : {}) };
  } catch (err) {
    if (err instanceof ApiError && err.status === 409 && online.runId === runId) {
      // Out of step (another tab, a lost reply): take the server's copy and carry on from there.
      const current = await currentRun();
      if (current?.id === runId) {
        online.seq = current.seq;
        online.queue = [];
        online.onResync(loadRun(current.state));
      }
    } else if (err instanceof ApiError && err.status === 426) {
      leaveRun();
      online.onFatal(err.message);
    }
    if (!(err instanceof ApiError) || err.status >= 500) throw new ApiError(503, 'Can\'t reach the server right now; try again in a moment');
    throw err;
  }
}

/** Sends everything queued, and waits until the server has it. */
export async function flush(): Promise<void> {
  if (timer) clearTimeout(timer);
  timer = null;
  while (sending) await sending;
  if (!online.runId || online.queue.length === 0) return;
  sending = sendQueue().finally(() => (sending = null));
  await sending;
  if (online.queue.length && online.runId && !online.trouble) await flush();
}

async function sendQueue(): Promise<void> {
  const runId = online.runId!;
  const batch = online.queue.slice(0, 200);
  try {
    const res = await api<{ seq: number; resync?: RunView; why?: string }>('POST', `/runs/${runId}/actions`, { version: GAME_VERSION, actions: batch });
    if (online.runId !== runId) return;
    retryMs = 2000;
    if (online.trouble) {
      online.trouble = '';
      online.onChange();
    }
    if (res.resync) {
      // The server's copy wins. Anything queued after the mismatch is dropped with it.
      online.seq = res.resync.seq;
      online.queue = [];
      online.onResync(loadRun(res.resync.state));
      return;
    }
    online.queue = online.queue.filter((s) => s.seq >= res.seq);
  } catch (err) {
    if (online.runId !== runId) return;
    if (err instanceof ApiError && err.status !== 429 && err.status < 500) {
      // Not something a retry fixes: an old version, or a run that is over.
      online.trouble = '';
      leaveRun();
      online.onChange();
      online.onFatal(err.message);
      return;
    }
    online.trouble = 'Can\'t reach the server; your moves are kept and will be sent';
    online.onChange();
    timer = setTimeout(() => void flush(), retryMs);
    retryMs = Math.min(retryMs * 2, 30_000);
  }
}
