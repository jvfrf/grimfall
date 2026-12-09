/**
 * Settings, read once from environment variables. Every one is optional for
 * local development; DEPLOY.md lists what the free hosts need.
 */
export interface Config {
  /** Postgres connection string. Unset: an embedded Postgres (PGlite) in .pgdata, for local development. */
  databaseUrl?: string;
  /** The database password, kept apart from DATABASE_URL so it can be pasted on its own (any characters). */
  databasePassword?: string;
  /** Supabase's certificate (PEM), so the server can check who it is talking to. */
  databaseCa?: string;
  port: number;
  /** Where players open the game: the Cloudflare Pages address. Sign-in links and callbacks point here. */
  publicUrl: string;
  /** Signs session cookies. Long and random in production. */
  secret: string;
  /** If set, every request must carry it in x-proxy-secret: only our Cloudflare proxy knows it. */
  proxySecret?: string;
  google?: { clientId: string; clientSecret: string };
  discord?: { clientId: string; clientSecret: string };
  /** Resend, for magic-link and password-reset emails. Needs a verified sending domain. */
  email?: { apiKey: string; from: string };
  /** Where to buy the online game (the itch.io page). */
  buyUrl?: string;
  production: boolean;
  /** Limits on sign-in attempts per address (RATE_LIMIT=on|off; on by default in production). */
  rateLimit: boolean;
  /** Account ids allowed on the admin page (ADMIN_USER_IDS, comma-separated; ids are unguessable, unlike emails). */
  admins: string[];
}

const DEV_SECRET = 'grimfall-local-development-secret-not-for-production';

export function readConfig(env: NodeJS.ProcessEnv = process.env): Config {
  const production = env.NODE_ENV === 'production';
  const secret = env.BETTER_AUTH_SECRET ?? (production ? '' : DEV_SECRET);
  if (production && secret.length < 32) throw new Error('BETTER_AUTH_SECRET must be set to at least 32 random characters');
  const pair = (id?: string, key?: string) => (id && key ? { clientId: id, clientSecret: key } : undefined);
  const google = pair(env.GOOGLE_CLIENT_ID, env.GOOGLE_CLIENT_SECRET);
  const discord = pair(env.DISCORD_CLIENT_ID, env.DISCORD_CLIENT_SECRET);
  const email = env.RESEND_API_KEY && env.EMAIL_FROM ? { apiKey: env.RESEND_API_KEY, from: env.EMAIL_FROM } : undefined;
  return {
    ...(env.DATABASE_URL ? { databaseUrl: env.DATABASE_URL } : {}),
    ...(env.DATABASE_PASSWORD ? { databasePassword: env.DATABASE_PASSWORD } : {}),
    ...(env.DATABASE_CA ? { databaseCa: env.DATABASE_CA } : {}),
    port: Number(env.PORT ?? 8787),
    publicUrl: (env.PUBLIC_URL ?? 'http://localhost:5173').replace(/\/$/, ''),
    secret,
    ...(env.PROXY_SECRET ? { proxySecret: env.PROXY_SECRET } : {}),
    ...(google ? { google } : {}),
    ...(discord ? { discord } : {}),
    ...(email ? { email } : {}),
    ...(env.BUY_URL ? { buyUrl: env.BUY_URL } : {}),
    production,
    // On in production, where the proxy passes each player's address. Locally every call shares one address.
    rateLimit: env.RATE_LIMIT ? env.RATE_LIMIT !== 'off' : production,
    admins: (env.ADMIN_USER_IDS ?? '').split(',').map((s) => s.trim()).filter(Boolean),
  };
}
