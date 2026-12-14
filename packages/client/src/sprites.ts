/**
 * Pre-rendered sprite sheets (from art/, packed by tools/sprites/pack.mjs). Each sheet is a grid:
 * one row per facing and animation, one cell per frame, all cells the same size, with the
 * figure's feet at `anchor`. Facings: ur (facing screen up-right, the player's side),
 * dl (facing down-left, the opponent's side), front (menus).
 */
import { Assets, Rectangle, Texture } from 'pixi.js';

export type Facing = 'ur' | 'dl' | 'front';

interface SheetJson {
  type?: 'backdrop';
  cell: number;
  anchor: [number, number];
  /** How far above the feet the idle figure reaches, in px. */
  top: number;
  fps: Record<string, number>;
  impact?: number;
  rows: Record<string, { row: number; frames: number }>;
}

export interface SpriteSheet {
  cell: number;
  /** Feet position as a fraction of the cell. */
  anchor: { x: number; y: number };
  /** Height of the idle figure above its feet, in px. */
  top: number;
  fps: Record<string, number>;
  /** The attack frame where the blow lands. */
  impact: number;
  /** Frames by `${facing}:${anim}`. */
  frames: Map<string, Texture[]>;
}

const jsons = import.meta.glob<SheetJson>('./sprites/*.json', { eager: true, import: 'default' });
/** Classes drawn from layered pieces (src/pieces/<class>_<pose>/): their whole sheets aren't loaded. */
const LAYERED = new Set(Object.keys(import.meta.glob('./pieces/*/index.json')).map((p) => p.split('/')[2]!.split('_')[0]!));
const pngs = import.meta.glob<string>('./sprites/*.png', { eager: true, query: '?url', import: 'default' });

export interface Art {
  /** Sprite sheets by name: `<class>_<tier>` (reaver_light) or a monster id (plague_rat). */
  sheets: Map<string, SpriteSheet>;
  /** Arena backdrops by stage (outer, depths, throne) or by zone id, for a zone with its own. */
  backdrops: Map<string, Texture>;
}

let loading: Promise<Art> | null = null;
/** How far the arena art has loaded: sheets done and in all. */
const progress = { done: 0, total: 0 };

/** How much of the arena art has loaded, from 0 to 1 (1 before loading starts counts as not started: 0). */
export function spriteProgress(): number {
  return progress.total ? progress.done / progress.total : 0;
}

/** Loads every sheet and backdrop once, several at a time (one after another took most of a minute online). */
export function loadSprites(): Promise<Art> {
  loading ??= (async () => {
    const sheets = new Map<string, SpriteSheet>();
    const backdrops = new Map<string, Texture>();
    const todo = Object.entries(jsons)
      .map(([path, json]) => [path.replace(/^.*\//, '').replace(/\.json$/, ''), json] as const)
      // the camp is plain HTML; skins load when worn; layered classes are stacked from pieces when a fighter needs them
      .filter(([name]) => !isCampArt(name) && !name.startsWith('skin_') && !LAYERED.has(name.split('_')[0]!));
    // Backdrops first: the arena can show its floor while the figures arrive.
    todo.sort(([, a], [, b]) => Number(b.type === 'backdrop') - Number(a.type === 'backdrop'));
    progress.total = todo.length;
    let next = 0;
    const worker = async (): Promise<void> => {
      while (next < todo.length) {
        const [name, json] = todo[next++]!;
        await loadSheet(name, json, sheets, backdrops);
        progress.done++;
      }
    };
    await Promise.all(Array.from({ length: 8 }, worker));
    return { sheets, backdrops };
  })();
  return loading;
}

async function loadSheet(name: string, json: SheetJson, sheets: Map<string, SpriteSheet>, backdrops: Map<string, Texture>): Promise<void> {
  const url = pngs[`./sprites/${name}.png`];
  if (!url) return;
  try {
    const texture = await Assets.load<Texture>({ src: url, parser: 'texture' });
    texture.source.scaleMode = 'nearest';
    if (json.type === 'backdrop') {
      backdrops.set(name.replace(/^arena_/, ''), texture);
      return;
    }
    const frames = new Map<string, Texture[]>();
    for (const [key, { row, frames: count }] of Object.entries(json.rows)) {
      frames.set(
        key,
        Array.from({ length: count }, (_, i) => new Texture({ source: texture.source, frame: new Rectangle(i * json.cell, row * json.cell, json.cell, json.cell) })),
      );
    }
    sheets.set(name, { cell: json.cell, anchor: { x: json.anchor[0] / json.cell, y: json.anchor[1] / json.cell }, top: json.top ?? 60, fps: json.fps, impact: json.impact ?? 0, frames });
  } catch (err) {
    // A missing or broken sheet falls back to the placeholder shapes.
    console.warn(`Sprite sheet ${name} failed to load`, err);
  }
}

const skinsLoaded = new Map<string, Promise<void>>();
const skinsReady = new Set<string>();

/** Loads a skin's arena sheets (skin_NNN_*) once, the first time a fighter wears it. */
export function loadSkin(art: Art, skin: string): Promise<void> {
  let p = skinsLoaded.get(skin);
  if (!p) {
    p = (async () => {
      for (const [path, json] of Object.entries(jsons)) {
        const name = path.replace(/^.*\//, '').replace(/\.json$/, '');
        if (name.startsWith(`${skin}_`) && !isCampArt(name)) await loadSheet(name, json, art.sheets, art.backdrops);
      }
      skinsReady.add(skin);
    })();
    skinsLoaded.set(skin, p);
  }
  return p;
}

/** Whether a skin's sheets have finished loading (a skin without sheets yet counts once looked for). */
export function skinIsLoaded(skin: string): boolean {
  return skinsReady.has(skin);
}

/** The camp's art (its backdrop, its people, the player standing in camp) isn't loaded into the arena. */
function isCampArt(name: string): boolean {
  return name.startsWith('camp_') || name.endsWith('_camp');
}

/** A packed image's URL and layout, for art drawn with plain HTML (the camp). */
export function artInfo(name: string): { url: string; json: SheetJson & { width?: number; height?: number } } | undefined {
  const url = pngs[`./sprites/${name}.png`];
  const json = jsons[`./sprites/${name}.json`];
  return url && json ? { url, json } : undefined;
}
