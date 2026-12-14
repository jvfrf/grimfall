// Which sprite sheets show a hero, from what they wear and wield (D2-style: the gear changes the figure).
import { BASES } from '@grimfall/core';
import looksJson from '../../../data/looks.json';

interface Worn {
  slot: string;
  baseId?: string;
  /** A second weapon held in the off-hand: an item of the mainHand slot worn in the off-hand. */
  offHandWeapon?: boolean;
}

/** The sheet names for a hero, best first: armour tier with the weapon, then the armour tier alone
 * (the class's default weapon), then the lightest tier. `shield` names the layer drawn over the body,
 * when they carry a shield or a second weapon and the class has one for it. `suffix` picks a variant such as `_camp`;
 * `skin` (online cosmetic) puts that skin's sheets first. */
export function heroSheets(classId: string, items: Worn[], suffix = '', skin?: string): { body: string[]; shield?: string } {
  const look = (slot: string) => {
    const it = items.find((i) => (slot === 'offHand' ? i.slot === 'offHand' || i.offHandWeapon : i.slot === slot && !i.offHandWeapon));
    return it?.baseId ? BASES[it.baseId] : undefined;
  };
  const armor = look('armor')?.look || 'light';
  const main = look('mainHand');
  const off = look('offHand');
  const body = [`${classId}_${armor}${suffix}`, `${classId}_light${suffix}`];
  if (main?.look) body.unshift(`${classId}_${armor}_${main.look}${suffix}`);
  const shield = off?.look && !main?.twoHanded ? `${classId}_${armor}_off_${off.look}${suffix}` : undefined;
  // A skin's sheets are named skin_NNN_<sheet>: tried first, the class's own look if one isn't there (off-hand layers aren't skinned).
  return { body: skin ? [...body.map((b) => `${skin}_${b}`), ...body] : body, shield };
}

/** The look of the weapon in a hero's main hand (sword, bow, staff…), if it has one. */
export function weaponLook(items: Worn[]): string | undefined {
  const it = items.find((i) => i.slot === 'mainHand' && !i.offHandWeapon);
  return it?.baseId ? BASES[it.baseId]?.look : undefined;
}

// ---------------------------------------------------------------- layered heroes (D2-style pieces)


interface ClassLooks {
  default: string;
  poses: Record<string, string[]>;
  offPoses?: string[];
  /** The class's own off-hand piece, shown whatever off-hand item is worn (the Templar's shield). */
  off?: string;
}
const LOOKS = looksJson as unknown as { items: Record<string, string>; classes: Record<string, ClassLooks> };

/** The pieces a layered hero is stacked from: the pose (body animation) and each piece's look, as the names
 * of the packed piece sheets (`torso_heavy`, `main_sword`). Undefined when the class has no layered art. */
export interface HeroLook {
  pose: string;
  pieces: string[];
}

/** Which pieces show a hero in what they wear, D2-style: body armour gives the torso, arms, legs and head;
 * the helm, gloves, belt and boots their own looks (data/looks.json), falling back to the armour's when the slot
 * is empty (no helm: the bare head); the weapon picks the pose and the main-hand piece; an off-hand item shows
 * when the pose can hold one. `has` says whether a piece sheet exists for the pose (a missing look falls back
 * to the armour's, then medium). */
export function heroLook(classId: string, items: Worn[], has: (pose: string, piece: string) => boolean): HeroLook | undefined {
  const cls = LOOKS.classes[classId];
  if (!cls) return undefined;
  const base = (slot: string) => {
    const it = items.find((i) => (slot === 'offHand' ? i.slot === 'offHand' || i.offHandWeapon : i.slot === slot && !i.offHandWeapon));
    return it?.baseId ? { id: it.baseId, base: BASES[it.baseId] } : undefined;
  };
  const armor = base('armor')?.base?.look || 'light';
  const mainLook = base('mainHand')?.base?.look;
  let pose = Object.keys(cls.poses).find((p) => mainLook && cls.poses[p]!.includes(mainLook));
  let weapon = mainLook;
  if (!pose) {
    weapon = cls.default;
    pose = Object.keys(cls.poses).find((p) => cls.poses[p]!.includes(cls.default))!;
  }
  if (!has(pose, `torso_${armor}`) && !has(pose, 'torso_medium')) return undefined;
  // a look the pose lacks falls back to the armour's, then medium; except the belt: plate has none of its own
  const pick = (piece: string, look: string | undefined): string | undefined => {
    for (const l of piece === 'belt' ? [look] : [look, armor, 'medium']) if (l && has(pose!, `${piece}_${l}`)) return `${piece}_${l}`;
    return undefined;
  };
  const slotLook = (slot: string) => {
    const id = base(slot)?.id;
    return id ? LOOKS.items[id] : undefined;
  };
  const pieces: string[] = [];
  for (const piece of ['head', 'torso', 'arms', 'legs']) {
    const p = pick(piece, armor);
    if (p) pieces.push(p);
  }
  const helm = slotLook('helm');
  if (helm) {
    const p = pick('helm', helm);
    if (p) pieces.push(p);
  }
  for (const [piece, slot] of [['hands', 'gloves'], ['feet', 'boots'], ['belt', 'belt']] as const) {
    const p = pick(piece, slotLook(slot) ?? armor);
    if (p) pieces.push(p);
  }
  if (weapon && has(pose, `main_${weapon}`)) pieces.push(`main_${weapon}`);
  else if (has(pose, `main_${cls.default}`)) pieces.push(`main_${cls.default}`);
  if ((cls.offPoses ?? []).includes(pose) && !base('mainHand')?.base?.twoHanded) {
    const worn = base('offHand')?.base?.look;
    const off = [worn, cls.off].find((l) => l && has(pose!, `off_${l}`));
    if (off) pieces.push(`off_${off}`);
  }
  return { pose, pieces };
}
