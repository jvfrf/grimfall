/**
 * The game's state on this device: the run in progress (autosaved after every
 * action), the offline Codex of discovered runewords, and a few settings. All of
 * it lives in localStorage; the free offline version keeps nothing anywhere else.
 */
import { loadRun, mergeHints, newRun, saveRun, type Hints, type RunState } from '@grimfall/core';
import { abandonOnlineRun, flush, leaveRun } from './online';

const RUN_KEY = 'grimfall.run';
const CODEX_KEY = 'grimfall.codex';
const HINTS_KEY = 'grimfall.hints';
const SETTINGS_KEY = 'grimfall.settings';
const STATS_KEY = 'grimfall.stats';

export interface Settings {
  fightSpeed: number;
  /** Sound volumes (see audio.ts); missing until changed. */
  audio?: import('../audio').Volumes;
}

/** Lifetime numbers for the title screen. Offline only; nothing here changes a run. */
export interface LifetimeStats {
  runs: number;
  crowns: number;
  bestRound: number;
}

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // Storage can be full or blocked (private windows); the run simply isn't saved.
  }
}

function readJson<T>(key: string, fallback: T): T {
  const raw = read(key);
  if (!raw) return fallback;
  try {
    return { ...fallback, ...(JSON.parse(raw) as T) };
  } catch {
    return fallback;
  }
}

/** Listeners that redraw the screen after a change. */
const listeners = new Set<() => void>();

export const store = {
  run: null as RunState | null,
  /** The run is an online one: the server keeps it, this device saves nothing. */
  onlineRun: false,
  settings: readJson<Settings>(SETTINGS_KEY, { fightSpeed: 1 }),

  subscribe(fn: () => void): void {
    listeners.add(fn);
  },

  /** Saves the run and redraws. Call after every change to the run. An online run is saved by the server instead. */
  changed(): void {
    if (this.run && !this.onlineRun) {
      write(RUN_KEY, saveRun(this.run));
      syncCodex(this.run);
    }
    for (const fn of listeners) fn();
  },

  /** Saves without redrawing (for changes made while drawing, like the merchant's first stock). */
  persist(): void {
    if (this.run && !this.onlineRun) {
      write(RUN_KEY, saveRun(this.run));
      syncCodex(this.run);
    }
  },

  /** A run saved on this device that isn't finished. */
  savedRun(): RunState | null {
    const raw = read(RUN_KEY);
    if (!raw) return null;
    try {
      const run = loadRun(raw);
      return run.phase === 'ended' ? null : run;
    } catch {
      return null;
    }
  },

  /** Plays a run the server sent (see online.ts). */
  enterOnline(run: RunState): void {
    this.run = run;
    this.onlineRun = true;
  },

  startRun(classId: string, seed = Math.floor(Math.random() * 2 ** 31)): RunState {
    this.onlineRun = false;
    this.run = newRun(seed, classId, { codex: codex(), hints: hints() });
    const stats = lifetimeStats();
    write(STATS_KEY, JSON.stringify({ ...stats, runs: stats.runs + 1 }));
    this.changed();
    return this.run;
  },

  resume(): RunState | null {
    this.onlineRun = false;
    this.run = this.savedRun();
    return this.run;
  },

  /** Records the end of a run and clears the save. */
  finishRun(): void {
    const run = this.run;
    if (!run) return;
    if (this.onlineRun) {
      // The server has recorded the end with the last fight; send anything still queued.
      void flush().then(leaveRun);
      return;
    }
    const stats = lifetimeStats();
    write(
      STATS_KEY,
      JSON.stringify({
        runs: stats.runs,
        crowns: stats.crowns + (run.crowns ?? (run.result === 'crowned' ? 1 : 0)),
        bestRound: Math.max(stats.bestRound, run.round),
      }),
    );
    write(RUN_KEY, null);
  },

  abandonRun(): void {
    this.run = null;
    if (this.onlineRun) {
      this.onlineRun = false;
      void abandonOnlineRun().catch(() => undefined);
      return;
    }
    write(RUN_KEY, null);
  },

  /** Leaves the run for the title screen. An online run's queue is sent first; it stays on the server. */
  leaveToTitle(): void {
    if (this.onlineRun) {
      void flush().finally(leaveRun);
      this.run = null;
      this.onlineRun = false;
    }
  },

  saveSettings(): void {
    write(SETTINGS_KEY, JSON.stringify(this.settings));
  },
};

export function codex(): string[] {
  try {
    const list = JSON.parse(read(CODEX_KEY) ?? '[]') as unknown;
    return Array.isArray(list) ? list.filter((x): x is string => typeof x === 'string') : [];
  } catch {
    return [];
  }
}

/** What the device knows about undiscovered runewords (rumors, torn recipes). */
export function hints(): Hints {
  try {
    const raw = JSON.parse(read(HINTS_KEY) ?? '{}') as unknown;
    if (!raw || typeof raw !== 'object') return {};
    return Object.fromEntries(Object.entries(raw).filter(([, v]) => typeof v === 'number')) as Hints;
  } catch {
    return {};
  }
}

/** Runewords found in a run, and hints heard, go into the device's Codex for good. */
function syncCodex(run: RunState): void {
  const known = codex();
  const merged = [...new Set([...known, ...run.codex])];
  if (merged.length !== known.length) write(CODEX_KEY, JSON.stringify(merged));
  const heard = hints();
  const all = mergeHints(heard, run.hints);
  if (JSON.stringify(all) !== JSON.stringify(heard)) write(HINTS_KEY, JSON.stringify(all));
}

export function lifetimeStats(): LifetimeStats {
  return readJson<LifetimeStats>(STATS_KEY, { runs: 0, crowns: 0, bestRound: 0 });
}
