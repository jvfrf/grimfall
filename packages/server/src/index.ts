/**
 * Starts the Grimfall server: `npm run dev -w @grimfall/server` locally (with an
 * embedded database), `npm start -w @grimfall/server` on Render.
 */
import { serve } from '@hono/node-server';
import { GAME_VERSION } from '@grimfall/core';
import { createApp } from './app.js';
import { makeAuth, migrateAuth } from './auth.js';
import { readConfig } from './config.js';
import { migrate, openDb } from './db.js';

const config = readConfig();
const db = await openDb(config);
await migrateAuth(config, db.pool);
await migrate(db.pool);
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
