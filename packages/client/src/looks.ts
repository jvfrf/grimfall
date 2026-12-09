// Which sprite sheets show a hero, from what they wear and wield (D2-style: the gear changes the figure).
import { BASES } from '@grimfall/core';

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
