/**
 * Keeps the free database awake: Supabase pauses a free project after a week
 * with no activity. Once a day this asks the server to touch the database.
 * Deployed as its own small Cloudflare Worker with a daily Cron Trigger
 * (see wrangler.toml next to it and DEPLOY.md).
 */
export default {
  async scheduled(_event, env) {
    const res = await fetch(`${env.API_ORIGIN}/api/health?db=1`);
    console.log(`keepalive: ${res.status}`);
  },
};
