/**
 * Skill trees. Each class has 3 trees of about 10 skills. A fighter gets 1 skill
 * point per level; a skill needs its level requirement and its prerequisites, and
 * takes up to `maxRank` points. Skills compile into ordinary stats and triggers,
 * so the combat simulation needs no special cases for them.
 */
import type { Item, StatKey, Stats, Trigger, TriggerEffect, TriggerWhen } from './types.js';

/** How a triggered skill's numbers grow with each rank past the first. */
export interface SkillScaling {
  amount?: number;
  stacks?: number;
  percent?: number;
  seconds?: number;
  /** For "every Nth hit" triggers: change in N per rank (negative = more often). Never below 2. */
  every?: number;
}

export interface SkillTrigger {
  when: TriggerWhen;
  effect: TriggerEffect;
  once?: boolean;
  /** Tooltip text. `{amount}`, `{stacks}`, `{percent}`, `{seconds}` and `{every}` are filled in per rank. */
  text: string;
  perRank?: SkillScaling;
}

export interface Synergy {
  /** Another skill whose ranks boost this one. */
  from: string;
  /** % bonus to this skill's damage, healing or buff amount per rank of `from`. */
  percentPerRank: number;
}

export interface SkillDef {
  id: string;
  name: string;
  tree: string;
  levelReq: number;
  maxRank: number;
  /** Each listed skill needs at least 1 point first. */
  requires?: string[];
  description: string;
  /** Stats gained per rank. */
  statsPerRank?: Partial<Stats>;
  trigger?: SkillTrigger;
  synergies?: Synergy[];
}

export interface ClassSkills {
  classId: string;
  trees: { id: string; name: string; theme: string }[];
  skills: SkillDef[];
}

/** Checks an allocation against the rules. Returns a list of problems (empty when valid). */
export function validateSkills(tree: ClassSkills, ranks: Record<string, number>, level: number): string[] {
  const problems: string[] = [];
  const byId = new Map(tree.skills.map((s) => [s.id, s]));
  let spent = 0;
  for (const [id, rank] of Object.entries(ranks)) {
    const skill = byId.get(id);
    if (!skill) {
      problems.push(`Unknown skill: ${id}`);
      continue;
    }
    if (!Number.isInteger(rank) || rank < 0) problems.push(`${skill.name}: rank must be a whole number`);
    if (rank > skill.maxRank) problems.push(`${skill.name}: rank ${rank} is above its maximum of ${skill.maxRank}`);
    if (rank > 0 && skill.levelReq > level) problems.push(`${skill.name} needs level ${skill.levelReq}`);
    for (const req of skill.requires ?? []) {
      if (rank > 0 && (ranks[req] ?? 0) < 1) problems.push(`${skill.name} needs a point in ${byId.get(req)?.name ?? req} first`);
    }
    spent += rank;
  }
  if (spent > level) problems.push(`${spent} skill points spent, but level ${level} gives only ${level}`);
  return problems;
}

/** Turns skill ranks into items (one per skill), so names show up in the combat log and summary. */
/**
 * Compiles learned skills into items. `bonus` adds ranks from gear, by tree id or 'all': only to skills
 * with at least one point, and they may go past the skill's maximum (like D2's +skills).
 */
export function compileSkills(tree: ClassSkills, ranks: Record<string, number>, level: number, bonus: Record<string, number> = {}): Item[] {
  const problems = validateSkills(tree, ranks, level);
  if (problems.length > 0) throw new Error(`Invalid skills: ${problems.join('; ')}`);

  const items: Item[] = [];
  for (const skill of tree.skills) {
    const learned = ranks[skill.id] ?? 0;
    if (learned <= 0) continue;
    const rank = learned + (bonus[skill.tree] ?? 0) + (bonus.all ?? 0);

    const stats: Partial<Stats> = {};
    for (const [key, perRank] of Object.entries(skill.statsPerRank ?? {}) as [StatKey, number][]) {
      stats[key] = perRank * rank;
    }

    const synergyBonus = (skill.synergies ?? []).reduce((sum, syn) => sum + (ranks[syn.from] ?? 0) * syn.percentPerRank, 0);
    const triggers: Trigger[] = skill.trigger ? [scaleTrigger(skill.trigger, rank, synergyBonus)] : [];

    items.push({ id: `skill_${skill.id}`, name: skill.name, slot: 'skill', rarity: 'common', levelReq: 0, tags: [], stats, triggers });
  }
  return items;
}

/** The trigger at a given rank, with synergy bonuses applied. Exported for tooltips and tests. */
export function scaleTrigger(def: SkillTrigger, rank: number, synergyBonusPct = 0): Trigger {
  const extra = rank - 1;
  const grow = (base: number, per: number | undefined): number => base + (per ?? 0) * extra;
  const boost = (value: number): number => Math.round(value * (1 + synergyBonusPct / 100) * 10) / 10;

  let when: TriggerWhen = def.when;
  if (when.on === 'hit') when = { ...when, every: Math.max(2, Math.round(grow(when.every, def.perRank?.every))) };

  let effect: TriggerEffect = def.effect;
  const values: Record<string, number> = {};
  switch (effect.do) {
    case 'damage':
      effect = { ...effect, amount: boost(grow(effect.amount, def.perRank?.amount)) };
      values.amount = effect.amount;
      break;
    case 'applyStatus':
      effect = { ...effect, stacks: Math.floor(grow(effect.stacks, def.perRank?.stacks)) };
      values.stacks = effect.stacks;
      break;
    case 'heal':
      effect = { ...effect, percent: boost(grow(effect.percent, def.perRank?.percent)) };
      values.percent = effect.percent;
      break;
    case 'buff':
      effect = {
        ...effect,
        amount: boost(grow(effect.amount, def.perRank?.amount)),
        seconds: grow(effect.seconds, def.perRank?.seconds),
      };
      values.amount = effect.amount;
      values.seconds = effect.seconds;
      break;
    case 'immune':
      effect = { ...effect, seconds: grow(effect.seconds, def.perRank?.seconds) };
      values.seconds = effect.seconds;
      break;
    case 'curse':
      effect = {
        ...effect,
        amount: boost(grow(effect.amount, def.perRank?.amount)),
        seconds: grow(effect.seconds, def.perRank?.seconds),
      };
      values.amount = effect.amount;
      values.seconds = effect.seconds;
      break;
    case 'barrier':
      effect = { ...effect, percent: boost(grow(effect.percent, def.perRank?.percent)) };
      values.percent = effect.percent;
      break;
    default:
      break;
  }
  if (when.on === 'hit') values.every = when.every;

  const text = def.text.replace(/\{(\w+)\}/g, (match, key: string) => (key in values ? String(values[key]) : match));
  return { when, effect, once: def.once, text };
}
