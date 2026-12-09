/**
 * The database: a Postgres pool, plus Grimfall's own tables (the sign-in tables
 * belong to Better Auth, which creates them itself; see auth.ts).
 *
 * Run states are stored as text, byte for byte as saveRun wrote them, so the
 * server's copy reloads exactly (jsonb would reorder keys).
 */
import { mkdirSync } from 'node:fs';
import pg from 'pg';
import { THRONE_MIGRATIONS } from './throne.js';
import { DAILY_MIGRATIONS } from './daily.js';
import { SEASON_MIGRATIONS } from './seasons.js';
import type { Config } from './config.js';

export interface Db {
  pool: pg.Pool;
  close(): Promise<void>;
}

/** Opens the database: the real one when DATABASE_URL is set, otherwise an embedded Postgres for development. */
export async function openDb(config: Config, opts: { embeddedDir?: string; memory?: boolean } = {}): Promise<Db> {
  if (config.databaseUrl) {
    const url = new URL(config.databaseUrl);
    const local = url.hostname === 'localhost' || url.hostname === '127.0.0.1';
    const ssl = local ? undefined : config.databaseCa ? { ca: config.databaseCa } : { rejectUnauthorized: false };
    if (!local && !config.databaseCa) console.warn('DATABASE_CA is not set: the database connection is encrypted but its certificate is not checked');
    url.searchParams.delete('sslmode');
    // A separate DATABASE_PASSWORD wins over one in the string; URL encoding makes any symbol safe.
    if (config.databasePassword) url.password = encodeURIComponent(config.databasePassword);
    const pool = new pg.Pool({ connectionString: url.toString(), ssl, max: 5, idleTimeoutMillis: 30_000, connectionTimeoutMillis: 15_000 });
    return { pool, close: () => pool.end() };
  }
  // Development and tests: Postgres compiled to WebAssembly, behind a local socket.
  const { PGlite } = await import('@electric-sql/pglite');
  const { PGLiteSocketServer } = await import('@electric-sql/pglite-socket');
  const dir = opts.memory ? undefined : (opts.embeddedDir ?? '.pgdata');
  if (dir) mkdirSync(dir, { recursive: true });
  const lite = await PGlite.create(dir);
  const socket = new PGLiteSocketServer({ db: lite, port: 0, host: '127.0.0.1', maxConnections: 4 });
  await socket.start();
  const port = Number(socket.getServerConn().split(':').pop());
  // One connection: the embedded server queues every connection's queries into one stream,
  // so two connections' transactions could interleave. A real Postgres gets a normal pool.
  const pool = new pg.Pool({ host: '127.0.0.1', port, user: 'postgres', database: 'postgres', max: 1 });
  return {
    pool,
    close: async () => {
      await pool.end();
      await socket.stop();
      await lite.close();
    },
  };
}

/**
 * Where DATABASE_URL points, without the password, for error messages:
 * "postgres.abcd @ aws-0-us-east-1.pooler.supabase.com:5432".
 */
export function describeDatabase(databaseUrl?: string): string {
  if (!databaseUrl) return 'the embedded database';
  try {
    const url = new URL(databaseUrl);
    return `${decodeURIComponent(url.username) || '(no user)'} @ ${url.hostname}:${url.port || '5432'}`;
  } catch {
    return 'an address that is not a valid connection string (a # / ? or % in the password breaks it: reset the password to letters and digits)';
  }
}

/** Grimfall's own tables. Each statement is safe to run again. */
const MIGRATIONS = [
  `CREATE TABLE IF NOT EXISTS players (
    user_id text PRIMARY KEY REFERENCES "user"(id) ON DELETE CASCADE,
    owns_online boolean NOT NULL DEFAULT false,
    codex text NOT NULL DEFAULT '[]',
    hints text NOT NULL DEFAULT '{}',
    runs integer NOT NULL DEFAULT 0,
    crowns integer NOT NULL DEFAULT 0,
    best_round integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
  )`,
  `CREATE TABLE IF NOT EXISTS key_codes (
    code text PRIMARY KEY,
    note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    redeemed_by text REFERENCES "user"(id) ON DELETE SET NULL,
    redeemed_at timestamptz
  )`,
  `CREATE TABLE IF NOT EXISTS runs (
    id uuid PRIMARY KEY,
    user_id text NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    game_version text NOT NULL,
    class_id text NOT NULL,
    seed bigint NOT NULL,
    state text NOT NULL,
    seq integer NOT NULL DEFAULT 0,
    status text NOT NULL DEFAULT 'active',
    mismatches integer NOT NULL DEFAULT 0,
    best_round integer NOT NULL DEFAULT 0,
    crowns integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
  )`,
  `CREATE INDEX IF NOT EXISTS runs_user_status ON runs (user_id, status)`,
  // (One run in progress per player and kind: the index is made in daily.ts, which added kinds.)
  // Every action of a run in progress. Deleted when the run ends, to keep the free database small.
  `CREATE TABLE IF NOT EXISTS run_actions (
    run_id uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    seq integer NOT NULL,
    action text NOT NULL,
    at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, seq)
  )`,
  // Online runs' seeds are 128-bit secrets (hex) since 2026-12-09.
  `ALTER TABLE runs ALTER COLUMN seed TYPE text USING seed::text`,
];

export async function migrate(pool: pg.Pool): Promise<void> {
  for (const sql of [...MIGRATIONS, ...THRONE_MIGRATIONS, ...DAILY_MIGRATIONS, ...SEASON_MIGRATIONS]) await pool.query(sql);
}
