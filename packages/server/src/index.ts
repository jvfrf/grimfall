/**
 * Starts the Grimfall server: `npm run dev -w @grimfall/server` locally (with an
 * embedded database), `npm start -w @grimfall/server` on Render.
 */
import { serve } from '@hono/node-server';
import { GAME_VERSION } from '@grimfall/core';
import { createApp } from './app.js';
import { makeAuth, migrateAuth } from './auth.js';
import { readConfig } from './config.js';
import { describeDatabase, migrate, openDb } from './db.js';

const config = readConfig();
const db = await openDb(config);
try {
  await migrateAuth(config, db.pool);
  await migrate(db.pool);
} catch (err) {
  const where = describeDatabase(config.databaseUrl);
  console.error(`\nCan't use the database (${where}): ${err instanceof Error ? err.message : String(err)}`);
  if (config.databaseUrl && !/pooler\.supabase\.com$/.test(new URL(config.databaseUrl).hostname)) {
    console.error('DATABASE_URL should be Supabase\'s Session pooler string: its host ends in pooler.supabase.com (see DEPLOY.md, step 2).');
  }
  process.exit(1);
}
const app = createApp(config, db.pool, makeAuth(config, db.pool));

const server = serve({ fetch: app.fetch, port: config.port, hostname: '0.0.0.0' }, (info) => {
  console.log(`Grimfall server ${GAME_VERSION} on port ${info.port} (${config.databaseUrl ? 'Postgres' : 'embedded database in .pgdata'})`);
});

for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.on(signal, () => {
    server.close();
    void db.close().finally(() => process.exit(0));
  });
}
