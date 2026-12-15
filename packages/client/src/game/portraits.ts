/**
 * Portraits: a head-and-shoulders picture of every hero, every monster and the camp's people. Shown framed on a
 * dark ground.
 * Heroes are layered like their sprites (D2-style pieces, art/blender/pieces.py --portrait): the portrait shows what
 * they wear (helm or bare head, body armour, weapon and off-hand where they reach the bust) and their skin. It is
 * stacked once per look; until then the old whole portrait of the class and armour tier stands in, and is swapped
 * for the stacked one in place when it is ready.
 * Monsters and camp people are whole pictures (art/blender/portraits.py → src/portraits/<name>.png).
 */
import { BASES, ENCOUNTERS, throneClass, type Build, type OpponentRef, type RunState, pickedCandidate } from '@grimfall/core';
import { layeredLook, layeredPortrait, layeredPortraitReady, skinIsLayered } from '../layered';
import { esc } from './format';

/** A portrait to show: an image URL, or a layered one still being stacked (key) with the picture to show meanwhile. */
export type PortraitSrc = string | { key: string; url?: string } | undefined;

interface Worn {
  slot: string;
  baseId?: string;
  offHandWeapon?: boolean;
}

/** Some body armour of a tier, for a portrait when only the tier is known. */
export function tierArmor(tier: string): string | undefined {
  return Object.values(BASES).find((b) => b.slot === 'armor' && b.look === tier)?.id;
}

/** The layered portrait of a hero in what they wear, or the old whole one while it stacks. */
function layered(classId: string, items: Worn[], fallback: string | undefined, skin?: string): PortraitSrc {
  const look = layeredLook(classId, items, 'portrait', skin && skinIsLayered(skin) ? skin : undefined);
  if (!look) return fallback;
  const ready = layeredPortraitReady(look.key);
  if (ready) return ready;
  void layeredPortrait(look).then((url) => {
    if (!url) return;
    document.querySelectorAll<HTMLImageElement>(`img[data-pk="${CSS.escape(look.key)}"]`).forEach((img) => (img.src = url));
  });
  return { key: look.key, url: fallback };
}

const wornOf = (equipped: Record<string, { baseId?: string } | undefined | null>): Worn[] =>
  Object.entries(equipped).flatMap(([slot, it]) => (it ? [{ slot, baseId: it.baseId }] : []));

const ART = Object.fromEntries(
  Object.entries(import.meta.glob<string>('../portraits/*.png', { eager: true, query: '?url', import: 'default' })).map(([path, url]) => [
    path.slice(path.lastIndexOf('/') + 1, -'.png'.length),
    url,
  ]),
);

/** The old whole portrait of a class in an armour tier (the stand-in while a layered one stacks). */
function wholePortrait(classId: string, tier: string): string | undefined {
  return ART[`${classId}_${tier}`] ?? ART[`${classId}_medium`] ?? ART[`${classId}_light`];
}

/** A class in an armour tier, when that's all that is known (body armour of that tier, the class's own weapon). */
export function heroPortrait(classId: string, tier = 'medium', skin?: string): PortraitSrc {
  const armor = tierArmor(tier);
  return layered(classId, armor ? [{ slot: 'armor', baseId: armor }] : [], wholePortrait(classId, tier), skin);
}

/** A hero in the gear they wear (and their skin). */
export function gearPortrait(classId: string, equipped: Record<string, { baseId?: string } | undefined | null>, skin?: string): PortraitSrc {
  const armor = equipped.armor;
  return layered(classId, wornOf(equipped), wholePortrait(classId, (armor?.baseId && BASES[armor.baseId]?.look) || 'light'), skin);
}

/** The player: their class in what they wear. */
export function playerPortrait(run: RunState): PortraitSrc {
  return gearPortrait(run.classId, run.inventory.equipped, run.skin);
}

/** Whoever a fight build is: a monster by its id, a hero in what they wear. */
export function buildPortrait(build: Build): PortraitSrc {
  if (build.monsterId) return ART[build.monsterId];
  const armor = build.items.find((i) => i.slot === 'armor');
  return layered(build.classId, build.items, wholePortrait(build.classId, (armor?.baseId && BASES[armor.baseId]?.look) || 'medium'), build.skin);
}

/** A scheduled opponent: the monster, a pack's first member, or a King's class (Kings wear their best). */
export function opponentPortrait(o: OpponentRef): PortraitSrc {
  // Online throne rounds: the picked player, in what they wear.
  const chosen = pickedCandidate(o);
  if (chosen) return gearPortrait(chosen.parts.classId, chosen.parts.equipped, chosen.parts.skin);
  if (o.kind === 'monster') return ART[o.id];
  if (o.kind === 'pack') return ART[ENCOUNTERS[o.id]?.members[0] ?? ''];
  const classId = throneClass(o.id);
  return classId ? heroPortrait(classId, 'heavy') : undefined;
}

export function npcPortrait(npc: 'seer' | 'merchant' | 'gambler'): string | undefined {
  return ART[`camp_${npc}`];
}

/** A framed portrait; nothing at all when there's no picture. `extra` adds classes (size, rank glow). */
export function portraitHtml(src: PortraitSrc, extra = '', title = ''): string {
  const url = typeof src === 'string' ? src : src?.url;
  const key = typeof src === 'object' ? src.key : undefined;
  if (!url && !key) return '';
  // a layered portrait still stacking: an empty picture (or the stand-in) that is filled in place when ready
  const img = url ?? 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==';
  return `<div class="portrait ${extra}"${title ? ` title="${esc(title)}"` : ''}><img src="${img}"${key ? ` data-pk="${esc(key)}"` : ''} alt="" draggable="false"></div>`;
}
