import { resolve } from 'node:path';
import { defineConfig } from 'vite';

// `vite build` makes both pages; `vite build --mode playtest` makes only the game, with every
// script, style and font folded in, so scripts/single-file.mjs can turn it into one HTML file
// to share with playtesters. `vite build --mode share` (npm run build:share) makes only the game too,
// but with its pictures as files of their own beside the page (dist-share/): small enough to publish
// and to open outside the organization.
const IMAGE_CHUNKS = 8;
/** Which picture file an image goes in: a steady hash of its path. */
function imageChunk(id: string): number {
  let h = 0;
  for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return h % IMAGE_CHUNKS;
}

export default defineConfig(({ mode }) => {
  const share = mode === 'share';
  const playtest = mode === 'playtest' || share;
  // `vite build --mode web` (npm run build:web): the game for Cloudflare Pages, with the online game
  // switched on and its pictures as ordinary files. functions/api is the proxy to the server.
  const web = mode === 'web';
  return {
    base: playtest ? './' : '/',
    define: {
      __BUILD__: JSON.stringify(playtest ? `Playtest build ${new Date().toISOString().slice(0, 10)}` : web ? `Build ${new Date().toISOString().slice(0, 10)}` : 'Development build'),
      __ONLINE__: JSON.stringify(!playtest),
    },
    // Only the web build ships extra files: the press kit (itch.io cover and screenshots), the terms and privacy pages (legal/) and Cloudflare's _headers.
    publicDir: web ? 'web-public' : false,
    build: {
      target: 'es2022',
      outDir: share ? 'dist-share' : playtest ? 'dist-playtest' : web ? 'dist-web' : 'dist',
      assetsInlineLimit: playtest ? 100_000_000 : 4096,
      cssCodeSplit: !playtest || share,
      chunkSizeWarningLimit: playtest ? 2000 : 500,
      // Two pages: the game (index.html) and the dev fight viewer (viewer.html).
      rolldownOptions: {
        input: playtest || web
          ? { game: resolve(import.meta.dirname, 'index.html') }
          : {
              game: resolve(import.meta.dirname, 'index.html'),
              viewer: resolve(import.meta.dirname, 'viewer.html'),
            },
        // The shared build keeps its pictures embedded but spread over IMAGE_CHUNKS script files (a page
        // holding hundreds of embedded pictures can't be opened outside the organization), so it is a
        // dozen files to publish.
        output: share
          ? {
              entryFileNames: 'game.js',
              chunkFileNames: '[name].js',
              assetFileNames: '[name][extname]',
              advancedChunks: {
                groups: [{ name: (id: string) => (/\.(png|jpe?g|webp)(\?.*)?$/.test(id) ? `pictures${imageChunk(id)}` : null) }],
              },
            }
          : playtest
            ? { codeSplitting: false }
            : {},
      },
    },
    server: {
      port: 5173,
      // The online game's API: the local server (npm run dev:server) on port 8787.
      proxy: { '/api': { target: 'http://localhost:8787', changeOrigin: false } },
      // The client reads the shared core and the /data folder from the repo root.
      fs: { allow: ['../..'] },
    },
  };
});
