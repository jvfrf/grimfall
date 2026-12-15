/**
 * Hero figures for menus (the Ash store, the online dashboard): the idling camp pose, scaled. Layered classes are
 * stacked from their pieces in an armour tier or the gear given, in a skin's look when it has one; the whole camp
 * sprite stands in until the stack is built, then the figure is swapped in place.
 */
import { layeredCampArt, layeredCampReady, layeredLook } from '../layered';
import { artInfo } from '../sprites';
import { esc } from './format';
import { tierArmor } from './portraits';

/** The idling sprite of a camp sheet (an image URL and its layout), optionally recoloured. */
function spriteSpan(url: string, json: { cell: number; rows: Record<string, { frames: number }> }, filter = ''): string {
  const { cell, rows } = json;
  const frames = rows['front:idle']?.frames ?? 1;
  const style = [
    `width:${cell}px`, `height:${cell}px`, `background-image:url('${url}')`, `--frames:${frames}`, `--cell:${cell}px`,
    `animation-duration:${(frames / 6).toFixed(2)}s`, filter ? `filter:${filter}` : '',
  ].filter(Boolean).join(';');
  return `<span class="npc-sprite" style="${style}"></span>`;
}

/** An idling camp figure, scaled, optionally recoloured or shown as a dark shape. */
export function figure(name: string, scale: number, filter = ''): string {
  const art = artInfo(name);
  if (!art) return '';
  return `<span class="store-fig" style="--s:${scale}">${spriteSpan(art.url, art.json, filter)}</span>`;
}

/** A hero's camp figure stacked from their pieces (D2-style layers): a class in an armour tier, or in the gear
 * given, in a skin's look when it has one. Until the stack is built the class's whole sprite stands in, and the
 * figure is swapped in place when ready. */
export function heroFigure(
  classId: string,
  scale: number,
  opts: { tier?: string; skin?: string; filter?: string; worn?: { slot: string; baseId?: string }[] } = {},
): string {
  const tier = opts.tier ?? 'medium';
  const filter = opts.filter ?? '';
  const armor = tierArmor(tier);
  const look = layeredLook(classId, opts.worn ?? (armor ? [{ slot: 'armor', baseId: armor }] : []), true, opts.skin);
  const stand = (): string => figure(`${classId}_${tier}_camp`, scale, filter) || figure(`${classId}_medium_camp`, scale, filter);
  if (!look) return stand();
  const ready = layeredCampReady(look.key);
  if (ready) return `<span class="store-fig" style="--s:${scale}">${spriteSpan(ready.url, ready.index, filter)}</span>`;
  void layeredCampArt(look).then((art) => {
    if (!art) return;
    document.querySelectorAll<HTMLElement>(`.store-fig[data-ck="${CSS.escape(look.key)}"]`).forEach((el) => {
      el.innerHTML = spriteSpan(art.url, art.index, el.dataset.filter ?? '');
      el.removeAttribute('data-ck');
    });
  });
  const html = stand();
  if (!html) return `<span class="store-fig" style="--s:${scale}" data-ck="${esc(look.key)}" data-filter="${esc(filter)}"></span>`;
  return html.replace('<span class="store-fig"', `<span class="store-fig" data-ck="${esc(look.key)}" data-filter="${esc(filter)}"`);
}
