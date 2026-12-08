/**
 * Makes key codes: `npm run keys:mint -w @grimfall/server -- 25 "itch.io batch 1"`.
 * Uses DATABASE_URL (the live database) when set, else the local embedded one.
 * Paste the printed codes into itch.io's key list, or hand them out directly.
 */
import { migrateAuth } from './auth.js';
import { readConfig } from './config.js';
import { migrate, openDb } from './db.js';
import { mintKeys } from './keys.js';

const count = Number(process.argv[2] ?? 1);
const note = process.argv[3];
if (!Number.isInteger(count) || count < 1 || count > 1000) {
  console.error('Usage: npm run keys:mint -w @grimfall/server -- <how many, 1 to 1000> [note]');
  process.exit(1);
}
const config = readConfig();
const db = await openDb(config);
await migrateAuth(config, db.pool);
await migrate(db.pool);
for (const code of await mintKeys(db.pool, count, note)) console.log(code);
await db.close();
