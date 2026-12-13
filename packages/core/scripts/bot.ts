/**
 * A simple bot that plays complete runs, used by `npm run autoplay` and by the
 * difficulty tests.
 *
 * The bot is deliberately ordinary: brightest chest, equip anything that scores
 * higher, slot the first three relics, follow a fixed skill plan. A thoughtful
 * player should beat it, so its results show the floor of the difficulty curve.
 * It pays the Seer to identify, sells what it doesn't need, sockets runes into
 * socketed white items, keeps charms, and gambles when it has gold to spare.
 * Junk gear goes to the Seer's Empower (weapon first, then armor and the rest)
 * until those items are maxed, then gets sold. It never uses Absorb and doesn't
 * know runeword recipes.
 */
import { applyScroll, gamble, gamblePrice, identify, identifyPrice, scrollPreview, sell } from '../src/camp.js';
import { EQUIP_SLOTS, equippedGear, fitsBeside, slotsForGear, type EquipSlot } from '../src/inventory.js';
import { ITEMS } from '../src/content.js';
import { gearStats, type GearInstance } from '../src/items.js';
import { equipItem, fightRound, learnSkill, newRun, openChest, skillPointsLeft, slotRelics, socket, type RunState } from '../src/run.js';
import { WEAPON_LOCAL } from '../src/stats.js';
import type { StatKey } from '../src/types.js';


const WEIGHTS: Partial<Record<StatKey, number>> = {
  minDamage: 2, maxDamage: 2, attackSpeed: 40, armor: 0.4, maxHp: 0.35, critChance: 1.5, critMultiplier: 0.3,
  blockChance: 2, dodgeChance: 2, thorns: 2, lifeSteal: 3, fireDamage: 2.5, coldDamage: 2.5, lightningDamage: 2,
  poisonDamage: 2.5, bleedChance: 1, damageBonus: 1, cleave: 0.4, fireResist: 0.3, coldResist: 0.3,
  lightningResist: 0.3, poisonResist: 0.3, holyDamage: 2, elementalBonus: 0.3, bleedPower: 0.2, burnPower: 0.2, poisonPower: 0.2,
  // Phase 4 stats: % life, % damage taken (negative is good), life per second (negative drains).
  lifeBonus: 3, damageTaken: -4, lifeRegen: 30, armorPierce: 0.5,
};

/** What a broken rule costs (Corrupted items), in score points. Conversions and ignore-armor are upside. */
const RULE_SCORE: Record<string, number> = { noHealing: -12, noBlock: -6, noDodge: -6, noCrit: -10, ignoreArmor: 10 };
/** A skill rank from gear, per tree it lifts (a run's points are spread over about two trees). */
const SKILL_RANK_SCORE = 10;

/** What each class cares about beyond the shared weights (casters live on elemental damage, the Templar on holy). */
const CLASS_WEIGHTS: Record<string, Partial<Record<StatKey, number>>> = {
  huntress: { distance: 6, poisonDamage: 3 },
  pyromancer: { minDamage: 0.6, maxDamage: 0.6, distance: 6, elementalBonus: 1.5, fireDamage: 3, coldDamage: 3, lightningDamage: 3 },
  gravecaller: { minDamage: 1, maxDamage: 1, distance: 6, elementalBonus: 1.2, poisonDamage: 3, poisonPower: 0.4 },
  templar: { holyDamage: 3, blockChance: 2.5 },
  shadowblade: { critChance: 2, elementalBonus: 0.8 },
};

let weights: Partial<Record<StatKey, number>> = WEIGHTS;

/** The score a class's bot gives a piece of gear (for tuning scripts). */
export function scoreFor(classId: string, gear: GearInstance): number {
  const saved = weights;
  weights = { ...WEIGHTS, ...CLASS_WEIGHTS[classId] };
  const s = score(gear);
  weights = saved;
  return s;
}

/** A one-handed weapon held in the off-hand: its other bonuses count in full, but its own damage,
 *  speed and Enhanced Damage replace the main weapon's on every other swing only. */
function offHandScore(gear: GearInstance, main: GearInstance | undefined): number {
  const own = gearStats(gear);
  const theirs = main ? gearStats(main) : {};
  let total = score(gear);
  for (const key of WEAPON_LOCAL) {
    const w = weights[key] ?? 0;
    total -= w * (own[key] ?? 0);
    total += 0.5 * w * ((own[key] ?? 0) - (theirs[key] ?? 0));
  }
  return total;
}

function slotScore(gear: GearInstance | undefined, slot: EquipSlot, run: RunState): number {
  if (!gear) return 0;
  return slot === 'offHand' && gear.slot === 'mainHand' ? offHandScore(gear, run.inventory.equipped.mainHand) : score(gear);
}

function score(gear: GearInstance | undefined): number {
  if (!gear) return 0;
  const stats = gearStats(gear);
  let total = 0;
  for (const [key, value] of Object.entries(stats) as [StatKey, number][]) total += (weights[key] ?? 0) * value;
  total += gear.affixes.filter((a) => a.trigger).length * 8;
  const fixed = gear.fixedId ? ITEMS[gear.fixedId] : undefined;
  if (fixed && gear.identified) {
    for (const rule of fixed.rules ?? []) total += RULE_SCORE[rule] ?? 0;
    for (const [tree, n] of Object.entries(fixed.plusSkills ?? {})) total += n * SKILL_RANK_SCORE * (tree === 'all' ? 2 : 1);
  }
  return total;
}

/** Skill plans by class: a point goes to each listed skill in turn (repeat a skill to rank it up). */
export const CLASS_PLANS: Record<string, Record<string, string[]>> = {
  reaver: {} as Record<string, string[]>,
  huntress: {
    archery: ['precision', 'quick_draw', 'multishot', 'keen_eye', 'precision', 'long_shot', 'strafe', 'piercing_arrow', 'guided_arrow', 'deadeye', 'arrow_storm', 'multishot', 'strafe'],
    venom: ['poison_tips', 'toxic_coat', 'envenom', 'plague_javelin', 'poison_tips', 'lingering_venom', 'noxious_cloud', 'weakening_toxin', 'blight', 'venom_mastery', 'rot', 'plague_javelin'],
    wilds: ['evasion', 'hide_armor', 'fleet_foot', 'snare_trap', 'evasion', 'counter_shot', 'hunters_mark', 'second_skin', 'wild_instinct', 'predator', 'mend_wounds', 'counter_shot'],
  },
  pyromancer: {
    fire: ['fire_bolt', 'kindling', 'fireball', 'immolate', 'fire_bolt', 'fire_mastery', 'inferno', 'combust', 'meteor', 'pyre', 'hellfire', 'fireball'],
    frost: ['ice_bolt', 'frost_armor', 'ice_blast', 'mana_shield', 'ice_bolt', 'cold_mastery', 'glacial_spike', 'ice_barrier', 'blizzard', 'arcane_ward', 'ice_blast', 'mana_shield'],
    storm: ['charged_bolt', 'static', 'chain_lightning', 'telekinesis', 'charged_bolt', 'thunder_storm', 'energy', 'conductivity', 'nova', 'lightning_mastery', 'storm_surge', 'chain_lightning'],
  },
  gravecaller: {
    bone: ['bone_shards', 'bone_armor', 'bone_spear', 'bone_wall', 'bone_shards', 'teeth', 'marrow', 'bone_prison', 'bone_spirit', 'bone_mastery', 'ossuary', 'bone_spear'],
    curses: ['amplify_damage', 'life_tap', 'weaken', 'life_tap', 'iron_maiden', 'lower_resist', 'decrepify', 'life_tap', 'soul_harvest', 'curse_mastery', 'dim_vision', 'terror'],
    plague: ['corpse_venom', 'deathly_air', 'poison_explosion', 'grave_rot', 'corpse_venom', 'poison_nova', 'miasma', 'blood_pact', 'corpse_explosion', 'pestilence', 'leech', 'poison_explosion'],
  },
  templar: {
    devotion: ['smite', 'might', 'holy_bolt', 'zeal', 'smite', 'holy_fire', 'blessed_hammer', 'conviction', 'fist_of_heavens', 'sanctity', 'fanaticism', 'holy_bolt'],
    bulwark: ['shield_training', 'faith', 'shield_bash', 'holy_shield', 'shield_training', 'vengeance', 'defiance', 'prayer', 'aegis', 'sanctuary', 'salvation', 'vengeance'],
    retribution: ['thorns_aura', 'warding', 'spiked_mail', 'cleansing', 'thorns_aura', 'penance', 'meditation', 'redemption', 'martyrdom', 'hallowed_ground', 'unyielding', 'spiked_mail'],
  },
  shadowblade: {
    assassination: ['claw_mastery', 'tiger_strike', 'dragon_claw', 'blade_fury', 'claw_mastery', 'lethality', 'phoenix_strike', 'venom', 'death_blossom', 'ambush', 'shadow_strike', 'dragon_claw'],
    shadows: ['fade', 'burst_of_speed', 'weapon_block', 'cloak_of_shadows', 'fade', 'riposte', 'quickness', 'mind_blast', 'shadow_master', 'vanish', 'smoke_screen', 'riposte'],
    traps: ['fire_blast', 'shock_web', 'wake_of_fire', 'charged_sentry', 'trap_mastery', 'inferno_sentry', 'lightning_sentry', 'blade_sentinel', 'death_sentry', 'wake_of_inferno', 'fire_blast', 'shock_web'],
  },
};

/** The Reaver's plans (the difficulty tests run these). */
export const PLANS: Record<string, string[]> = {
  bleed: ['rend', 'frenzy', 'lacerate', 'rend', 'feast', 'hemorrhage', 'whirling_blades', 'open_wounds', 'exsanguinate', 'hemorrhage', 'rend', 'lacerate'],
  warlord: ['brute_force', 'battle_cry', 'crushing_blow', 'brute_force', 'shout', 'mighty_swing', 'war_drums', 'mighty_swing', 'earthshaker', 'berserk', 'brute_force', 'crushing_blow'],
  ironhide: ['toughness', 'shield_mastery', 'spikes', 'iron_skin', 'toughness', 'retaliate', 'second_wind', 'resilience', 'bulwark', 'barbed_hide', 'retaliate', 'spikes'],
};
CLASS_PLANS.reaver = PLANS;

function spendPoints(run: RunState, plan: string[]): void {
  for (const skill of plan) {
    if (skillPointsLeft(run) <= 0) return;
    const have = run.skills[skill] ?? 0;
    const planned = plan.filter((s) => s === skill).length;
    if (have < planned) learnSkill(run, skill);
  }
  // Leftover points: the Reaver's go to toughness first; other classes keep ranking up their plan's skills.
  const fallbacks = run.classId === 'reaver' ? ['toughness', 'iron_skin', 'brute_force', 'frenzy', 'rend'] : [...new Set(plan)];
  for (const fallback of fallbacks) {
    while (skillPointsLeft(run) > 0 && learnSkill(run, fallback).ok);
  }
}

function manageGear(run: RunState): void {
  // Pay the Seer: worn items first, then backpack items usable now, cheapest first.
  const unknown = [
    ...equippedGear(run.inventory),
    ...run.inventory.backpack.map((p) => p.loot).filter((l): l is GearInstance => l.kind === 'gear' && l.levelReq <= run.level),
  ].filter((g) => !g.identified);
  for (const g of unknown) if (run.gold >= identifyPrice(g)) identify(run, g.uid);

  // Each swap must raise the total score, and a cap guards against any cycle.
  let improved = true;
  for (let pass = 0; improved && pass < 30; pass++) {
    improved = false;
    const candidates = run.inventory.backpack
      .map((p) => p.loot)
      .filter((l): l is GearInstance => l.kind === 'gear' && l.levelReq <= run.level);
    for (const gear of candidates) {
      const slots: EquipSlot[] = slotsForGear(gear, run.classId);
      for (const slot of slots) {
        let current = slotScore(run.inventory.equipped[slot], slot, run);
        const off = run.inventory.equipped.offHand;
        const main = run.inventory.equipped.mainHand;
        if (gear.twoHanded && off && !fitsBeside(gear, off)) current += score(off);
        // An off-hand pushes out a two-handed weapon (unless it's a quiver beside a bow), so count the weapon it would cost.
        if (slot === 'offHand' && main && !fitsBeside(main, gear)) current += score(main);
        if (slotScore(gear, slot, run) > current + 0.5 && equipItem(run, gear.uid, slot).ok) {
          improved = true;
          break;
        }
      }
      if (improved) break;
    }
  }
  // Socket runes into worn white items that have room.
  for (const p of [...run.inventory.backpack]) {
    if (p.loot.kind !== 'rune') continue;
    const worn = equippedGear(run.inventory).filter((g) => (g.runes?.length ?? 0) < g.sockets && !g.runeword);
    const host = worn.find((g) => g.rarity === 'common') ?? worn[0];
    if (host) socket(run, host.uid, p.loot.uid);
  }
  // Sell gear that is usable now but worse than what's worn (keep charms, and items for later levels).
  for (const p of [...run.inventory.backpack]) {
    const l = p.loot;
    if (l.kind !== 'gear' || l.slot === 'charm' || l.levelReq > run.level) continue;
    const slots: EquipSlot[] = slotsForGear(l, run.classId);
    if (!slots.every((s) => EQUIP_SLOTS.includes(s) && slotScore(run.inventory.equipped[s], s, run) >= slotScore(l, s, run))) continue;
    sell(run, l.uid);
  }
  // Read Empower scrolls onto worn gear while the odds are good (80% or better); sell the rest.
  for (const p of [...run.inventory.backpack]) {
    if (p.loot.kind !== 'scroll') continue;
    const uid = p.loot.uid;
    const options = EMPOWER_ORDER.flatMap((s) => {
      const g = run.inventory.equipped[s];
      const preview = g ? scrollPreview(run, uid, g.uid) : 'none';
      return typeof preview === 'string' || !g ? [] : [{ g, ...preview }];
    });
    const best = options.filter((o) => o.chance >= 0.8).sort((a, b) => b.chance - a.chance || a.g.empower - b.g.empower)[0];
    if (best) applyScroll(run, uid, best.g.uid);
    else sell(run, uid);
  }
  // Gamble for the weakest slot when there's gold to spare.
  if (run.gold >= 2 * gamblePrice(run.level)) {
    const weakest = (['helm', 'armor', 'gloves', 'belt', 'boots', 'amulet'] as const).reduce((a, b) =>
      score(run.inventory.equipped[a]) <= score(run.inventory.equipped[b]) ? a : b,
    );
    gamble(run, weakest);
  }
  const relics = run.inventory.backpack.filter((p) => p.loot.kind === 'relic').map((p) => p.loot);
  relics.sort((a, b) => (a.name === 'Vial of Mending' ? -1 : 0) - (b.name === 'Vial of Mending' ? -1 : 0));
  slotRelics(run, relics.slice(0, 3).map((r) => r.uid));
}

/** The order an ordinary player reads Empower scrolls onto worn gear. */
const EMPOWER_ORDER: EquipSlot[] = ['mainHand', 'armor', 'helm', 'offHand', 'gloves', 'boots', 'belt', 'amulet', 'ring1', 'ring2'];

function brightest(run: RunState): number {
  let best = 0;
  run.chests.forEach((c, i) => {
    if (c.sparkle > (run.chests[best]?.sparkle ?? 0)) best = i;
  });
  return best;
}

export interface Outcome {
  /** The furthest round fought. */
  reached: number;
  /** Beat the first cycle's King (the old "crowned"). */
  crowned: boolean;
  /** Kings dethroned over the whole run. */
  crowns: number;
  /** The first cycle's zones. */
  zones: { outer: string; depths: string };
  /** Every fight of the run, in order. */
  history: { round: number; opponent: string; won: boolean }[];
  /** wins[r] = round r+1 was won (rounds of every cycle). */
  wins: boolean[];
}

/** Runs are endless; this caps a bot run so a broken balance can't loop forever. */
const MAX_FIGHTS = 400;

export function play(seed: number, plan: string[], classId = 'reaver', beforeFight?: (run: RunState) => void, options: { hardcore?: boolean; stones?: number; fortune?: number; rerolls?: number } = {}): Outcome {
  weights = { ...WEIGHTS, ...CLASS_WEIGHTS[classId] };
  const run = newRun(seed, classId, { hardcore: options.hardcore, fortune: options.fortune, rerolls: options.rerolls });
  if (options.stones) run.soulStones = options.stones;
  const zones = { ...run.zones };
  openChest(run, brightest(run));
  const wins: boolean[] = [];
  for (let guard = 0; guard < MAX_FIGHTS && run.phase !== 'ended'; guard++) {
    if (run.phase === 'loot') openChest(run, brightest(run));
    spendPoints(run, plan);
    manageGear(run);
    beforeFight?.(run);
    const out = fightRound(run);
    if (out.ok && out.record.won) wins[out.record.round - 1] = true;
  }
  return { reached: Math.max(...run.history.map((h) => h.round)), crowned: run.crowns > 0, crowns: run.crowns, wins, zones, history: run.history };
}

