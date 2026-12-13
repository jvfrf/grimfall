/**
 * Ash shop cosmetics on screen (data/shop.json): armour dyes and camp fires (a colour filter, the same
 * in CSS and in Pixi), chest looks and banners. Chests, banners, the fire and the Ash ember are rendered art
 * (art/blender/cosmetics.py -> src/cosmetics/*.png); the drawn versions below stay as the fallback.
 * Looks only: nothing here touches a rule.
 */
import { COSMETICS, type ColourFilter } from '@grimfall/core';
import { ColorMatrixFilter, type ColorMatrix } from 'pixi.js';

/** The rendered cosmetic art by name (chest_plain, chest_gilded_open, banner_crown, fire, ash, ...). */
const ART: Record<string, string> = Object.fromEntries(
  Object.entries(import.meta.glob<string>('./cosmetics/*.png', { eager: true, query: '?url', import: 'default' })).map(([path, url]) => [
    path.slice(path.lastIndexOf('/') + 1, -'.png'.length),
    url,
  ]),
);

/** A chest look's picture (shut or open): the shop id's art, else the plain chest's; '' if neither is rendered. */
export function chestArt(id: string | undefined, opened = false): string {
  const look = id && COSMETICS[id]?.kind === 'chest' ? id.replace(/^chest_/, '') : 'plain';
  const suffix = opened ? '_open' : '';
  return ART[`chest_${look}${suffix}`] ?? ART[`chest_plain${suffix}`] ?? '';
}

/** A chest as markup: the rendered chest, shut and open (CSS shows the open one on .opened), or the drawn one
 * (coloured by chestStyle) when there's no art. */
export function chestFigure(id: string | undefined): string {
  const shut = chestArt(id, false);
  if (!shut) return '<span class="chest-lid"></span><span class="chest-box"></span><span class="chest-lock"></span>';
  return `<img class="chest-art shut" src="${shut}" alt="" draggable="false"><img class="chest-art open" src="${chestArt(id, true)}" alt="" draggable="false">`;
}

/** The rendered camp fire's looping flames (a strip of frames), or '' when there's no art. */
export function fireArt(): string {
  return ART['fire'] ? `<span class="fire-strip" style="background-image:url('${ART['fire']}')"></span>` : '';
}

/** A camp fire on its logs in a fire cosmetic's colours (the store's previews, the dashboard's camp):
 * the rendered fire when there's art (only the flames take the colour), else the drawn one. */
export function fireScene(id: string | undefined, cls = ''): string {
  const css = cosmeticCss(id) || 'none';
  return fireArt()
    ? `<span class="store-fire art ${cls}"><span class="fire-glow"></span>${fireLogsArt()}<span class="fire-flames" style="filter:${css}">${fireArt()}</span></span>`
    : `<span class="store-fire ${cls}" style="filter:${css}"><span class="fire-glow"></span><span class="flame f1"></span><span class="flame f2"></span><span class="flame f3"></span><span class="logs"></span></span>`;
}

/** The logs under the store's fire preview, or ''. */
export function fireLogsArt(): string {
  return ART['fire_logs'] ? `<img class="fire-logs" src="${ART['fire_logs']}" alt="">` : '';
}

/** The Ash ember (the currency's mark), as an inline style for .ash-mark, or ''. */
export function ashMarkStyle(): string {
  return ART['ash'] ? `width:18px;height:18px;background:url('${ART['ash']}') center / contain no-repeat;box-shadow:none;border-radius:0` : '';
}

/** A colour filter as CSS (`filter:`), in the order the matrix below applies it. */
export function filterCss(f: ColourFilter | undefined): string {
  if (!f) return '';
  const parts: string[] = [];
  if (f.sepia) parts.push(`sepia(${f.sepia})`);
  if (f.hue) parts.push(`hue-rotate(${f.hue}deg)`);
  if (f.saturate !== undefined && f.saturate !== 1) parts.push(`saturate(${f.saturate})`);
  if (f.brightness !== undefined && f.brightness !== 1) parts.push(`brightness(${f.brightness})`);
  if (f.contrast !== undefined && f.contrast !== 1) parts.push(`contrast(${f.contrast})`);
  return parts.join(' ');
}

type M3 = number[]; // 3x3, row-major

/**
 * The CSS filter functions as colour matrices, one per step (W3C Filter Effects: sepia, hue-rotate,
 * saturate, brightness, contrast, in that order), as Pixi's 4x5 matrices with offsets on a 0-1 scale.
 * One per step because the browser clamps colours to 0-1 after each step, and so does each Pixi pass.
 */
export function filterSteps(f: ColourFilter): number[][] {
  const steps: M3[] = [];
  let offset = 0;
  if (f.sepia) {
    const a = 1 - Math.min(1, f.sepia);
    steps.push([
      0.393 + 0.607 * a, 0.769 - 0.769 * a, 0.189 - 0.189 * a,
      0.349 - 0.349 * a, 0.686 + 0.314 * a, 0.168 - 0.168 * a,
      0.272 - 0.272 * a, 0.534 - 0.534 * a, 0.131 + 0.869 * a,
    ]);
  }
  if (f.hue) {
    const r = (f.hue * Math.PI) / 180;
    const c = Math.cos(r), s = Math.sin(r);
    steps.push([
      0.213 + c * 0.787 - s * 0.213, 0.715 - c * 0.715 - s * 0.715, 0.072 - c * 0.072 + s * 0.928,
      0.213 - c * 0.213 + s * 0.143, 0.715 + c * 0.285 + s * 0.14, 0.072 - c * 0.072 - s * 0.283,
      0.213 - c * 0.213 - s * 0.787, 0.715 - c * 0.715 + s * 0.715, 0.072 + c * 0.928 + s * 0.072,
    ]);
  }
  if (f.saturate !== undefined && f.saturate !== 1) {
    const v = f.saturate;
    steps.push([
      0.213 + 0.787 * v, 0.715 - 0.715 * v, 0.072 - 0.072 * v,
      0.213 - 0.213 * v, 0.715 + 0.285 * v, 0.072 - 0.072 * v,
      0.213 - 0.213 * v, 0.715 - 0.715 * v, 0.072 + 0.928 * v,
    ]);
  }
  if (f.brightness !== undefined && f.brightness !== 1) steps.push([f.brightness, 0, 0, 0, f.brightness, 0, 0, 0, f.brightness]);
  const out = steps.map((m) => [m[0]!, m[1]!, m[2]!, 0, 0, m[3]!, m[4]!, m[5]!, 0, 0, m[6]!, m[7]!, m[8]!, 0, 0, 0, 0, 0, 1, 0]);
  if (f.contrast !== undefined && f.contrast !== 1) {
    const c = f.contrast;
    offset = 0.5 - 0.5 * c;
    out.push([c, 0, 0, 0, offset, 0, c, 0, 0, offset, 0, 0, c, 0, offset, 0, 0, 0, 1, 0]);
  }
  return out;
}

/** A dye's filters for a Pixi display object, one per step (none for no dye). */
export function dyeFilter(dyeId: string | undefined): ColorMatrixFilter[] | null {
  const f = dyeId ? COSMETICS[dyeId]?.filter : undefined;
  if (!f || COSMETICS[dyeId!]?.kind !== 'dye') return null;
  return filterSteps(f).map((m) => {
    const filter = new ColorMatrixFilter();
    filter.matrix = m as ColorMatrix;
    return filter;
  });
}

/** A dye's or fire's CSS filter (or ''). */
export function cosmeticCss(id: string | undefined): string {
  return id ? filterCss(COSMETICS[id]?.filter) : '';
}

/** The chests' colours for a chest look, as CSS custom properties (or ''). */
export function chestStyle(id: string | undefined): string {
  const c = id ? COSMETICS[id]?.colors : undefined;
  if (!c) return '';
  return `--chest-top:${c.top};--chest-bottom:${c.bottom};--chest-band:${c.band};--chest-lock:${c.lock};--chest-rim:${c.rim}`;
}

// The charges a banner can bear, drawn in a 40x48 shield (the charge colour; FIELD marks holes in the field colour).
const SIGNS: Record<string, string> = {
  crown: '<path d="M11 29V17l4.5 5L20 14l4.5 8L29 17v12z"/><rect x="11" y="30" width="18" height="3"/>',
  skull: '<path d="M20 12c-6 0-9.5 4-9.5 9 0 3 1.6 5 3.5 6v4h12v-4c1.9-1 3.5-3 3.5-6 0-5-3.5-9-9.5-9z"/><circle cx="16" cy="21.5" r="2.5" fill="FIELD"/><circle cx="24" cy="21.5" r="2.5" fill="FIELD"/><path d="M19 26h2l-1 2.2z" fill="FIELD"/>',
  sword: '<path d="M19 9h2v19h-2z"/><path d="M14 27h12v2H14z"/><path d="M19 29h2v5h-2z"/><circle cx="20" cy="35.5" r="1.7"/>',
  flame: '<path d="M20 10c2 5 7.5 7.5 7.5 14.5 0 5.5-3.4 9-7.5 9s-7.5-3.5-7.5-9c0-5 3.8-6.5 4-11 1.2 2 2.2 3.2 3.4 4.2C21.4 15 21 12.5 20 10z"/>',
  moon: '<circle cx="20" cy="22" r="9.5"/><circle cx="24.5" cy="18.5" r="8.5" fill="FIELD"/>',
  eye: '<path d="M9 22c4-7.5 18-7.5 22 0-4 7.5-18 7.5-22 0z"/><circle cx="20" cy="22" r="4.4" fill="FIELD"/><circle cx="20" cy="22" r="1.9"/>',
  tower: '<path d="M13 34V18h2v-3h2.4v3h1.8v-3h1.6v3h1.8v-3H25v3h2v16z"/><path d="M18 34v-5c0-2.6 4-2.6 4 0v5z" fill="FIELD"/>',
};

/** A banner (Ash shop cosmetic id) as a small heraldic shield (the rendered one, else drawn), or '' for none. */
export function bannerSvg(id: string | undefined, size = 18): string {
  const b = id ? COSMETICS[id]?.banner : undefined;
  if (!b) return '';
  const art = ART[id!];
  if (art) {
    return `<img class="banner-icon" src="${art}" width="${size}" height="${Math.round(size * 1.2)}" alt="${COSMETICS[id!]!.name}" draggable="false">`;
  }
  const sign = (SIGNS[b.sign] ?? '').replace(/FIELD/g, b.field);
  return `<svg class="banner-icon" viewBox="0 0 40 48" width="${size}" height="${Math.round(size * 1.2)}" aria-label="${COSMETICS[id!]!.name}" role="img">
    <path d="M3 3h34v20c0 13-9 19-17 23C12 42 3 36 3 23z" fill="${b.field}" stroke="#0b0806" stroke-width="2"/>
    <path d="M5.5 5.5h29v17.5c0 11-7.6 16.2-14.5 19.6C13.1 39.2 5.5 34 5.5 23z" fill="none" stroke="${b.charge}" stroke-opacity="0.35" stroke-width="1"/>
    <g fill="${b.charge}">${sign}</g></svg>`;
}
