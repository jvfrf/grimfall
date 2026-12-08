/**
 * Cloudflare Pages Function: passes every /api/* request through to the game
 * server on Render, so the API lives on the game's own address. Sign-in
 * cookies are then ordinary first-party cookies.
 *
 * Settings (Cloudflare Pages > Settings > Variables and secrets):
 *   API_ORIGIN    the Render address, like https://grimfall-server.onrender.com
 *   PROXY_SECRET  the same random text as the server's PROXY_SECRET
 *
 * Only /api/* runs this; the game's files are served for free without it.
 */
export async function onRequest({ request, env }) {
  if (!env.API_ORIGIN || !env.PROXY_SECRET) return new Response('The proxy is not set up yet', { status: 503 });
  const url = new URL(request.url);
  const target = new URL(url.pathname + url.search, env.API_ORIGIN);
  const headers = new Headers(request.headers);
  headers.delete('host');
  headers.set('x-proxy-secret', env.PROXY_SECRET);
  // The player's real address, for the server's sign-in rate limits.
  headers.set('x-client-ip', request.headers.get('cf-connecting-ip') ?? '');
  const hasBody = request.method !== 'GET' && request.method !== 'HEAD';
  const res = await fetch(target, {
    method: request.method,
    headers,
    body: hasBody ? request.body : undefined,
    // Sign-in with Google or Discord answers with redirects: hand them to the browser as they are.
    redirect: 'manual',
  });
  return new Response(res.body, res);
}
