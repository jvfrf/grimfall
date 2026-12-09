/**
 * Portraits: a head-and-shoulders picture of every hero (each class in each armour tier), every
 * monster and the camp's people (art/blender/portraits.py → src/portraits/<name>.png, or re-renders
 * brought in with `npm run portraits:import`). Shown framed on a dark ground.
 */
import { BASES, ENCOUNTERS, throneClass, type Build, type OpponentRef, type RunState, pickedCandidate } from '@grimfall/core';
import { esc } from './format';

const ART = Object.fromEntries(
  Object.entries(import.meta.glob<string>('../portraits/*.png', { eager: true, query: '?url', import: 'default' })).map(([path, url]) => [
    path.slice(path.lastIndexOf('/') + 1, -'.png'.length),
    url,
  ]),
);

/** A class in an armour tier, falling back to the class's medium look. */
export function heroPortrait(classId: string, tier = 'medium'): string | undefined {
  return ART[`${classId}_${tier}`] ?? ART[`${classId}_medium`] ?? ART[`${classId}_light`];
}

/** The player: their class in the tier of the body armour they wear. */
export function playerPortrait(run: RunState): string | undefined {
  const armor = run.inventory.equipped.armor;
  return heroPortrait(run.classId, (armor?.baseId && BASES[armor.baseId]?.look) || 'light');
}

/** Whoever a fight build is: a monster by its id, a hero by class and armour. */
export function buildPortrait(build: Build): string | undefined {
  if (build.monsterId) return ART[build.monsterId];
  const armor = build.items.find((i) => i.slot === 'armor');
  return heroPortrait(build.classId, (armor?.baseId && BASES[armor.baseId]?.look) || 'medium');
}

/** A scheduled opponent: the monster, a pack's first member, or a King's class (Kings wear their best). */
export function opponentPortrait(o: OpponentRef): string | undefined {
  // Online throne rounds: the picked player's class, in the armour it wears.
  const chosen = pickedCandidate(o);
  if (chosen) {
    const armor = chosen.parts.equipped.armor;
    return heroPortrait(chosen.parts.classId, (armor?.baseId && BASES[armor.baseId]?.look) || 'medium');
  }
  if (o.kind === 'monster') return ART[o.id];
  if (o.kind === 'pack') return ART[ENCOUNTERS[o.id]?.members[0] ?? ''];
  const classId = throneClass(o.id);
  return classId ? heroPortrait(classId, 'heavy') : undefined;
}

export function npcPortrait(npc: 'seer' | 'merchant' | 'gambler'): string | undefined {
  return ART[`camp_${npc}`];
}

/** A framed portrait; nothing at all when there's no picture. `extra` adds classes (size, rank glow). */
export function portraitHtml(url: string | undefined, extra = '', title = ''): string {
  if (!url) return '';
  return `<div class="portrait ${extra}"${title ? ` title="${esc(title)}"` : ''}><img src="${url}" alt="" draggable="false"></div>`;
}
