import { Rng } from './rng.js';
import { CAPS, DAMAGE_TAKEN_FLOOR, computeStats, offHandSwing } from './stats.js';
import type {
  Build,
  DamageType,
  Rule,
  FightResult,
  FighterSummary,
  SimEvent,
  StatKey,
  Stats,
  StatusType,
  Trigger,
  TriggerWhen,
} from './types.js';

/** The simulation advances in fixed 50 ms steps, so results never depend on frame rate. */
export const TICK_MS = 50;
/** Sudden Death starts here: both sides take rising damage every second. */
export const SUDDEN_DEATH_MS = 60_000;
/** Safety stop. Sudden Death should end every fight long before this. */
export const MAX_FIGHT_MS = 120_000;
/** Sudden Death damage per second, as % of max HP, multiplied by seconds since it began. */
export const SUDDEN_DEATH_STEP_PCT = 2;

/**
 * How each status behaves. dps is per stack, used when a skill or item applies the status.
 * Burn and Poison applied by a hit's fire or poison damage instead deal DOT_FROM_HIT of that hit's damage per second, per stack.
 */
export const STATUS_RULES: Record<
  StatusType,
  { dps: number; durationMs: number; maxStacks: number; damageType?: DamageType }
> = {
  bleed: { dps: 3, durationMs: 5000, maxStacks: 8, damageType: 'physical' },
  burn: { dps: 3, durationMs: 3000, maxStacks: 8, damageType: 'fire' },
  poison: { dps: 2, durationMs: 6000, maxStacks: 12, damageType: 'poison' },
  chill: { dps: 0, durationMs: 3000, maxStacks: 5 },
  stun: { dps: 0, durationMs: 1000, maxStacks: 3 },
};

/** Share of a hit's fire or poison damage that each Burn or Poison stack deals per second. */
export const DOT_FROM_HIT = 0.3;

/** Attack speed lost per Chill stack. */
const CHILL_SLOW = 0.1;

/** Undead take this much more holy damage. */
export const HOLY_VS_UNDEAD = 1.5;

const ELEMENTS: ReadonlySet<DamageType> = new Set(['fire', 'cold', 'lightning', 'poison']);

/** The conversion rules and the damage type each turns an attack into. */
const CONVERT: [Rule, DamageType][] = [
  ['convertFire', 'fire'],
  ['convertCold', 'cold'],
  ['convertLightning', 'lightning'],
  ['convertPoison', 'poison'],
  ['convertHoly', 'holy'],
];

const STATUS_LABEL: Record<StatusType, string> = {
  bleed: 'Bleed',
  burn: 'Burn',
  poison: 'Poison',
  chill: 'Chill',
  stun: 'Stun',
};

type Side = 0 | 1;

interface TriggerSlot {
  trigger: Trigger;
  /** The item, skill or relic name it belongs to. */
  source: string;
  isRelic: boolean;
  fired: boolean;
}

interface Stack {
  expiresAt: number;
  dps: number;
  /** Who applied it: gets the damage credit, and their Bleed/Burn/Poison power applies. */
  source: Fighter;
}

interface Fighter {
  side: Side;
  unit: number;
  build: Build;
  stats: Stats;
  hp: number;
  nextAttackAt: number;
  hits: number;
  /** Stacks are never refreshed, so they fall off one by one. */
  statuses: Map<StatusType, Stack[]>;
  immunities: Map<StatusType, number>;
  buffs: { stat: StatKey; amount: number; expiresAt: number }[];
  triggers: TriggerSlot[];
  dotPending: Map<StatusType, number>;
  /** Mana shield and the like: soaks damage before life does. */
  barrier: number;
  /** With a weapon in each hand: the change on an off-hand swing (see offHandSwing); swings alternate. */
  offSwing?: Partial<Stats>;
  swings: number;
  /** True while an off-hand swing is made (and its wait counted). */
  onOff: boolean;
  /** Rules bent by its items (no healing, converted damage…). */
  rules: Set<Rule>;
  dead: boolean;
  /** Shared by every unit on the side. */
  summary: FighterSummary;
}

/** One build, or a pack of builds fighting together. */
export type Team = Build | Build[];

/**
 * Runs one complete fight. Pure and deterministic: the same teams and seed
 * always return the same result. Side 0 is the player; side 1 may be a pack.
 */
export function simulateFight(a: Team, b: Team, seed: number): FightResult {
  const rng = new Rng(seed);
  const events: SimEvent[] = [];
  const summaries: [FighterSummary, FighterSummary] = [makeSummary(toList(a)), makeSummary(toList(b))];
  const teams: [Fighter[], Fighter[]] = [
    toList(a).map((build, i) => makeFighter(build, 0, i, summaries[0])),
    toList(b).map((build, i) => makeFighter(build, 1, i, summaries[1])),
  ];
  let now = 0;

  const other = (side: Side): Side => (side === 0 ? 1 : 0);
  const alive = (side: Side): Fighter[] => teams[side].filter((f) => !f.dead);
  /** The current target: the front-most living enemy. */
  const targetOf = (f: Fighter): Fighter | undefined => alive(other(f.side))[0];
  const defeated = (side: Side): boolean => alive(side).length === 0;
  const over = (): boolean => defeated(0) || defeated(1);
  const total = (side: Side): number => round1(teams[side].reduce((sum, f) => sum + Math.max(0, f.hp), 0));

  const log = (e: Omit<SimEvent, 't' | 'hp' | 'unitHp'>): void => {
    events.push({
      ...e,
      t: now,
      hp: [total(0), total(1)],
      unitHp: [teams[0].map((f) => round1(Math.max(0, f.hp))), teams[1].map((f) => round1(Math.max(0, f.hp)))],
    });
  };

  // ---------- stats ----------

  function stat(f: Fighter, key: StatKey): number {
    let value = f.stats[key];
    if (f.onOff) value += f.offSwing?.[key] ?? 0;
    for (const buff of f.buffs) if (buff.stat === key) value += buff.amount;
    const cap = CAPS[key];
    if (cap !== undefined) value = Math.min(value, cap);
    if (key === 'damageTaken') value = Math.max(value, DAMAGE_TAKEN_FLOOR);
    if (key === 'attackSpeed') {
      const chill = stacksOf(f, 'chill');
      value = Math.max(0.2, value * (1 - CHILL_SLOW * chill));
    }
    return value;
  }

  function attackInterval(f: Fighter): number {
    return Math.round(1000 / stat(f, 'attackSpeed'));
  }

  // ---------- damage and healing ----------

  function mitigate(target: Fighter, amount: number, type: DamageType, ignoreArmor: boolean, src?: Fighter): number {
    if (type === 'physical') {
      const pierce = src ? stat(src, 'armorPierce') / 100 : 0;
      return ignoreArmor ? amount : (amount * 100) / (100 + Math.max(0, stat(target, 'armor')) * (1 - pierce));
    }
    if (type === 'holy') return target.build.undead ? amount * HOLY_VS_UNDEAD : amount;
    const resistKey = `${type}Resist` as StatKey;
    return amount * (1 - stat(target, resistKey) / 100);
  }

  /** Applies damage and returns how much landed. `silent` skips the log (used for DoT ticks). */
  function dealDamage(
    src: Fighter,
    target: Fighter,
    raw: number,
    type: DamageType,
    label: string,
    opts: { ignoreArmor?: boolean; crit?: boolean; silent?: boolean } = {},
  ): number {
    if (target.dead || raw <= 0) return 0;
    let dealt = Math.max(0, mitigate(target, raw, type, opts.ignoreArmor ?? false, src) * (1 + stat(target, 'damageTaken') / 100));
    if (target.barrier > 0) {
      const soaked = Math.min(target.barrier, dealt);
      target.barrier -= soaked;
      dealt -= soaked;
      if (!opts.silent) log({ kind: 'absorb', side: target.side, unit: target.unit, amount: round1(soaked), label: 'Barrier' });
      if (dealt <= 0) return 0;
    }
    target.hp -= dealt;
    src.summary.damageBySource[label] = (src.summary.damageBySource[label] ?? 0) + dealt;
    if (!opts.silent) {
      log({
        kind: 'hit',
        side: src.side,
        unit: src.unit,
        target: target.side,
        targetUnit: target.unit,
        amount: round1(dealt),
        damageType: type,
        crit: opts.crit,
        label,
      });
    }
    afterHpChange(target);
    return dealt;
  }

  function heal(f: Fighter, amount: number, label: string): void {
    if (f.dead || amount <= 0 || f.rules.has('noHealing')) return;
    const healed = Math.min(amount, f.stats.maxHp - f.hp);
    if (healed <= 0) return;
    f.hp += healed;
    log({ kind: 'heal', side: f.side, unit: f.unit, amount: round1(healed), label });
  }

  function afterHpChange(f: Fighter): void {
    if (f.hp <= 0 && !f.dead) {
      f.hp = 0;
      f.dead = true;
      log({ kind: 'death', side: f.side, unit: f.unit, label: f.build.name });
      return;
    }
    const pct = (f.hp / f.stats.maxHp) * 100;
    for (const slot of f.triggers) {
      if (slot.trigger.when.on === 'belowHp' && !slot.fired && pct < slot.trigger.when.percent) {
        slot.fired = true;
        fire(f, slot, true);
      }
    }
  }

  // ---------- statuses ----------

  function applyStatus(src: Fighter, target: Fighter, status: StatusType, stacks: number, dpsPerStack?: number): void {
    if (target.dead || stacks <= 0) return;
    const immuneUntil = target.immunities.get(status);
    if (immuneUntil !== undefined && immuneUntil > now) {
      log({ kind: 'immune', side: target.side, unit: target.unit, status });
      return;
    }
    const rule = STATUS_RULES[status];
    const list = target.statuses.get(status) ?? [];
    const before = list.length;
    for (let i = 0; i < stacks; i++) list.push({ expiresAt: now + rule.durationMs, dps: dpsPerStack ?? rule.dps, source: src });
    // At the cap, the oldest stacks drop off to make room.
    while (list.length > rule.maxStacks) list.shift();
    target.statuses.set(status, list);
    const after = list.length;
    log({
      kind: 'status',
      side: src.side,
      unit: src.unit,
      target: target.side,
      targetUnit: target.unit,
      status,
      stacks: after,
      label: STATUS_LABEL[status],
    });

    dispatch(target, (w) => w.on === 'statusApplied' && w.status === status);
    const stacksNow = stacksOf(target, status);
    dispatch(target, (w) => w.on === 'statusStacks' && w.statuses.includes(status) && before < w.stacks && stacksNow >= w.stacks);
  }

  function tickStatuses(f: Fighter): void {
    for (const [status, list] of f.statuses) {
      const live = list.filter((stack) => stack.expiresAt > now);
      if (live.length === 0) {
        f.statuses.delete(status);
        continue;
      }
      f.statuses.set(status, live);
      const rule = STATUS_RULES[status];
      if (rule.dps <= 0 || !rule.damageType) continue;

      // Group stacks by who applied them, so damage credit and power go to the right fighter.
      const bySource = new Map<Fighter, number>();
      for (const stack of live) bySource.set(stack.source, (bySource.get(stack.source) ?? 0) + stack.dps);
      for (const [source, dps] of bySource) {
        let power = status === 'bleed' || status === 'burn' || status === 'poison' ? stat(source, `${status}Power`) : 0;
        if (status === 'burn' || status === 'poison') power += stat(source, 'elementalBonus');
        const raw = (dps * (1 + power / 100) * TICK_MS) / 1000;
        const dealt = dealDamage(source, f, raw, rule.damageType, STATUS_LABEL[status], { ignoreArmor: status === 'bleed', silent: true });
        f.dotPending.set(status, (f.dotPending.get(status) ?? 0) + dealt);
        if (f.dead) return;
      }
    }
    for (const [status, until] of f.immunities) if (until <= now) f.immunities.delete(status);
    f.buffs = f.buffs.filter((buff) => buff.expiresAt > now);
  }

  function flushDot(f: Fighter): void {
    for (const [status, amount] of f.dotPending) {
      if (amount > 0) {
        log({ kind: 'dot', side: other(f.side), target: f.side, targetUnit: f.unit, amount: round1(amount), status, label: STATUS_LABEL[status] });
      }
    }
    f.dotPending.clear();
  }

  // ---------- triggers ----------

  function dispatch(f: Fighter, match: (w: TriggerWhen) => boolean): void {
    for (const slot of f.triggers) {
      if (f.dead) return;
      if (match(slot.trigger.when)) fire(f, slot);
    }
  }

  /** `alreadyMarked` is set when the caller has marked a once-per-fight trigger as fired. */
  function fire(f: Fighter, slot: TriggerSlot, alreadyMarked = false): void {
    const once = slot.isRelic || slot.trigger.once === true;
    if (once && slot.fired && !alreadyMarked) return;

    // Hex Bone and friends: an enemy may cancel this trigger.
    if (slot.trigger.when.on !== 'enemyTrigger') {
      for (const enemy of alive(other(f.side))) {
        const canceller = enemy.triggers.find((s) => s.trigger.when.on === 'enemyTrigger' && !s.fired);
        if (canceller) {
          canceller.fired = true;
          markUsed(enemy, canceller);
          if (once) slot.fired = true;
          log({ kind: 'cancel', side: enemy.side, unit: enemy.unit, target: f.side, targetUnit: f.unit, label: `${canceller.source} cancelled ${slot.source}` });
          return;
        }
      }
    }

    if (once) slot.fired = true;
    markUsed(f, slot);
    log({ kind: slot.isRelic ? 'relic' : 'trigger', side: f.side, unit: f.unit, label: `${slot.source}: ${slot.trigger.text}` });

    const effect = slot.trigger.effect;
    const targets = (area: boolean | undefined): Fighter[] => {
      if (area) return alive(other(f.side));
      const t = targetOf(f);
      return t ? [t] : [];
    };
    switch (effect.do) {
      case 'damage': {
        const amount = boosted(f, effect.type, effect.amount);
        for (const t of targets(effect.area)) {
          const dealt = dealDamage(f, t, amount, effect.type, slot.source);
          if (effect.drain && dealt > 0) heal(f, (dealt * effect.drain) / 100, slot.source);
        }
        break;
      }
      case 'curse':
        for (const t of targets(effect.area)) {
          t.buffs.push({ stat: effect.stat, amount: -effect.amount, expiresAt: now + effect.seconds * 1000 });
          log({ kind: 'curse', side: f.side, unit: f.unit, target: t.side, targetUnit: t.unit, label: slot.source });
        }
        break;
      case 'barrier': {
        const amount = (f.stats.maxHp * effect.percent) / 100;
        if (amount > f.barrier) {
          f.barrier = amount;
          log({ kind: 'barrier', side: f.side, unit: f.unit, amount: round1(amount), label: slot.source });
        }
        break;
      }
      case 'applyStatus':
        for (const t of targets(effect.area)) applyStatus(f, t, effect.status, effect.stacks);
        break;
      case 'heal':
        heal(f, (f.stats.maxHp * effect.percent) / 100, slot.source);
        break;
      case 'buff':
        f.buffs.push({ stat: effect.stat, amount: effect.amount, expiresAt: now + effect.seconds * 1000 });
        break;
      case 'cleanse':
        for (const status of effect.statuses) f.statuses.delete(status);
        break;
      case 'immune':
        f.immunities.set(effect.status, now + effect.seconds * 1000);
        f.statuses.delete(effect.status);
        break;
      case 'reflectStun': {
        const stun = stacksOf(f, 'stun');
        const t = targetOf(f);
        if (stun > 0 && t) {
          f.statuses.delete('stun');
          applyStatus(f, t, 'stun', stun);
        }
        break;
      }
      case 'summon':
        if (effect.build) summon(f, effect.build, effect.count);
        break;
      case 'cancelEnemyTrigger':
        break; // Handled above, when an enemy fires.
    }
  }

  function summon(owner: Fighter, build: Build, count: number): void {
    for (let i = 0; i < count; i++) {
      const unit = makeFighter(build, owner.side, teams[owner.side].length, owner.summary);
      unit.nextAttackAt = now + attackInterval(unit);
      teams[owner.side].push(unit);
      owner.summary.units += 1;
      owner.summary.maxHp += unit.stats.maxHp;
      log({ kind: 'summon', side: owner.side, unit: unit.unit, label: build.name });
    }
  }

  function markUsed(f: Fighter, slot: TriggerSlot): void {
    if (slot.isRelic) {
      f.summary.relicsUsed.push(slot.source);
    } else {
      f.summary.triggersFired[slot.source] = (f.summary.triggersFired[slot.source] ?? 0) + 1;
    }
  }

  /** Elemental damage grows with the fighter's elemental bonus. */
  function boosted(f: Fighter, type: DamageType, amount: number): number {
    return ELEMENTS.has(type) ? amount * (1 + stat(f, 'elementalBonus') / 100) : amount;
  }

  // ---------- attacks ----------

  function attack(attacker: Fighter, defender: Fighter): void {
    log({ kind: 'attack', side: attacker.side, unit: attacker.unit, target: defender.side, targetUnit: defender.unit });

    if (!defender.rules.has('noDodge') && rng.chance(stat(defender, 'dodgeChance') / 100)) {
      log({ kind: 'dodge', side: defender.side, unit: defender.unit, target: attacker.side, targetUnit: attacker.unit });
      dispatch(defender, (w) => w.on === 'dodge');
      return;
    }
    if (!defender.rules.has('noBlock') && rng.chance(stat(defender, 'blockChance') / 100)) {
      log({ kind: 'block', side: defender.side, unit: defender.unit, target: attacker.side, targetUnit: attacker.unit });
      dispatch(defender, (w) => w.on === 'block');
      return;
    }

    const crit = !attacker.rules.has('noCrit') && rng.chance(stat(attacker, 'critChance') / 100);
    let base = rng.range(stat(attacker, 'minDamage'), stat(attacker, 'maxDamage'));
    base *= 1 + stat(attacker, 'damageBonus') / 100;
    if (crit) base *= stat(attacker, 'critMultiplier') / 100;

    // Cleave: the other enemies take a share of the raw hit (before the main target dies and the list shifts).
    const cleave = stat(attacker, 'cleave');
    const others = cleave > 0 ? alive(defender.side).filter((f) => f !== defender) : [];

    // Conversion: the weapon hit lands as an element (resisted as that element, boosted by elemental bonus).
    const into = CONVERT.find(([rule]) => attacker.rules.has(rule))?.[1];
    const hitType: DamageType = into ?? 'physical';
    const hitAmount = into ? boosted(attacker, into, base) : base;
    const ignoreArmor = attacker.rules.has('ignoreArmor');
    const physical = dealDamage(attacker, defender, hitAmount, hitType, 'Attack', { crit, ignoreArmor });
    for (const f of others) dealDamage(attacker, f, (hitAmount * cleave) / 100, hitType, 'Cleave', { ignoreArmor });
    if (into === 'fire' && physical > 0) applyStatus(attacker, defender, 'burn', 1, base * DOT_FROM_HIT);
    if (into === 'cold' && physical > 0) applyStatus(attacker, defender, 'chill', 1);
    if (into === 'poison' && physical > 0) applyStatus(attacker, defender, 'poison', 1, base * DOT_FROM_HIT);

    const lifeSteal = stat(attacker, 'lifeSteal');
    if (lifeSteal > 0) heal(attacker, (physical * lifeSteal) / 100, 'Life steal');

    // Burn and Poison stacks take the unboosted hit; the elemental bonus applies once, when they tick.
    const fireDmg = stat(attacker, 'fireDamage');
    if (fireDmg > 0) {
      const landed = dealDamage(attacker, defender, boosted(attacker, 'fire', fireDmg), 'fire', 'Fire damage');
      if (landed > 0) applyStatus(attacker, defender, 'burn', 1, fireDmg * DOT_FROM_HIT);
    }
    const cold = stat(attacker, 'coldDamage');
    if (cold > 0) {
      dealDamage(attacker, defender, boosted(attacker, 'cold', cold), 'cold', 'Cold damage');
      applyStatus(attacker, defender, 'chill', 1);
    }
    const lightning = stat(attacker, 'lightningDamage');
    if (lightning > 0) dealDamage(attacker, defender, boosted(attacker, 'lightning', lightning), 'lightning', 'Lightning damage');
    const poison = stat(attacker, 'poisonDamage');
    if (poison > 0) {
      dealDamage(attacker, defender, boosted(attacker, 'poison', poison), 'poison', 'Poison damage');
      applyStatus(attacker, defender, 'poison', 1, poison * DOT_FROM_HIT);
    }
    const holy = stat(attacker, 'holyDamage');
    if (holy > 0) dealDamage(attacker, defender, holy, 'holy', 'Holy damage');
    if (rng.chance(stat(attacker, 'bleedChance') / 100)) applyStatus(attacker, defender, 'bleed', 1);

    const thorns = stat(defender, 'thorns');
    if (thorns > 0 && !defender.dead) dealDamage(defender, attacker, thorns, 'physical', 'Thorns', { ignoreArmor: true });

    if (attacker.dead) return;
    attacker.hits += 1;
    const hits = attacker.hits;
    dispatch(attacker, (w) => w.on === 'hit' && hits % Math.max(1, w.every) === 0);
    if (crit) dispatch(attacker, (w) => w.on === 'crit');
  }

  // ---------- the fight ----------

  // Ranged fighters shoot while melee enemies close in: a melee fighter's first swing waits for the longest enemy reach.
  const reach = (side: Side): number => Math.max(0, ...teams[side].map((f) => stat(f, 'distance')));
  for (const f of [...teams[0], ...teams[1]]) {
    const closing = stat(f, 'distance') > 0 ? 0 : reach(other(f.side));
    f.nextAttackAt = attackInterval(f) + Math.round(closing * 1000);
  }
  for (const f of [...teams[0], ...teams[1]]) dispatch(f, (w) => w.on === 'fightStart');

  let suddenDeathAnnounced = false;
  for (let tick = 1; !over(); tick++) {
    now = tick * TICK_MS;
    // Alternate which side acts first each tick, so neither side has a built-in edge.
    // Units are read fresh each step, so summoned units join in.
    const sides: [Side, Side] = tick % 2 === 0 ? [0, 1] : [1, 0];
    const everyone = (): Fighter[] => [...alive(sides[0]), ...alive(sides[1])];

    for (const f of everyone()) if (!over() && !f.dead) tickStatuses(f);
    if (now % 500 === 0 || over()) for (const f of [...teams[0], ...teams[1]]) flushDot(f);

    for (const f of everyone()) {
      if (over()) break;
      if (f.dead) continue;
      dispatch(f, (w) => w.on === 'every' && everyDue(w, now));
    }

    for (const f of everyone()) {
      if (over()) break;
      if (f.dead || stacksOf(f, 'stun') > 0) continue;
      if (now >= f.nextAttackAt) {
        const target = targetOf(f);
        f.onOff = f.offSwing !== undefined && f.swings % 2 === 1;
        if (target) attack(f, target);
        f.swings++;
        // The wait before the next swing is that weapon's.
        f.onOff = f.offSwing !== undefined && f.swings % 2 === 1;
        f.nextAttackAt = now + attackInterval(f);
        f.onOff = false;
      }
    }

    // Regeneration (or a Corrupted item's drain), once a second.
    if (now % 1000 === 0) {
      for (const f of everyone()) {
        if (over() || f.dead) continue;
        const regen = stat(f, 'lifeRegen');
        if (regen > 0) heal(f, (f.stats.maxHp * regen) / 100, 'Regeneration');
        else if (regen < 0) {
          const credit = targetOf(f);
          if (credit) dealDamage(credit, f, (f.stats.maxHp * -regen) / 100, 'physical', 'Life drain', { ignoreArmor: true });
        }
      }
    }

    if (!over() && now >= SUDDEN_DEATH_MS) {
      if (!suddenDeathAnnounced) {
        suddenDeathAnnounced = true;
        log({ kind: 'suddenDeath', side: 0, label: 'Sudden Death' });
      }
      if ((now - SUDDEN_DEATH_MS) % 1000 === 0 && now > SUDDEN_DEATH_MS) {
        const seconds = (now - SUDDEN_DEATH_MS) / 1000;
        for (const f of everyone()) {
          const credit = targetOf(f);
          if (f.dead || !credit) continue;
          const amount = (f.stats.maxHp * SUDDEN_DEATH_STEP_PCT * seconds) / 100;
          dealDamage(credit, f, amount, 'physical', 'Sudden Death', { ignoreArmor: true });
        }
      }
    }

    if (now >= MAX_FIGHT_MS) break;
  }

  for (const side of [0, 1] as const) {
    const summary = summaries[side];
    summary.finalHp = total(side);
    for (const key of Object.keys(summary.damageBySource)) {
      summary.damageBySource[key] = round1(summary.damageBySource[key] ?? 0);
    }
  }

  return {
    winner: decideWinner(),
    durationMs: now,
    seed,
    events,
    summary: summaries,
  };

  function decideWinner(): Side | null {
    const down0 = defeated(0);
    const down1 = defeated(1);
    if (down0 && down1) return null;
    if (down1) return 0;
    if (down0) return 1;
    const p0 = total(0) / summaries[0].maxHp;
    const p1 = total(1) / summaries[1].maxHp;
    if (p0 === p1) return null;
    return p0 > p1 ? 0 : 1;
  }
}

/** Whether an "every N seconds" trigger is due at this moment. */
function everyDue(w: TriggerWhen, now: number): boolean {
  if (w.on !== 'every') return false;
  const period = Math.max(TICK_MS, Math.round(w.seconds * 1000));
  const start = Math.round((w.after ?? 0) * 1000);
  return now > start && (now - start) % period === 0;
}

function toList(team: Team): Build[] {
  const list = Array.isArray(team) ? team : [team];
  if (list.length === 0) throw new Error('A side needs at least one fighter');
  return list;
}

function makeSummary(builds: Build[]): FighterSummary {
  const first = builds[0]!;
  const sameName = builds.every((b) => b.name === first.name);
  const name = builds.length === 1 ? first.name : sameName ? `${first.name} ×${builds.length}` : builds.map((b) => b.name).join(' + ');
  const maxHp = builds.reduce((sum, b) => sum + computeStats(b).maxHp, 0);
  return { name, units: builds.length, finalHp: maxHp, maxHp, damageBySource: {}, triggersFired: {}, relicsUsed: [] };
}

function makeFighter(build: Build, side: Side, unit: number, summary: FighterSummary): Fighter {
  const stats = computeStats(build);
  const triggers: TriggerSlot[] = [];
  for (const item of build.items) {
    for (const trigger of item.triggers ?? []) {
      triggers.push({ trigger, source: item.name, isRelic: false, fired: false });
    }
  }
  for (const relic of build.relics.slice(0, 3)) {
    triggers.push({ trigger: relic.trigger, source: relic.name, isRelic: true, fired: false });
  }
  return {
    side,
    unit,
    build,
    stats,
    hp: stats.maxHp,
    nextAttackAt: 0,
    hits: 0,
    statuses: new Map(),
    immunities: new Map(),
    buffs: [],
    triggers,
    dotPending: new Map(),
    barrier: 0,
    offSwing: offHandSwing(build),
    swings: 0,
    onOff: false,
    rules: new Set(build.items.flatMap((item) => item.rules ?? [])),
    dead: false,
    summary,
  };
}

function stacksOf(f: Fighter, status: StatusType): number {
  return f.statuses.get(status)?.length ?? 0;
}

function round1(n: number): number {
  return Math.round(n * 10) / 10;
}
