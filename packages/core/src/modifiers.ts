/**
 * Champion packs and unique monsters, after Diablo 2 (data/modifiers.json). A modifier changes a
 * monster's Build using only what the fight engine already knows: stat multipliers, flat points,
 * stats worth a share of its average hit (so they keep pace with its level and the late rounds),
 * and ordinary triggers.
 */
import modifiersJson from '../../../data/modifiers.json';
import type { Rng } from './rng.js';
import type { Build, StatKey, Stats, Trigger, TriggerEffect, TriggerWhen } from './types.js';

export interface ModifierDef {
  id: string;
  name: string;
  /** The glow under the monster in the arena. */
  aura: string;
  text: string;
  scale?: Partial<Record<StatKey, number>>;
  add?: Partial<Record<StatKey, number>>;
  hitShare?: Partial<Record<StatKey, number>>;
  triggers?: { when: TriggerWhen; effect: TriggerEffect & { amountOfHit?: number }; once?: boolean }[];
}

interface ModifiersData {
  fromRound: number;
  champion: { chance: number; maxHp: number; damage: number; mods: number };
  unique: { chance: number; maxHp: number; damage: number; mods: number; modsAfterKing: number };
  bossModsAfterKing: number;
  reward: { sparkle: number; gold: number };
  names: { first: string[]; second: string[]; title: string[] };
  modifiers: ModifierDef[];
}

export const MODIFIER_DATA = modifiersJson as unknown as ModifiersData;
export const MODIFIERS: Record<string, ModifierDef> = Object.fromEntries(MODIFIER_DATA.modifiers.map((m) => [m.id, m]));

export type Rank = 'champion' | 'unique';

/** Picks `count` different modifiers. */
export function rollModifiers(rng: Rng, count: number): string[] {
  const pool = MODIFIER_DATA.modifiers.map((m) => m.id);
  const out: string[] = [];
  while (out.length < count && pool.length > 0) out.push(pool.splice(Math.floor(rng.next() * pool.length), 1)[0]!);
  return out;
}

/** A unique monster's name, D2 style: "Gorefang the Flayer". */
export function uniqueName(rng: Rng): string {
  const { first, second, title } = MODIFIER_DATA.names;
  const a = first[Math.floor(rng.next() * first.length)]!;
  const b = second[Math.floor(rng.next() * second.length)]!;
  return `${a}${b} ${title[Math.floor(rng.next() * title.length)]!}`;
}

/** The modifiers in words, for previews: "Fire Enchanted: hits add fire…". */
export function modifierTraits(mods: string[]): string[] {
  return mods.flatMap((id) => (MODIFIERS[id] ? [`${MODIFIERS[id]!.name}: ${MODIFIERS[id]!.text.charAt(0).toLowerCase()}${MODIFIERS[id]!.text.slice(1)}`] : []));
}

/**
 * A monster with its rank and modifiers applied. Champions and uniques have more life and damage;
 * each modifier then changes it. The build keeps its monster id (for its sprite) and gains an aura.
 */
export function applyModifiers(build: Build, mods: string[], rank?: Rank, name?: string): Build {
  if (!rank && mods.length === 0) return build;
  const base: Stats = { ...build.base };
  const r = rank ? MODIFIER_DATA[rank] : undefined;
  if (r) {
    base.maxHp = Math.round(base.maxHp * r.maxHp);
    base.minDamage = Math.round(base.minDamage * r.damage * 10) / 10;
    base.maxDamage = Math.round(base.maxDamage * r.damage * 10) / 10;
  }
  const triggers: Trigger[] = [];
  let aura: string | undefined;
  for (const id of mods) {
    const def = MODIFIERS[id];
    if (!def) continue;
    aura ??= def.aura;
    for (const [key, f] of Object.entries(def.scale ?? {}) as [StatKey, number][]) base[key] = Math.round(base[key] * f * 100) / 100;
    for (const [key, v] of Object.entries(def.add ?? {}) as [StatKey, number][]) base[key] += v;
    const hit = (base.minDamage + base.maxDamage) / 2;
    for (const [key, share] of Object.entries(def.hitShare ?? {}) as [StatKey, number][]) base[key] += Math.max(1, Math.round(hit * share));
    for (const t of def.triggers ?? []) {
      const { amountOfHit, ...effect } = t.effect;
      const scaled = (effect.do === 'damage' && amountOfHit ? { ...effect, amount: Math.max(1, Math.round(hit * amountOfHit)) } : effect) as TriggerEffect;
      triggers.push({ when: t.when, effect: scaled, text: `${def.name}: ${def.text}`, ...(t.once ? { once: true } : {}) });
    }
  }
  const items = triggers.length
    ? [...build.items, { id: `${build.name}_mods`, name: 'Modifiers', slot: 'amulet' as const, rarity: 'common' as const, levelReq: 0, tags: [], stats: {}, triggers }]
    : build.items;
  return { ...build, name: name ?? build.name, base, items, ...(aura ? { aura } : {}) };
}
