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
const pngs = import.meta.glob<string>('./sprites/*.png', { eager: true, query: '?url', import: 'default' });

export interface Art {
  /** Sprite sheets by name: `<class>_<tier>` (reaver_light) or a monster id (plague_rat). */
  sheets: Map<string, SpriteSheet>;
  /** Arena backdrops by stage (outer, depths, throne) or by zone id, for a zone with its own. */
  backdrops: Map<string, Texture>;
}

let loading: Promise<Art> | null = null;

/** Loads every sheet and backdrop once. */
export function loadSprites(): Promise<Art> {
  loading ??= (async () => {
    const sheets = new Map<string, SpriteSheet>();
    const backdrops = new Map<string, Texture>();
    for (const [path, json] of Object.entries(jsons)) {
      const name = path.replace(/^.*\//, '').replace(/\.json$/, '');
      if (isCampArt(name)) continue; // the camp is drawn with plain HTML, not in the arena
      const url = pngs[`./sprites/${name}.png`];
      if (!url) continue;
      try {
        const texture = await Assets.load<Texture>({ src: url, parser: 'texture' });
        texture.source.scaleMode = 'nearest';
        if (json.type === 'backdrop') {
          backdrops.set(name.replace(/^arena_/, ''), texture);
          continue;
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
    return { sheets, backdrops };
  })();
  return loading;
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
