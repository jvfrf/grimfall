// Bundles the server and the shared core (with its data files) into dist/index.js.
// Libraries from npm stay outside the bundle and are installed on Render by npm ci.
import { build } from 'esbuild';
import { readFileSync } from 'node:fs';

const pkg = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8'));
const external = Object.keys(pkg.dependencies ?? {}).filter((d) => d !== '@grimfall/core');
for (const entry of ['index', 'mint-keys']) {
  await build({
    entryPoints: [`src/${entry}.ts`],
    outfile: `dist/${entry}.js`,
    bundle: true,
    platform: 'node',
    target: 'node22',
    format: 'esm',
    external: [...external, '@electric-sql/*'],
    sourcemap: true,
    logLevel: 'warning',
  });
}
console.log('Built dist/index.js and dist/mint-keys.js');
