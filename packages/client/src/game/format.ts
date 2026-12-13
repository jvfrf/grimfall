/**
 * Text for the game's screens: stat lines, rarity colors and item tooltips,
 * written in the D2 manner (white base properties, blue magic properties,
 * red for what you can't use yet).
 */
import {
  BASES,
  CLASSES,
  ITEMS,
  SETS,
  SKILL_TREES,
  RELICS,
  RUNES,
  RUNEWORDS,
  SCROLLS,
  gearStats,
  gearToItem,
  leavesOffHand,
  socketCategory,
  type EquipSlot,
  type GearInstance,
  type Loot,
  type Rarity,
  type Rule,
  type SetBonus,
  type Slot,
  type StatKey,
  type Stats,
} from '@grimfall/core';

export function esc(text: string | number): string {
  return String(text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c] ?? c);
}

export const RARITY_LABEL: Record<Rarity, string> = {
  common: 'Common',
  magic: 'Magic',
  rare: 'Rare',
  set: 'Set',
  unique: 'Unique',
  corrupted: 'Corrupted',
};

export const SLOT_LABEL: Record<Slot | EquipSlot, string> = {
  mainHand: 'Weapon',
  offHand: 'Shield',
  helm: 'Helm',
  armor: 'Body Armor',
  gloves: 'Gloves',
  belt: 'Belt',
  boots: 'Boots',
  ring: 'Ring',
  ring1: 'Ring',
  ring2: 'Ring',
  amulet: 'Amulet',
  charm: 'Charm',
  skill: 'Skill',
};

/** The CSS class that colors an item's name. Runewords show in gold like D2. */
export function lootClass(loot: Loot): string {
  if (loot.kind === 'relic') return 'r-relic';
  if (loot.kind === 'rune') return 'r-rune';
  if (loot.kind === 'scroll') return `r-scroll r-${loot.family}`;
  if (loot.runeword && loot.rarity === 'common') return 'r-runeword'; // a magic, rare, set or unique runeword keeps its colour
  return `r-${loot.rarity}`;
}

const pct = (v: number): string => `${v}%`;
const signed = (v: number): string => (v >= 0 ? `+${v}` : `${v}`);

/** One line per stat, D2 style. Min and max damage are shown together. */
const STAT_TEXT: Partial<Record<StatKey, (v: number) => string>> = {
  maxHp: (v) => `${signed(v)} to Life`,
  armor: (v) => `${signed(v)} Armor`,
  attackSpeed: (v) => `${signed(Math.round(v * 100) / 100)} Attacks per Second`,
  critChance: (v) => `${signed(v)}% Critical Strike Chance`,
  critMultiplier: (v) => `${signed(v)}% Critical Strike Damage`,
  blockChance: (v) => `${signed(v)}% Chance to Block`,
  dodgeChance: (v) => `${signed(v)}% Chance to Dodge`,
  thorns: (v) => `Attacker Takes Damage of ${v}`,
  lifeSteal: (v) => `${pct(v)} Life Stolen per Hit`,
  fireDamage: (v) => `Adds ${v} Fire Damage`,
  coldDamage: (v) => `Adds ${v} Cold Damage`,
  lightningDamage: (v) => `Adds ${v} Lightning Damage`,
  poisonDamage: (v) => `Adds ${v} Poison Damage`,
  holyDamage: (v) => `Adds ${v} Holy Damage`,
  elementalBonus: (v) => `${signed(v)}% to Elemental Damage`,
  distance: (v) => `Range: ${v} seconds of free attacks`,
  bleedChance: (v) => `${pct(v)} Chance to Cause Bleed`,
  damageBonus: (v) => `${signed(v)}% Enhanced Damage`,
  cleave: (v) => `${pct(v)} Cleave`,
  bleedPower: (v) => `${signed(v)}% Bleed Damage`,
  burnPower: (v) => `${signed(v)}% Burn Damage`,
  poisonPower: (v) => `${signed(v)}% Poison Damage`,
  fireResist: (v) => `Fire Resist ${signed(v)}%`,
  coldResist: (v) => `Cold Resist ${signed(v)}%`,
  lightningResist: (v) => `Lightning Resist ${signed(v)}%`,
  poisonResist: (v) => `Poison Resist ${signed(v)}%`,
  lifeBonus: (v) => `${signed(v)}% to Maximum Life`,
  damageTaken: (v) => (v < 0 ? `Damage Taken Reduced by ${-v}%` : `Takes ${v}% More Damage`),
  lifeRegen: (v) => (v > 0 ? `Regenerates ${v}% of Life per Second` : `Loses ${-v}% of Life per Second`),
  armorPierce: (v) => `Attacks Ignore ${v}% of Target's Armor`,
};

/** A stat line that hurts its wearer (a Corrupted item's drawback) shows in red. */
export function isDrawback(key: StatKey, value: number): boolean {
  return key === 'damageTaken' ? value > 0 : value < 0;
}

/** Rules items bend, as tooltip lines; the ones that hurt show in red. */
export const RULE_TEXT: Record<Rule, { text: string; bad?: boolean }> = {
  noHealing: { text: 'Cannot Be Healed', bad: true },
  noBlock: { text: 'Cannot Block', bad: true },
  noDodge: { text: 'Cannot Dodge', bad: true },
  noCrit: { text: 'Your Attacks Cannot Critically Strike', bad: true },
  ignoreArmor: { text: "Attacks Ignore the Target's Armor" },
  convertFire: { text: 'Attack Damage Is Converted to Fire' },
  convertCold: { text: 'Attack Damage Is Converted to Cold' },
  convertLightning: { text: 'Attack Damage Is Converted to Lightning' },
  convertPoison: { text: 'Attack Damage Is Converted to Poison' },
  convertHoly: { text: 'Attack Damage Is Converted to Holy' },
};

/** "+1 to Bloodlust Skills", "+2 to All Skills". */
export function plusSkillLines(plus: Record<string, number> | undefined): string[] {
  const treeName = (id: string): string => {
    for (const t of Object.values(SKILL_TREES)) {
      const tree = t.trees.find((tr) => tr.id === id);
      if (tree) return tree.name;
    }
    return id;
  };
  return Object.entries(plus ?? {}).map(([tree, n]) => `${signed(n)} to ${tree === 'all' ? 'All' : treeName(tree)} Skills`);
}

/** Stats, triggers, rules and skill bonuses of a set bonus, as one line. */
function bonusText(bonus: SetBonus): string {
  return [
    ...statLines(bonus.stats ?? {}).map((l) => l.text),
    ...(bonus.triggers ?? []).map((t) => t.text),
    ...(bonus.rules ?? []).map((r) => RULE_TEXT[r].text),
    ...plusSkillLines(bonus.plusSkills),
  ].join(', ');
}

/** The green set block D2 shows under a set piece: the pieces (worn ones lit) and the bonuses (active ones lit). */
function setBlock(setId: string, worn: readonly GearInstance[]): string[] {
  const set = SETS[setId];
  if (!set) return [];
  const have = new Set(worn.filter((g) => g.identified && g.fixedId && ITEMS[g.fixedId]?.set === setId).map((g) => g.fixedId!));
  const parts = [`<div class="tt-set-name">${esc(set.name)}</div>`];
  for (const id of set.pieces) parts.push(`<div class="${have.has(id) ? 'tt-set' : 'tt-set-off'}">${esc(ITEMS[id]?.name ?? id)}</div>`);
  for (const bonus of set.bonuses) {
    parts.push(`<div class="${have.size >= bonus.pieces ? 'tt-set' : 'tt-set-off'}">(${bonus.pieces} pieces) ${esc(bonusText(bonus))}</div>`);
  }
  return parts;
}

export function statLines(stats: Partial<Stats>): { key: StatKey; text: string }[] {
  const lines: { key: StatKey; text: string }[] = [];
  const min = stats.minDamage ?? 0;
  const max = stats.maxDamage ?? 0;
  if (min || max) lines.push({ key: 'minDamage', text: min === max ? `${signed(min)} Damage` : `Adds ${min}-${max} Damage` });
  for (const [key, value] of Object.entries(stats) as [StatKey, number][]) {
    if (!value || key === 'minDamage' || key === 'maxDamage') continue;
    const fmt = STAT_TEXT[key];
    if (fmt) lines.push({ key, text: fmt(value) });
  }
  return lines;
}

/** Weapon and armor base lines, the way D2 shows them at the top of a tooltip. */
function baseBlock(gear: GearInstance, total: Partial<Stats>): string[] {
  const lines: string[] = [];
  if (gear.slot === 'mainHand' && (gear.baseStats.minDamage || gear.baseStats.maxDamage)) {
    lines.push(`${gear.twoHanded ? 'Two-Hand' : 'One-Hand'} Damage: ${total.minDamage ?? 0} to ${total.maxDamage ?? 0}`);
    if (gear.baseStats.attackSpeed) lines.push(`Attacks per Second: ${Math.round((total.attackSpeed ?? 0) * 100) / 100}`);
  }
  if (gear.baseStats.armor) lines.push(`Armor: ${total.armor ?? 0}`);
  if (gear.baseStats.blockChance) lines.push(`Chance to Block: ${total.blockChance ?? 0}%`);
  return lines;
}

export interface TooltipContext {
  /** The player's level, to show unmet requirements in red. */
  level: number;
  /** A price line at the bottom ("Buy for 30 gold"). */
  price?: string;
  /** Relic uids slotted for the next fight. */
  slottedRelics?: string[];
  /** A heading above the tooltip ("Equipped"). */
  heading?: string;
  /** Extra hint lines at the bottom. */
  hints?: string[];
  /** What the player wears (and the charms they carry), to light up worn set pieces and active set bonuses. */
  worn?: readonly GearInstance[];
}

/** The tooltip HTML for any piece of loot. */
export function lootTooltip(loot: Loot, ctx: TooltipContext): string {
  const parts: string[] = [];
  if (ctx.heading) parts.push(`<div class="tt-heading">${esc(ctx.heading)}</div>`);
  parts.push(`<div class="tt-name ${lootClass(loot)}">${esc(loot.name)}</div>`);

  if (loot.kind === 'relic') {
    const relic = RELICS[loot.relicId];
    parts.push(`<div class="tt-sub">Relic · single use</div>`);
    if (relic) parts.push(`<div class="tt-blue">${esc(relic.trigger.text)}</div>`);
    parts.push(`<div class="tt-muted">Used up when it fires.</div>`);
    if (ctx.slottedRelics?.includes(loot.uid)) parts.push(`<div class="tt-gold">Slotted for the next fight</div>`);
  } else if (loot.kind === 'rune') {
    const rune = RUNES[loot.runeId];
    parts.push(`<div class="tt-sub">Rune</div>`);
    if (rune) {
      parts.push(req(rune.levelReq, ctx.level));
      const weapon = statLines(rune.weapon).map((l) => l.text).join(', ');
      const armor = statLines(rune.armor).map((l) => l.text).join(', ');
      parts.push(`<div class="tt-white">Weapon: <span class="tt-blue">${esc(weapon)}</span></div>`);
      parts.push(`<div class="tt-white">Armor, Helm, Shield: <span class="tt-blue">${esc(armor)}</span></div>`);
    }
    if (rune?.lore) parts.push(`<div class="tt-lore">“${esc(rune.lore)}”</div>`);
    parts.push(`<div class="tt-muted">Drop it on an item with a free socket. Socketing is permanent.</div>`);
  } else if (loot.kind === 'scroll') {
    const fam = SCROLLS.families[loot.family];
    parts.push(`<div class="tt-sub">Empower scroll · for ${esc(fam.fits)}</div>`);
    parts.push(`<div class="tt-blue">Empowers an item by +${loot.power}: +1 per level to each of its base and affix stats (attack speed +1% per level)</div>`);
    parts.push(`<div class="tt-white">Always works up to +6. Beyond that it can fail, and a failure strips all Empower from the item.</div>`);
    parts.push(`<div class="tt-muted">Odds by level reached: +7–8 90% · +9–10 80% · +11–15 70% · +16–20 60% · +21–25 50% · +26–32 40% · +33–39 30% · +40–49 20% · +50 and up 10%</div>`);
    parts.push(`<div class="tt-muted">Drop it on the item. The scroll is used up either way.</div>`);
  } else {
    parts.push(...gearLines(loot, ctx.level, ctx.worn ?? []));
  }
  for (const hint of ctx.hints ?? []) parts.push(`<div class="tt-muted">${esc(hint)}</div>`);
  if (ctx.price) parts.push(`<div class="tt-gold">${esc(ctx.price)}</div>`);
  return `<div class="tt">${parts.join('')}</div>`;
}

function req(levelReq: number, level: number): string {
  return `<div class="${levelReq > level ? 'tt-red' : 'tt-white'}">Required Level: ${levelReq}</div>`;
}

function gearLines(gear: GearInstance, level: number, worn: readonly GearInstance[]): string[] {
  const parts: string[] = [];
  if (gear.runeword || gear.baseName !== gear.name) parts.push(`<div class="tt-sub">${esc(gear.baseName)}</div>`);
  if (gear.rarity !== 'common' || gear.runeword) parts.push(`<div class="tt-muted">${esc(RARITY_LABEL[gear.rarity])} ${esc(SLOT_LABEL[gear.slot])}${gear.runeword ? (gear.rarity === 'common' ? ' · Runeword' : '') : ''}</div>`);
  if (gear.runeword && gear.rarity !== 'common') parts.push(`<div class="r-runeword">Runeword: ${esc(RUNEWORDS[gear.runeword]?.name ?? gear.runeword)}</div>`);
  else parts.push(`<div class="tt-muted">${esc(SLOT_LABEL[gear.slot])}</div>`);
  if (!gear.identified && gear.affixes.length > 0) parts.push(`<div class="tt-red">Unidentified</div>`);

  const total = gearStats(gear);
  const base = baseBlock(gear, total);
  for (const line of base) parts.push(`<div class="tt-white">${esc(line)}</div>`);
  parts.push(req(gear.levelReq, level));
  const fixed = gear.fixedId ? ITEMS[gear.fixedId] : undefined;
  const only = (gear.baseId ? BASES[gear.baseId]?.classes : undefined) ?? fixed?.classes ?? (fixed?.set && SETS[fixed.set]?.classId ? [SETS[fixed.set]!.classId!] : undefined);
  if (only) parts.push(`<div class="tt-white">(${esc(only.map((c) => CLASSES[c]?.name ?? c).join(', '))} Only)</div>`);

  // Everything that isn't a base line, in blue.
  const shownAsBase = new Set<StatKey>();
  if (base.length > 0) {
    if (gear.slot === 'mainHand') shownAsBase.add('minDamage').add('maxDamage').add('attackSpeed');
    if (gear.baseStats.armor) shownAsBase.add('armor');
    if (gear.baseStats.blockChance) shownAsBase.add('blockChance');
  }
  const mods = Object.fromEntries(Object.entries(total).filter(([k]) => !shownAsBase.has(k as StatKey))) as Partial<Stats>;
  const known = gear.identified || gear.affixes.length === 0;
  if (fixed && known) for (const line of plusSkillLines(fixed.plusSkills)) parts.push(`<div class="tt-blue">${esc(line)}</div>`);
  for (const line of statLines(mods)) parts.push(`<div class="${isDrawback(line.key, mods[line.key] ?? 0) ? 'tt-red' : 'tt-blue'}">${esc(line.text)}</div>`);
  for (const trigger of gearToItem(gear).triggers ?? []) parts.push(`<div class="tt-blue">${esc(trigger.text)}</div>`);
  for (const rule of gearToItem(gear).rules ?? []) parts.push(`<div class="${RULE_TEXT[rule].bad ? 'tt-red' : 'tt-blue'}">${esc(RULE_TEXT[rule].text)}</div>`);
  if (fixed?.set && known) parts.push(...setBlock(fixed.set, worn));

  if (gear.sockets > 0) {
    parts.push(`<div class="tt-blue">Socketed (${gear.runes.length}/${gear.sockets})</div>`);
    // What each rune adds here (its bonus depends on weapon or armor); a runeword's power replaces the list.
    const category = socketCategory(gear.slot);
    if (!gear.runeword) {
      for (const id of gear.runes) {
        const rune = RUNES[id];
        const bonus = rune ? statLines(category === 'weapon' ? rune.weapon : rune.armor).map((l) => l.text).join(', ') : '';
        parts.push(`<div class="tt-sock"><span class="r-rune">${esc(rune?.name ?? id)}</span>${bonus ? `: ${esc(bonus)}` : ''}</div>`);
      }
    } else {
      parts.push(`<div class="tt-sock"><span class="r-rune">${esc(gear.runes.map((id) => RUNES[id]?.name ?? id).join(' · '))}</span></div>`);
    }
  }
  if (gear.empower > 0) parts.push(`<div class="tt-gold">Empowered +${gear.empower}</div>`);
  if (gear.slot === 'charm') parts.push(`<div class="tt-muted">Works from your backpack.</div>`);
  if (gear.twoHanded) parts.push(`<div class="tt-muted">${leavesOffHand(gear) ? 'Two-handed: a quiver still fits beside it.' : 'Two-handed: no shield.'}</div>`);
  if (socketCategory(gear.slot) && gear.sockets > gear.runes.length && !gear.runeword) {
    parts.push(`<div class="tt-muted">Free sockets take runes for their bonus; the right runes in the right order make a runeword.</div>`);
  }
  return parts;
}
