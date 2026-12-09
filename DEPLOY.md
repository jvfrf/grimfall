# Putting Grimfall online, for free

The online game runs on four free services. Nothing here costs money; the only
cost is the card fee itch.io's payment processor takes on each sale.

| Piece | Service | What it does |
| --- | --- | --- |
| Game files | Cloudflare Pages | Serves the game, and passes `/api/*` to the server (`packages/client/functions/api`) |
| Server | Render, free web service | Accounts, key codes, server-checked runs (`packages/server`) |
| Database | Supabase, free | Postgres: accounts, runs, Codex |
| Sales | itch.io, revenue share 0% | Sells the online game and hands each buyer a key code |

The price of free: when nobody has played for 15 minutes the server sleeps, and
the next player waits about a minute while it wakes. The game says so on
screen. The free database pauses after a week with no activity; a small daily
Cloudflare job (step 5) prevents that.

Steps 1 to 5 get the online game running. Step 6 (Google, Discord, email) and
step 7 (itch.io) can come later.

**Grimfall's own setup (live since 2026-12-08):**

| Piece | Where |
| --- | --- |
| The game | https://grimfall-cd9.pages.dev (Cloudflare Pages project `grimfall`) |
| Server | https://grimfall-server.onrender.com (Render service `grimfall-server`, Oregon) |
| Database | Supabase project `grimfall` (organization "Grimfall", us-west-2) |
| Code | github.com/jvfrf/grimfall, branch `main`: a push redeploys both the game and the server |
| Keepalive | Cloudflare Worker `grimfall-keepalive`, daily at 09:17 UTC (made in the dashboard, same code as `deploy/keepalive/worker.js` with the address written in) |
| Sales | https://mealzonwheelz.itch.io/grimfall (itch.io project 5557368): paid, $4.99 minimum, external keys of type Other, plus an external link "Play Grimfall" (itch.io only shows Buy Now when there is something to download) |
| Press kit | https://grimfall-cd9.pages.dev/press/ : `cover.png` (630x500), `banner.png`, `1-boss-fight.png` to `5-skills.png`; the files live in `packages/client/web-public/press/` |

**Passwords:** a browser will not copy out of a password box (the kind that
shows dots), so Ctrl+C there silently copies nothing. Make the password up in a
plain text box first (Render's value box is one), copy it from there, and paste
it into Supabase.

## Before you start

- A GitHub account (free). Render deploys from a Git repository, so the project
  needs to be in one, private is fine.
- About an hour.

## 1. Put the project on GitHub

1. Create a new **private** repository on github.com, called `grimfall`.
2. In the project folder, run:
   ```
   git init
   git add .
   git commit -m "Grimfall"
   git branch -M main
   git remote add origin https://github.com/YOUR-NAME/grimfall.git
   git push -u origin main
   ```
   `.gitignore` already leaves out `node_modules`, builds, renders and the local
   database.

## 2. Create the database (Supabase)

1. Sign up at supabase.com and create a **New project** on the Free plan. Pick
   the region closest to your players and choose a strong database password
   (keep it somewhere safe).
2. When it is ready, open **Connect** at the top of the project page and copy
   the **Session pooler** connection string. It looks like
   `postgresql://postgres.abcd:[YOUR-PASSWORD]@aws-0-us-east-1.pooler.supabase.com:5432/postgres`.
   Put your password in place of `[YOUR-PASSWORD]`. This is `DATABASE_URL`.
   (The pooler is the one Render can reach; the direct address needs IPv6.)
3. Optional but recommended: in **Project Settings > Database > SSL
   Configuration**, download the certificate. Its text is `DATABASE_CA`, and lets
   the server check it really is talking to Supabase.

The server creates all its tables itself the first time it starts.

## 3. Start the server (Render)

1. Sign up at render.com with your GitHub account.
2. Choose **New > Blueprint**, pick the `grimfall` repository. Render reads
   `render.yaml` and proposes one free web service, `grimfall-server`.
3. Fill in the values it asks for:
   - `DATABASE_URL`: from step 2. You can leave `[YOUR-PASSWORD]` out (delete
     it with the colon before it) and put the password in `DATABASE_PASSWORD`
     instead, which also copes with any symbols in it.
   - `DATABASE_CA`: the certificate text from step 2 (or leave empty).
   - `PUBLIC_URL`: the game's address. You get it in step 4; put
     `https://grimfall.pages.dev` for now and correct it after.
   - Leave the Google, Discord, Resend and BUY_URL values empty for now.
   - `BETTER_AUTH_SECRET` and `PROXY_SECRET` are made by Render itself.
4. Create it. The first build takes a few minutes. When it is live, open
   `https://grimfall-server.onrender.com/api/health` (your service's address):
   it should say `{"ok":true,...}`.

## 4. Put the game online (Cloudflare Pages)

1. Sign up at cloudflare.com (free).
2. **Workers & Pages > Create > Pages > Connect to Git**, pick the `grimfall`
   repository, then set:
   - Production branch: `main`
   - Root directory (under Advanced): `packages/client`. This is where the
     proxy lives (`functions/api`), so Cloudflare must start here.
   - Build command: `cd ../.. && npm ci && npm run build:web`
   - Build output directory: `dist-web`
3. Under **Settings > Variables and secrets** add, for Production:
   - `API_ORIGIN`: the Render address, like `https://grimfall-server.onrender.com`
   - `PROXY_SECRET`: copy it from Render (the service's **Environment** page,
     where Render made it) and choose **Encrypt**
   - `NODE_VERSION`: `22`

   Then **Deployments > Retry deployment**, so the build picks them up.
4. Your game is at `https://grimfall.pages.dev` (or the name Cloudflare gave
   it). If the name differs, update `PUBLIC_URL` on Render to match.

Check: open the game, choose **Play online**, then **Play as a guest**. The
first time it can take a minute while the server wakes.

## 5. Keep the database awake

Supabase pauses a free project after a week with no activity. This small
Cloudflare Worker touches it once a day.

1. Edit `deploy/keepalive/wrangler.toml`: set `API_ORIGIN` to your Render
   address.
2. From the project folder run `npx wrangler login`, then
   `npx wrangler deploy --config deploy/keepalive/wrangler.toml`.

## 6. More ways to sign in (optional)

Guest and email-and-password sign-in work without any of this.

**Google.** At console.cloud.google.com create a project, then **APIs &
Services > Credentials > Create credentials > OAuth client ID**, type **Web
application**. Authorized redirect URI:
`https://grimfall.pages.dev/api/auth/callback/google` (your address). Put the
client ID and secret into `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` on
Render.

**Discord.** At discord.com/developers/applications create an application, open
**OAuth2**, add the redirect `https://grimfall.pages.dev/api/auth/callback/discord`,
and copy the client ID and secret into `DISCORD_CLIENT_ID` and
`DISCORD_CLIENT_SECRET`.

**Email links and password resets.** These need Resend (free: 100 emails a
day) and a domain of your own to send from, which Resend must verify. A domain
is the one thing in this guide that costs money, so it is fine to skip: players
can still sign in with a password, Google or Discord. If you add it, set
`RESEND_API_KEY` and `EMAIL_FROM` (like `Grimfall <play@yourdomain.com>`).
With them set, the sign-in screen shows "Forgot your password?", which emails a
link back to the game to choose a new password.

**A player locked out without email.** Until email is set up, make them a
one-hour reset link in Supabase's SQL Editor (put in their email and a long
random token of your own):

```sql
insert into verification (id, identifier, value, "expiresAt", "createdAt", "updatedAt")
select gen_random_uuid()::text, 'reset-password:' || 'PUT-A-LONG-RANDOM-TOKEN-HERE', id,
       now() + interval '1 hour', now(), now()
from "user" where email = 'player@example.com';
```

Send them `https://<your site>/?reset=1&token=PUT-A-LONG-RANDOM-TOKEN-HERE`:
the game asks for a new password, and the link works once. Signed-in players
can change their password on the online screen ("Change my password").

After changing values on Render, it restarts the server by itself.

## 7. Sell it on itch.io

1. Create a project on itch.io for the online game (kind: downloadable or
   "other"), price $14.99, and in **Edit account > Payout settings** choose
   **Collected by itch.io** so itch.io handles sales tax and VAT. Set the
   revenue share to 0% if you wish.
2. Make key codes against the live database. On your computer, in the project
   folder, with the connection string from step 2 (PowerShell on Windows):
   ```
   $env:DATABASE_URL="postgresql://..."
   npm run keys:mint -- 500 "itch.io batch 1"
   Remove-Item Env:DATABASE_URL
   ```
   It prints 500 codes like `GRIM-ABCD-EFGH-JKMN`.

   Without setting anything up on your computer, Supabase's **SQL Editor** can
   make them too (this one makes 500 in the same alphabet):
   ```
   insert into key_codes (code, note)
   select 'GRIM-' || string_agg(substr('ABCDEFGHJKMNPQRTUVWXY346789', 1 + floor(random() * 27)::int, 1), '')
     filter (where i <= 4) || '-' ||
     string_agg(substr('ABCDEFGHJKMNPQRTUVWXY346789', 1 + floor(random() * 27)::int, 1), '')
     filter (where i between 5 and 8) || '-' ||
     string_agg(substr('ABCDEFGHJKMNPQRTUVWXY346789', 1 + floor(random() * 27)::int, 1), '')
     filter (where i > 8), 'itch.io batch 1'
   from generate_series(1, 500) n, generate_series(1, 12) i
   group by n
   on conflict do nothing
   returning code;
   ```
   Then **Export > Copy as CSV** under the results.
3. On the itch.io project: **Distribute > External keys > Add keys**, type
   **Other**, paste the codes. Each buyer can claim one from their purchase
   page. Add a line to the page: "Claim your key, then open Grimfall, choose
   Play online and enter it."
4. Put the itch.io page's address into `BUY_URL` on Render, so the game links to
   it.

Each batch carries a note in `key_codes.note` (`itch.io batch 1`: 500 codes added to itch.io 2026-12-08; `hand-out batch 1`: 20 for giving away). To see how many of a batch are used: `select note, count(*), count(redeemed_by) from key_codes group by note;`

Mint more codes the same way before they run out. Codes for press and
streamers are made the same way; give them out directly.

## The admin page

The online screen shows an **Admin** link to accounts listed in `ADMIN_USER_IDS`
on Render (comma-separated account ids), or marked admin in the database:
in Supabase's SQL Editor,
`update players set admin = true where user_id = (select id from "user" where email = 'you@example.com');`
(the account must have opened the online screen once). Your account id is at
the bottom of the Grimfall Online screen. Ids are used rather than emails because nobody can
claim someone else's id by signing up with their address. The page shows
players, owners, runs, key codes left per batch, runs the server had to
correct, and has moderation tools: rename a player, give Ash (for testing), retire a King, start the
next season early.

## Terms, privacy and players' data

`packages/client/web-public/legal/` holds the Terms of Use and Privacy Policy,
served at `/legal/terms.html` and `/legal/privacy.html` and linked from the
online screen. They are plain-language first drafts, not legal advice: have
them checked before relying on them, and update them (and their date) if the
hosting, sign-in methods or email service change. Players can download their
data and delete their account from the online screen.

## Running it on your own computer

```
npm run dev:server   # the server, with its own database in packages/server/.pgdata
npm run dev          # the game, at http://localhost:5173 (it finds the server by itself)
npm run keys:mint -- 3 "testing"   # key codes for the local database (stop dev:server first)
```

The local database is a single file folder, used by one program at a time: stop
`dev:server` before minting codes, then start it again.

## Changing the game later

Push to GitHub: Render and Cloudflare rebuild by themselves. Each build records
its game version; players on an old page are told to reload, and online runs
started on an older version can't be continued after rules change (the server
says so rather than checking them with the wrong rules).
