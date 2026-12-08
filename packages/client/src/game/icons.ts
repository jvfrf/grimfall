/**
 * Item pictures. Every item base, the findable uniques, runes, relics and scrolls have pre-rendered
 * art (art/blender/items.py → src/items/<id>.png). The SVG silhouettes remain for empty equipment
 * slots and for anything without a picture.
 */
import { RUNES, SCROLLS, type Loot, type Slot } from '@grimfall/core';

const ART = Object.fromEntries(
  Object.entries(import.meta.glob<string>('../items/*.png', { eager: true, query: '?url', import: 'default' })).map(([path, url]) => [
    path.slice(path.lastIndexOf('/') + 1, -'.png'.length),
    url,
  ]),
);

/** The picture used for an item of a slot when it has none of its own (and for the gambler's offers). */
export const SLOT_ART: Partial<Record<Slot, string>> = {
  mainHand: 'broadsword',
  offHand: 'kite_shield',
  helm: 'great_helm',
  armor: 'chain_mail',
  gloves: 'gauntlets',
  belt: 'war_belt',
  boots: 'greaves',
  ring: 'ring',
  amulet: 'amulet',
  charm: 'grand_charm',
};

/** The picture for a piece of loot, if it has one. */
export function artFor(loot: Loot): string | undefined {
  switch (loot.kind) {
    case 'rune':
      return ART[`rune_${loot.runeId}`];
    case 'relic':
      return ART[`relic_${loot.relicId}`];
    case 'scroll':
      return ART[`scroll_${loot.family}_${loot.power}`];
    default:
      return (loot.fixedId && ART[loot.fixedId]) || (loot.baseId && ART[loot.baseId]) || ART[SLOT_ART[loot.slot] ?? ''];
  }
}

/** A picture by name (for the gambler's unknown items). */
export function artImg(name: string, extra = ''): string {
  const url = ART[name];
  return url ? `<img class="item-art ${extra}" src="${url}" alt="" draggable="false" />` : '';
}

const PATHS: Record<string, string> = {
  sword: 'M18.5 2.5 21 3 21.5 5.5 11 16l-3-3zM6.5 12.5l5 5-1.5 1.5-1.5-1.5-3 3-2-2 3-3-1.5-1.5z',
  dagger: 'M16 4 20 4 20 8 12 16 8 12zM7 13l4 4-1.5 1.5-1-1L6 20l-2-2 2.5-2.5-1-1z',
  axe: 'M11 3h2v19h-2zM13 3c4 0 7 2.5 7 6s-3 6-7 6zM11 5C8 5 6 7 6 9s2 4 5 4z',
  maul: 'M11 9h2v13h-2zM5 2h14v8H5z',
  shield: 'M12 2l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V5z',
  helm: 'M4 15a8 8 0 0 1 16 0v5h-5v-5H9v5H4z',
  armor: 'M7 3 3 6l2 5 2-1v11h10V10l2 1 2-5-4-3-2 2h-6z',
  gloves: 'M6 21v-9L4 9l1-1 3 2V4h2v6h1V3h2v7h1V4h2v6h1V6h2v10l-3 5z',
  belt: 'M2 9h20v6H2zM10 8h4v8h-4z',
  boots: 'M7 2h6v12l7 3v5H5v-7z',
  ring: 'M12 7a7 7 0 1 1 0 14 7 7 0 0 1 0-14zm0 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM9 2h6l-3 4z',
  amulet: 'M5 2l7 10 7-10h2L13.5 13.5 16 17l-4 5-4-5 2.5-3.5L3 2z',
  charm: 'M12 2l7 4v12l-7 4-7-4V6z',
  relic: 'M10 2h4v3l3 4v11a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V9l3-4z',
  rune: 'M12 2c5 0 8 4 8 10s-3 10-8 10-8-4-8-10 3-10 8-10z',
};

function iconName(loot: Loot): string {
  if (loot.kind === 'relic') return 'relic';
  if (loot.kind === 'rune') return 'rune';
  if (loot.kind === 'scroll') return 'charm';
  switch (loot.slot) {
    case 'mainHand': {
      const base = loot.baseId ?? '';
      if (base.includes('maul')) return 'maul';
      if (base.includes('axe')) return 'axe';
      if (base.includes('dagger')) return 'dagger';
      return 'sword';
    }
    case 'offHand':
      return 'shield';
    default:
      return PATHS[loot.slot] ? loot.slot : 'charm';
  }
}

/** A rolled parchment with a coloured band: red for Protection, gold for Destruction; pips show its power. */
function scrollIcon(band: string, power: number): string {
  const pips = Array.from({ length: power }, (_, i) => `<circle cx="${12 + (i - (power - 1) / 2) * 3.4}" cy="18.6" r="1.1" fill="#1b1410"/>`).join('');
  return `<svg viewBox="0 0 24 24" aria-hidden="true" style="fill:none">
    <rect x="5" y="4" width="14" height="16" rx="1.5" fill="#cbb487"/>
    <rect x="3.5" y="3" width="17" height="3" rx="1.5" fill="#a8905f"/>
    <rect x="3.5" y="18" width="17" height="3" rx="1.5" fill="#a8905f"/>
    <path d="M8 8.5h8M8 10.5h7M8 12.5h8M8 14.5h5" stroke="#6b5a3a" stroke-width="0.8"/>
    <rect x="10.2" y="2.5" width="3.6" height="19" fill="${band}"/>${pips}</svg>`;
}

export function lootIcon(loot: Loot): string {
  const art = artFor(loot);
  if (art) return `<img class="item-art" src="${art}" alt="" draggable="false" />`;
  if (loot.kind === 'scroll') return scrollIcon(SCROLLS.families[loot.family].band, loot.power);
  const path = PATHS[iconName(loot)] ?? PATHS.charm!;
  const letter =
    loot.kind === 'rune'
      ? `<text x="12" y="16" text-anchor="middle" font-size="9" font-family="Cinzel, serif" fill="#1b1410">${(RUNES[loot.runeId]?.name ?? '?').charAt(0)}</text>`
      : '';
  return `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/>${letter}</svg>`;
}

export function slotIcon(name: string): string {
  const path = PATHS[name] ?? PATHS.charm!;
  return `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
}
