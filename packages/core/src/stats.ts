import type { Build, StatKey, Stats } from './types.js';

/** A blank stat block, used as the starting point when adding things up. */
export function emptyStats(): Stats {
  return {
    maxHp: 0,
    armor: 0,
    attackSpeed: 0,
    minDamage: 0,
    maxDamage: 0,
    critChance: 0,
    critMultiplier: 0,
    blockChance: 0,
    dodgeChance: 0,
    thorns: 0,
    lifeSteal: 0,
    fireDamage: 0,
    coldDamage: 0,
    lightningDamage: 0,
    poisonDamage: 0,
    holyDamage: 0,
    elementalBonus: 0,
    distance: 0,
    bleedChance: 0,
    damageBonus: 0,
    cleave: 0,
    bleedPower: 0,
    burnPower: 0,
    poisonPower: 0,
    fireResist: 0,
    coldResist: 0,
    lightningResist: 0,
    poisonResist: 0,
    lifeBonus: 0,
    damageTaken: 0,
    lifeRegen: 0,
    armorPierce: 0,
  };
}

/** Hard limits so no build becomes unkillable or untouchable. */
export const CAPS: Partial<Record<StatKey, number>> = {
  // Together these let at most 70% of hits miss (75/75 let a stacked build shrug off 94%).
  blockChance: 50,
  dodgeChance: 40,
  critChance: 95,
  fireResist: 75,
  coldResist: 75,
  lightningResist: 75,
  poisonResist: 75,
  distance: 4,
  armorPierce: 50,
};

/** Damage taken can be cut by at most this much (−40%). */
export const DAMAGE_TAKEN_FLOOR = -40;

/** A weapon's own stats: with two weapons, each swing uses its own (D2's dual wield). */
export const WEAPON_LOCAL: StatKey[] = ['minDamage', 'maxDamage', 'attackSpeed', 'damageBonus'];

/** Base stats plus every equipped item's stats, with caps applied. An off-hand weapon's own
 *  damage, speed and Enhanced Damage are left out: they count on its swings only (offHandSwing). */
export function computeStats(build: Build): Stats {
  const total: Stats = { ...build.base };
  for (const item of build.items) {
    for (const [key, value] of Object.entries(item.stats) as [StatKey, number][]) {
      if (item.offHandWeapon && WEAPON_LOCAL.includes(key)) continue;
      total[key] += value;
    }
  }
  for (const [key, cap] of Object.entries(CAPS) as [StatKey, number][]) {
    total[key] = Math.min(total[key], cap);
  }
  if (total.lifeBonus) total.maxHp = Math.max(1, Math.round(total.maxHp * (1 + total.lifeBonus / 100)));
  total.damageTaken = Math.max(total.damageTaken, DAMAGE_TAKEN_FLOOR);
  total.attackSpeed = Math.max(total.attackSpeed, 0.2);
  total.maxDamage = Math.max(total.maxDamage, total.minDamage);
  return total;
}

/**
 * With a weapon in each hand: what changes on an off-hand swing, against the stats from
 * computeStats (which hold the main-hand weapon's). Undefined with one weapon.
 */
export function offHandSwing(build: Build): Partial<Stats> | undefined {
  const off = build.items.find((i) => i.offHandWeapon);
  if (!off) return undefined;
  const main = build.items.find((i) => i.slot === 'mainHand' && !i.offHandWeapon);
  const delta: Partial<Stats> = {};
  for (const key of WEAPON_LOCAL) {
    const d = (off.stats[key] ?? 0) - (main?.stats[key] ?? 0);
    if (d !== 0) delta[key] = d;
  }
  return delta;
}
