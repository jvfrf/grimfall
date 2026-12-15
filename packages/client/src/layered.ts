/**
 * Layered heroes, D2-style: a hero is stacked from pieces (head, helm, torso, arms, hands, legs, feet, belt,
 * main hand, off hand), each drawn from the same 3D animation with a depth image (tools/sprites/pack_pieces.mjs).
 * Instead of D2's draw-order table per direction and frame, each pixel takes its colour from the piece nearest the
 * camera there, and its coverage from all the pieces together; the soft outer edge is then darkened by that
 * coverage and matched to the shared palette, as tools/sprites/pack.mjs does for a whole figure.
 * A hero's sheet is stacked once per set of pieces and kept.
 */
import { Rectangle, Texture } from 'pixi.js';
import type { SpriteSheet } from './sprites';
import { heroLook, type HeroLook } from './looks';

interface PoseIndex {
  cell: number;
  anchor: [number, number];
  top: number;
  fps: Record<string, number>;
  impact?: number;
  rows: Record<string, { row: number; frames: number }>;
  pieces: string[];
}

const indexes = import.meta.glob<PoseIndex>('./pieces/*/index.json', { eager: true, import: 'default' });
const urls = import.meta.glob<string>('./pieces/*/*.png', { eager: true, query: '?url', import: 'default' });
const paletteList = (Object.values(import.meta.glob<number[][]>('./pieces/palette.json', { eager: true, import: 'default' }))[0] ?? []) as number[][];

const POSES = new Map<string, PoseIndex>(Object.entries(indexes).map(([path, idx]) => [path.split('/')[2]!, idx]));

const ALPHA_CUT = 0.4;
const DITHER = 10;
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16 - 0.5);

/** Whether a pose (`reaver_1h`, `reaver_1h_camp`) has a packed piece. */
function has(pose: string, piece: string): boolean {
  return !!POSES.get(pose)?.pieces.includes(piece);
}

/** The pieces for a hero in what they wear (and their skin: the same pieces in the skin's look, when it has
 * them), or undefined when the class has no layered art yet. */
export function layeredLook(
  classId: string,
  items: Parameters<typeof heroLook>[1],
  variant: boolean | 'camp' | 'portrait' = false,
  skin?: string,
): (HeroLook & { key: string }) | undefined {
  const suffix = variant === true || variant === 'camp' ? '_camp' : variant === 'portrait' ? '_portrait' : '';
  const look = heroLook(classId, items, (pose, piece) => has(`${classId}_${pose}${suffix}`, piece));
  if (!look) return undefined;
  const base = `${classId}_${look.pose}${suffix}`;
  // the skin's own pieces when it has this pose. A skin can leave a piece out on purpose (the Cinder Prophet's
  // hood takes the place of the circlet), and portraits leave out pieces that don't reach the bust, so a pose
  // draws the pieces it has.
  const skinned = skin ? `${skin}_${base}` : undefined;
  const pose = skinned && POSES.has(skinned) ? skinned : base;
  look.pieces = look.pieces.filter((p) => has(pose, p));
  return { ...look, pose, key: `${pose}:${look.pieces.join(',')}` };
}

/** Whether a skin has layered pieces for a class (so its whole sheets aren't needed). */
export function skinIsLayered(skin: string): boolean {
  for (const pose of POSES.keys()) if (pose.startsWith(`${skin}_`)) return true;
  return false;
}

const nearestCache = new Map<number, number>();
function nearest(r: number, g: number, b: number): number {
  const key = ((r >> 1) << 14) | ((g >> 1) << 7) | (b >> 1);
  const hit = nearestCache.get(key);
  if (hit !== undefined) return hit;
  let best = 1;
  let bestD = Infinity;
  for (let i = 1; i < paletteList.length; i++) {
    const p = paletteList[i]!;
    const d = 2 * (p[0]! - r) ** 2 + 4 * (p[1]! - g) ** 2 + 3 * (p[2]! - b) ** 2;
    if (d < bestD) {
      bestD = d;
      best = i;
    }
  }
  nearestCache.set(key, best);
  return best;
}

async function pixels(url: string): Promise<ImageData> {
  const blob = await (await fetch(url)).blob();
  const bmp = await createImageBitmap(blob, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  const canvas = document.createElement('canvas');
  canvas.width = bmp.width;
  canvas.height = bmp.height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(bmp, 0, 0);
  bmp.close();
  return ctx.getImageData(0, 0, canvas.width, canvas.height);
}

/** Stacks the pieces into one sheet image (see the top of this file). `soft` (portraits): full colour, with the
 * stacked coverage as a soft alpha, instead of the cut and palette-matched edge of the sprites. */
export async function stackPieces(pose: string, pieces: string[], soft = false): Promise<HTMLCanvasElement> {
  const layers = await Promise.all(
    pieces.map(async (p) => {
      const c = urls[`./pieces/${pose}/${p}.png`];
      const d = urls[`./pieces/${pose}/${p}_d.png`];
      if (!c || !d) throw new Error(`missing piece ${pose}/${p}`);
      const [col, dep] = await Promise.all([pixels(c), pixels(d)]);
      return { col: col.data, dep: dep.data, w: col.width, h: col.height };
    }),
  );
  const { w, h } = layers[0]!;
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d')!;
  const out = ctx.createImageData(w, h);
  const o = out.data;
  const n = layers.length;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      let clear = 1;
      let win = -1;
      let winZ = Infinity;
      let best = -1;
      let bestA = 0;
      for (let k = 0; k < n; k++) {
        const L = layers[k]!;
        const a = L.col[i + 3]!;
        if (!a) continue;
        clear *= 1 - a / 255;
        if (a > bestA) {
          bestA = a;
          best = k;
        }
        if (L.dep[i + 3]) {
          const z = (L.dep[i]! << 8) | L.dep[i + 1]!;
          if (z < winZ) {
            winZ = z;
            win = k;
          }
        }
      }
      const cover = 1 - clear;
      if (soft) {
        if (best < 0) continue;
        const src = layers[win >= 0 ? win : best]!.col;
        o[i] = src[i]!;
        o[i + 1] = src[i + 1]!;
        o[i + 2] = src[i + 2]!;
        o[i + 3] = Math.round(cover * 255);
        continue;
      }
      if (cover < ALPHA_CUT) continue;
      const src = layers[win >= 0 ? win : best]!.col;
      let r = src[i]!;
      let g = src[i + 1]!;
      let b = src[i + 2]!;
      const s = Math.min(1, cover * 1.05);
      if (s < 1) {
        // the soft outer edge, darkened by coverage and matched back to the palette (as pack.mjs)
        const t = BAYER[(y & 3) * 4 + (x & 3)]! * DITHER;
        const c = (v: number) => Math.max(0, Math.min(255, Math.round(v * s + t)));
        const p = paletteList[nearest(c(r), c(g), c(b))];
        if (p) [r, g, b] = [p[0]!, p[1]!, p[2]!];
      }
      o[i] = r;
      o[i + 1] = g;
      o[i + 2] = b;
      o[i + 3] = 255;
    }
  }
  ctx.putImageData(out, 0, 0);
  return canvas;
}

const sheets = new Map<string, SpriteSheet>();
const pending = new Map<string, Promise<SpriteSheet | undefined>>();

/** The stacked sheet for a look, if it has been built. */
export function layeredSheet(key: string): SpriteSheet | undefined {
  return sheets.get(key);
}

/** Builds (once) the stacked sheet for a look. */
export function buildLayered(look: { pose: string; pieces: string[]; key: string }): Promise<SpriteSheet | undefined> {
  let p = pending.get(look.key);
  if (!p) {
    p = (async () => {
      const idx = POSES.get(look.pose);
      if (!idx) return undefined;
      try {
        const canvas = await stackPieces(look.pose, look.pieces);
        const texture = Texture.from(canvas);
        texture.source.scaleMode = 'nearest';
        const frames = new Map<string, Texture[]>();
        for (const [key, { row, frames: count }] of Object.entries(idx.rows)) {
          frames.set(key, Array.from({ length: count }, (_, i) => new Texture({ source: texture.source, frame: new Rectangle(i * idx.cell, row * idx.cell, idx.cell, idx.cell) })));
        }
        const sheet: SpriteSheet = { cell: idx.cell, anchor: { x: idx.anchor[0] / idx.cell, y: idx.anchor[1] / idx.cell }, top: idx.top, fps: idx.fps, impact: idx.impact ?? 0, frames };
        sheets.set(look.key, sheet);
        return sheet;
      } catch (err) {
        console.warn('Layered hero failed to stack', look.key, err);
        return undefined;
      }
    })();
    pending.set(look.key, p);
  }
  return p;
}

const campUrls = new Map<string, Promise<{ url: string; index: PoseIndex } | undefined>>();
const campReady = new Map<string, { url: string; index: PoseIndex }>();

/** A stacked camp figure as an image URL and its layout, for the camp's plain-HTML sprite. */
export function layeredCampArt(look: { pose: string; pieces: string[]; key: string }): Promise<{ url: string; index: PoseIndex } | undefined> {
  let p = campUrls.get(look.key);
  if (!p) {
    p = (async () => {
      const index = POSES.get(look.pose);
      if (!index) return undefined;
      try {
        const canvas = await stackPieces(look.pose, look.pieces);
        const blob = await new Promise<Blob | null>((res) => canvas.toBlob(res));
        if (!blob) return undefined;
        const art = { url: URL.createObjectURL(blob), index };
        campReady.set(look.key, art);
        return art;
      } catch (err) {
        console.warn('Layered camp figure failed to stack', look.key, err);
        return undefined;
      }
    })();
    campUrls.set(look.key, p);
  }
  return p;
}

/** A stacked camp figure that is already built (for drawing the camp without waiting). */
export function layeredCampReady(key: string): { url: string; index: PoseIndex } | undefined {
  return campReady.get(key);
}

const portraitUrls = new Map<string, Promise<string | undefined>>();
const portraitReady = new Map<string, string>();

/** A stacked portrait (head and shoulders, art/blender/pieces.py --portrait) as an image URL. */
export function layeredPortrait(look: { pose: string; pieces: string[]; key: string }): Promise<string | undefined> {
  let p = portraitUrls.get(look.key);
  if (!p) {
    p = (async () => {
      if (!POSES.get(look.pose) || !look.pieces.length) return undefined;
      try {
        const canvas = await stackPieces(look.pose, look.pieces, true);
        const blob = await new Promise<Blob | null>((res) => canvas.toBlob(res));
        if (!blob) return undefined;
        const url = URL.createObjectURL(blob);
        portraitReady.set(look.key, url);
        return url;
      } catch (err) {
        console.warn('Layered portrait failed to stack', look.key, err);
        return undefined;
      }
    })();
    portraitUrls.set(look.key, p);
  }
  return p;
}

/** A stacked portrait that is already built. */
export function layeredPortraitReady(key: string): string | undefined {
  return portraitReady.get(key);
}
