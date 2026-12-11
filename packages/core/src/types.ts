/** Damage types. Physical is reduced by armor; the elements by resistances; holy by nothing (and it sears the undead). */
export type DamageType = 'physical' | 'fire' | 'cold' | 'lightning' | 'poison' | 'holy';

/** Effects that sit on a fighter over time. */
export type StatusType = 'bleed' | 'burn' | 'poison' | 'chill' | 'stun';

/** Build tags, used for synergies and the build summary. */
export type Tag =
  | 'fire'
  | 'cold'
  | 'lightning'
  | 'poison'
  | 'bleed'
  | 'thorns'
  | 'block'
  | 'speed'
  | 'crit'
  | 'area'
  | 'holy'
  | 'ranged'
  | 'curse';

export type Rarity = 'common' | 'magic' | 'rare' | 'set' | 'unique' | 'corrupted';

export type Slot =
  | 'skill'
  /** Charms sit in the backpack and work from there; they are never equipped. */
  | 'charm'
  | 'helm'
  | 'amulet'
  | 'armor'
  | 'mainHand'
  | 'offHand'
  | 'gloves'
  | 'belt'
  | 'boots'
  | 'ring';

/**
 * A fighter's numbers. Percentages are written as whole numbers
 * (critChance 5 = 5%, critMultiplier 150 = 150% damage on a crit).
 */
export interface Stats {
  maxHp: number;
  armor: number;
  /** Attacks per second. */
  attackSpeed: number;
  minDamage: number;
  maxDamage: number;
  critChance: number;
  critMultiplier: number;
  blockChance: number;
  dodgeChance: number;
  /** Flat physical damage dealt back to an attacker on every hit taken. */
  thorns: number;
  /** % of physical damage dealt that heals the attacker. */
  lifeSteal: number;
  /** Flat elemental damage added to every hit. */
  fireDamage: number;
  coldDamage: number;
  lightningDamage: number;
  poisonDamage: number;
  /** Flat holy damage added to every hit. No resistance stops it; the undead take 50% more. */
  holyDamage: number;
  /** % increased fire, cold, lightning and poison damage: added to hits, from skills and items, and their Burn and Poison. */
  elementalBonus: number;
  /** Seconds a ranged fighter shoots freely at the start of a fight before a melee enemy closes in. 0 = melee. */
  distance: number;
  /** % chance per hit to apply one Bleed stack. */
  bleedChance: number;
  /** % increased physical attack damage. */
  damageBonus: number;
  /** % of each attack's physical damage also dealt to every other enemy (packs). */
  cleave: number;
  /** % increased damage from Bleed, Burn and Poison this fighter applies. */
  bleedPower: number;
  burnPower: number;
  poisonPower: number;
  fireResist: number;
  coldResist: number;
  lightningResist: number;
  poisonResist: number;
  /** % increased maximum life (negative: less). */
  lifeBonus: number;
  /** % more damage taken from every source (negative: less; never below -40). */
  damageTaken: number;
  /** % of maximum life regained each second (negative: life drains away instead). */
  lifeRegen: number;
  /** % of the target's armor that this fighter's physical damage ignores (the Reaver's and the Huntress's trait). */
  armorPierce: number;
}

export type StatKey = keyof Stats;

/**
 * Rules an item can bend (uniques and Corrupted items). `noHealing`: nothing heals this fighter (life steal,
 * drain, heals, regeneration). `noBlock` / `noDodge`: it never blocks / dodges. `noCrit`: its attacks never
 * crit. `ignoreArmor`: its attacks ignore the target's armor. `convert*`: its attacks deal that element
 * instead of physical damage (resisted as that element, with the element's status: Burn, Chill, Poison).
 */
export type Rule =
  | 'noHealing'
  | 'noBlock'
  | 'noDodge'
  | 'noCrit'
  | 'ignoreArmor'
  | 'convertFire'
  | 'convertCold'
  | 'convertLightning'
  | 'convertPoison'
  | 'convertHoly';

/** When a trigger fires. */
export type TriggerWhen =
  | { on: 'fightStart' }
  /** Every N seconds, starting N seconds into the fight (or N seconds after `after`). */
  | { on: 'every'; seconds: number; after?: number }
  /** Every Nth successful hit this fighter lands (every: 1 = every hit). */
  | { on: 'hit'; every: number }
  | { on: 'crit' }
  | { on: 'block' }
  /** When this fighter dodges an attack. */
  | { on: 'dodge' }
  /** Once per fight, the first time this fighter's HP drops below the percent. */
  | { on: 'belowHp'; percent: number }
  /** When any of these statuses on this fighter reaches the number of stacks. */
  | { on: 'statusStacks'; statuses: StatusType[]; stacks: number }
  /** When a status is applied to this fighter. */
  | { on: 'statusApplied'; status: StatusType }
  /** When the enemy fires any trigger (used by Hex Bone). */
  | { on: 'enemyTrigger' };

/**
 * What a trigger does. Damage and statuses go to the current target,
 * or to every enemy when `area` is set (useful against packs).
 */
export type TriggerEffect =
  /** `drain`: % of the damage dealt heals the fighter. */
  | { do: 'damage'; type: DamageType; amount: number; area?: boolean; drain?: number }
  | { do: 'applyStatus'; status: StatusType; stacks: number; area?: boolean }
  | { do: 'heal'; percent: number }
  | { do: 'buff'; stat: StatKey; amount: number; seconds: number }
  /** Lowers the target's stat (or every enemy's, with `area`) for a while. `amount` is how much it drops. */
  | { do: 'curse'; stat: StatKey; amount: number; seconds: number; area?: boolean }
  /** A shield worth `percent` of max HP that takes damage before life does. A new barrier replaces a weaker one. */
  | { do: 'barrier'; percent: number }
  | { do: 'cleanse'; statuses: StatusType[] }
  | { do: 'immune'; status: StatusType; seconds: number }
  | { do: 'cancelEnemyTrigger' }
  | { do: 'reflectStun' }
  /** Adds monsters to this fighter's side. `build` is filled in from `monster` when content loads. */
  | { do: 'summon'; monster: string; count: number; build?: Build };

export interface Trigger {
  when: TriggerWhen;
  effect: TriggerEffect;
  /** Fires at most once per fight. Relics are always once. */
  once?: boolean;
  /** The line shown in tooltips and the combat log. */
  text: string;
}

export interface Item {
  id: string;
  /** The base an item was made from (for its look); the simulation never reads it. */
  baseId?: string;
  name: string;
  slot: Slot;
  rarity: Rarity;
  levelReq: number;
  tags: Tag[];
  stats: Partial<Stats>;
  triggers?: Trigger[];
  /** Rules it bends (see Rule). */
  rules?: Rule[];
  /** Extra ranks for the wearer's learned skills, by tree id ("bloodlust", "fire"…) or "all". */
  plusSkills?: Record<string, number>;
  /** Fixed designs (uniques, set pieces, Corrupted): the base it is made on, for its damage, size, look and class. */
  base?: string;
  /** Set pieces: the set's id in data/sets.json. */
  set?: string;
  /** Fixed designs for one class only (on top of a class-only base's own limit). */
  classes?: string[];
  /** A one-handed weapon held in the off-hand (Reaver and Shadowblade): swings alternate between the
   *  hands, and its damage, attack speed and Enhanced Damage count only on its own swings. */
  offHandWeapon?: boolean;
}

/** A single-use relic. Consumed when it fires; gone for the rest of the run. */
export interface Relic {
  id: string;
  name: string;
  trigger: Trigger;
}

/** Everything the simulation needs to know about one side of a fight. */
export interface Build {
  name: string;
  classId: string;
  level: number;
  base: Stats;
  items: Item[];
  /** At most 3 relic slots. */
  relics: Relic[];
  /** Skill ranks by skill id. Compiled into the build's items by content.playerBuild. */
  skills?: Record<string, number>;
  /** The monster this build is (its sprite), even when a unique gives it another name. */
  monsterId?: string;
  /** A champion's or unique's modifier glow, as a hex colour. */
  aura?: string;
  /** Undead monsters take 50% more holy damage. */
  undead?: boolean;
  /** A hero's skin (online cosmetic, data/skins.json): which sprites show them. Fights ignore it. */
  skin?: string;
  /** A hero's armour dye (online cosmetic, data/shop.json): a colour filter on their sprites. Fights ignore it. */
  dye?: string;
}

export type EventKind =
  | 'attack'
  | 'dodge'
  | 'block'
  | 'hit'
  | 'dot'
  | 'heal'
  | 'barrier'
  | 'absorb'
  | 'curse'
  | 'status'
  | 'immune'
  | 'trigger'
  | 'relic'
  | 'cancel'
  | 'suddenDeath'
  | 'summon'
  | 'death';

/** One entry in the fight log. The client replays these; the summary reads them. */
export interface SimEvent {
  /** Milliseconds since the fight started. */
  t: number;
  kind: EventKind;
  /** The side the event belongs to (0 = player, 1 = opponents). */
  side: 0 | 1;
  /** Which unit on that side acted (packs have several). Omitted for side-wide events. */
  unit?: number;
  target?: 0 | 1;
  targetUnit?: number;
  amount?: number;
  crit?: boolean;
  damageType?: DamageType;
  status?: StatusType;
  stacks?: number;
  label?: string;
  /** Each side's total HP right after the event. */
  hp: [number, number];
  /** Each unit's HP right after the event, per side. */
  unitHp: [number[], number[]];
}

export interface FighterSummary {
  /** The side's name; a pack reads like "Fallen Runt ×3". */
  name: string;
  /** How many units fought on this side, including any summoned mid-fight. */
  units: number;
  finalHp: number;
  maxHp: number;
  /** Damage dealt, by source ("Attack", "Fire damage", "Bleed", an item's trigger…). */
  damageBySource: Record<string, number>;
  /** How many times each item trigger fired. */
  triggersFired: Record<string, number>;
  relicsUsed: string[];
}

export interface FightResult {
  /** 0 or 1, or null for a draw. */
  winner: 0 | 1 | null;
  durationMs: number;
  seed: number;
  events: SimEvent[];
  summary: [FighterSummary, FighterSummary];
}
