/**
 * The left half-screen panels, D2 style: the character sheet, the merchant's and
 * gambler's trade windows, the Seer's altar, the Codex and the waypoint (the
 * road ahead, where fights start).
 */
import { act, roll, stockMerchant } from '../act';
import {
  skillBonuses,
  EQUIP_SLOTS,
  GAMBLE_SLOTS,
  MAX_AFFIXES,
  MAX_SOCKETS,
  cycleOf,
  RUNES,
  RUNEWORDS,
  SKILL_TREES,
  START_SOUL_STONES,
  absorbPlan,
  sharedAffixes,
  absorbMismatch,
  mergeAffix,
  buyPrice,
  computeStats,
  offHandSwing,
  currentOpponent,
  needsPick,
  RELICS,
  CLASSES,
  BASES,
  type ThroneCandidate,
  gamblePrice,
  gambleRunePool,
  gambleRunePrice,
  gearStats,
  identifyPrice,
  mergeHints,
  rumorText,
  runewordKnowledge,
  runBuild,
  sellPrice,
  skillPointsLeft,
  socketRoom,
  visibleSchedule,
  type AffixRoll,
  type GearInstance,
  type Loot,
  type OpponentRef,
  type RunewordKnowledge,
  type RunState,
  type Slot,
} from '@grimfall/core';
import { esc, isDrawback, lootClass, RARITY_LABEL, RULE_TEXT, SLOT_LABEL, statLines } from '../format';
import { SLOT_ART, artImg, slotIcon } from '../icons';
import { CELL, findLoot, itemTile } from '../inventory';
import { nav, type LeftPanel, type MerchantTab } from '../nav';
import { codex, hints as storedHints, store } from '../store';
import { confirm, report, toast } from '../ui';
import { startFight } from './fight';
import { heroPortrait, npcPortrait, opponentPortrait, playerPortrait, portraitHtml } from '../portraits';
import { cycleStart, zoneName } from './hud';

export const ROLE_LABEL: Record<string, string> = {
  mob: 'Mob',
  pack: 'Pack',
  boss: 'Boss',
  elite: 'Elite',
  pretender: 'Pretender',
  challenger: 'Challenger',
  king: 'King',
};

const TRADE_COLS = 10;
const TRADE_ROWS = 8;

let lastGamble: string | null = null;

function panel(title: string, body: string, extraClass = ''): string {
  return `<div class="d2-panel left-panel ${extraClass}">
    <div class="panel-title">${esc(title)}</div>
    <div class="panel-body">${body}</div>
  </div>`;
}

/** Packs items into a grid column by column, the way D2 shops fill their shelves. */
function pack<T extends { size: [number, number] }>(items: T[], cols: number, rows: number): { item: T; x: number; y: number }[] {
  const used: boolean[][] = Array.from({ length: rows }, () => Array<boolean>(cols).fill(false));
  const placed: { item: T; x: number; y: number }[] = [];
  const free = (x: number, y: number, w: number, h: number): boolean => {
    if (x + w > cols || y + h > rows) return false;
    for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (used[j]?.[i]) return false;
    return true;
  };
  for (const item of items) {
    const [w, h] = item.size;
    search: for (let x = 0; x < cols; x++) {
      for (let y = 0; y < rows; y++) {
        if (free(x, y, w, h)) {
          for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) used[j]![i] = true;
          placed.push({ item, x, y });
          break search;
        }
      }
    }
  }
  return placed;
}

function tradeGrid(inner: string, drop = ''): string {
  return `<div class="trade-grid" ${drop} style="width:${TRADE_COLS * CELL}px;height:${TRADE_ROWS * CELL}px">${inner}</div>`;
}

// ---------- character ----------

function characterPanel(run: RunState): string {
  const build = runBuild(run);
  const stats = computeStats(build);
  // Two weapons: each swing uses its own weapon's damage and speed (the off-hand's Enhanced Damage too).
  const off = offHandSwing(build);
  const bonus = skillBonuses(build.items);
  const rules = [...new Set(build.items.flatMap((i) => i.rules ?? []))];
  const setsOn = build.items.filter((i) => i.slot === 'skill' && i.rarity === 'set');
  const tree = SKILL_TREES[run.classId];
  const box = (label: string, value: string | number, cls = ''): string => `<div class="cs-box"><span>${esc(label)}</span><b class="${cls}">${esc(value)}</b></div>`;
  const extras = statLines({
    thorns: stats.thorns,
    lifeSteal: stats.lifeSteal,
    fireDamage: stats.fireDamage,
    coldDamage: stats.coldDamage,
    lightningDamage: stats.lightningDamage,
    poisonDamage: stats.poisonDamage,
    bleedChance: stats.bleedChance,
    damageBonus: stats.damageBonus,
    cleave: stats.cleave,
    bleedPower: stats.bleedPower,
    burnPower: stats.burnPower,
    poisonPower: stats.poisonPower,
    holyDamage: stats.holyDamage,
    elementalBonus: stats.elementalBonus,
    damageTaken: stats.damageTaken,
    lifeRegen: stats.lifeRegen,
    armorPierce: stats.armorPierce,
  });
  const skills = Object.entries(run.skills)
    .filter(([, r]) => r > 0)
    .map(([id, r]) => {
      const skill = tree?.skills.find((s) => s.id === id);
      const extra = (skill ? (bonus[skill.tree] ?? 0) : 0) + (bonus.all ?? 0);
      return `${esc(skill?.name ?? id)} <span class="gold">${r}</span>${extra ? ` <span class="tt-blue">+${extra}</span>` : ''}`;
    })
    .join(' · ');
  const className = run.classId.charAt(0).toUpperCase() + run.classId.slice(1);
  return panel(
    'Character',
    `<div class="cs-top">
    ${portraitHtml(playerPortrait(run), 'portrait-big')}
    <div class="cs-head">
      <div class="cs-box"><span>Class</span><b>${esc(className)}</b></div>
      <div class="cs-box"><span>Level</span><b>${run.level}</b></div>
      <div class="cs-box"><span>Round</span><b>${run.round} · cycle ${cycleOf(run.round)}</b></div>
      <div class="cs-box"><span>Soul stones</span><b>${run.soulStones} / ${START_SOUL_STONES}</b></div>
    </div>
    </div>
    <div class="cs-grid">
      ${box(off ? 'Damage (main / off-hand)' : 'Damage', `${Math.round(stats.minDamage)}–${Math.round(stats.maxDamage)}${off ? ` / ${Math.round(stats.minDamage + (off.minDamage ?? 0))}–${Math.round(Math.max(stats.minDamage + (off.minDamage ?? 0), stats.maxDamage + (off.maxDamage ?? 0)))}` : ''}`)}
      ${box(off ? 'Attacks per second (main / off)' : 'Attacks per second', `${stats.attackSpeed.toFixed(2)}${off ? ` / ${Math.max(0.2, stats.attackSpeed + (off.attackSpeed ?? 0)).toFixed(2)}` : ''}`)}
      ${box('Critical chance', `${stats.critChance}%`)}
      ${box('Critical damage', `${stats.critMultiplier}%`)}
      ${box('Life', Math.round(stats.maxHp), 'tt-red')}
      ${box('Armor', Math.round(stats.armor))}
      ${box('Chance to block', `${stats.blockChance}%`)}
      ${box('Chance to dodge', `${stats.dodgeChance}%`)}
    </div>
    <div class="cs-resists">
      ${box('Fire resist', `${stats.fireResist}%`, 'res-fire')}
      ${box('Cold resist', `${stats.coldResist}%`, 'res-cold')}
      ${box('Lightning resist', `${stats.lightningResist}%`, 'res-light')}
      ${box('Poison resist', `${stats.poisonResist}%`, 'res-poison')}
    </div>
    <h3>Other properties</h3>
    ${
      extras.length || rules.length
        ? [
            ...extras.map((l) => `<div class="${isDrawback(l.key, stats[l.key]) ? 'tt-red' : 'tt-blue'}">${esc(l.text)}</div>`),
            ...rules.map((r) => `<div class="${RULE_TEXT[r].bad ? 'tt-red' : 'tt-blue'}">${esc(RULE_TEXT[r].text)}</div>`),
          ].join('')
        : '<p class="muted">None yet.</p>'
    }
    ${setsOn.length ? `<h3>Set bonuses</h3>${setsOn.map((i) => `<div class="tt-set">${esc(i.name)}</div>`).join('')}` : ''}
    <h3>Skills</h3>
    <p>${skills || '<span class="muted">None learned.</span>'}</p>
    <p class="muted small">Worn gear, skills, backpack charms and slotted relics all count. Unidentified items only give their base stats.</p>`,
  );
}

// ---------- merchant ----------

function merchantPanel(run: RunState): string {
  // The stock is made on the first visit of a round (by the server, online: it holds the dice).
  stockMerchant(run);
  const shop = run.merchant?.round === run.round ? run.merchant : null;
  if (!shop) return panel('Merchant', '<p class="muted center">The merchant is laying out his wares…</p>');
  const tabs: [MerchantTab, string][] = [
    ['gear', 'Gear'],
    ['misc', 'Relics & runes'],
    ['buyback', `Buy back${shop.buyback.length ? ` (${shop.buyback.length})` : ''}`],
  ];
  const list: Loot[] =
    nav.merchantTab === 'gear' ? shop.stock.filter((l) => l.kind === 'gear') : nav.merchantTab === 'misc' ? shop.stock.filter((l) => l.kind !== 'gear') : shop.buyback;
  const src = nav.merchantTab === 'buyback' ? 'buyback' : 'shop';
  const price = (l: Loot): number => (src === 'buyback' ? sellPrice(l) : buyPrice(l));
  const tiles = pack(list, TRADE_COLS, TRADE_ROWS)
    .map(({ item, x, y }) => itemTile(item, run.level, src, run.gold < price(item) ? 'pricey' : '', `left:${x * CELL}px;top:${y * CELL}px`))
    .join('');
  return panel(
    'Merchant',
    `${npcHead('merchant', 'Steel, leather and the odd charm. I buy too, if it is worth anything.')}
    <div class="trade-tabs">${tabs.map(([id, label]) => `<button class="tab ${nav.merchantTab === id ? 'active' : ''}" data-merchant-tab="${id}">${esc(label)}</button>`).join('')}</div>
    ${tradeGrid(tiles || `<p class="muted empty">${src === 'buyback' ? 'Items you sell can be bought back here until the next fight.' : 'Sold out.'}</p>`, 'data-drop="sell"')}
    <p class="muted small center trade-help">Click to buy · drop here or Shift+click to sell · new stock every round</p>
    ${rumorHtml(shop.rumor)}`,
    'trade',
  );
}

/** A camp NPC's portrait and a word from them, at the top of their window. */
function npcHead(npc: 'seer' | 'merchant' | 'gambler', line: string): string {
  return `<div class="npc-head">${portraitHtml(npcPortrait(npc), 'portrait-small')}<p class="npc-line">“${esc(line)}”</p></div>`;
}

/** The merchant's rumor of the round, about a runeword you haven't found. */
function rumorHtml(wordId: string | undefined): string {
  const word = wordId ? RUNEWORDS[wordId] : undefined;
  if (!word) return '<div class="rumor"><span class="muted small">"Nothing new on the road. You know every word I do."</span></div>';
  return `<div class="rumor"><div class="rumor-head">The merchant leans in… <span class="muted small">(written into your Codex)</span></div><p>“${esc(rumorText(word))}”</p></div>`;
}

// ---------- gambler ----------

const GAMBLE_LOOK: Record<string, { icon: string; size: [number, number] }> = {
  mainHand: { icon: 'sword', size: [2, 3] },
  offHand: { icon: 'shield', size: [2, 3] },
  helm: { icon: 'helm', size: [2, 2] },
  armor: { icon: 'armor', size: [2, 3] },
  gloves: { icon: 'gloves', size: [2, 2] },
  belt: { icon: 'belt', size: [2, 1] },
  boots: { icon: 'boots', size: [2, 2] },
  ring: { icon: 'ring', size: [1, 1] },
  amulet: { icon: 'amulet', size: [1, 1] },
  charm: { icon: 'charm', size: [1, 1] },
};

function gamblerPanel(run: RunState): string {
  const price = gamblePrice(run.level);
  const runePrice = gambleRunePrice(run.level);
  const options: { slot: Slot | 'rune'; size: [number, number] }[] = [
    ...GAMBLE_SLOTS.map((slot) => ({ slot, size: GAMBLE_LOOK[slot]?.size ?? ([1, 1] as [number, number]) })),
    { slot: 'rune', size: [1, 1] },
  ];
  const tiles = pack(options, TRADE_COLS, TRADE_ROWS)
    .map(({ item, x, y }) => {
      if (item.slot === 'rune') {
        const pool = gambleRunePool(run.level).map((id) => RUNES[id]?.name ?? id).join(', ');
        const tip = `<div class="tt-row"><div class="tt"><div class="tt-name r-rune">Unknown Rune</div><div class="tt-muted">One of: ${esc(pool)}.</div><div class="tt-gold">Gamble for ${runePrice} gold (click)</div></div></div>`;
        return `<div class="item gamble-item r-rune ${run.gold < runePrice ? 'pricey' : ''}" data-action="gamble-rune" data-tip="${esc(tip)}" style="left:${x * CELL}px;top:${y * CELL}px;width:${CELL}px;height:${CELL}px">${artImg('rune_ix', 'unknown') || slotIcon('rune')}</div>`;
      }
      const tip = `<div class="tt-row"><div class="tt"><div class="tt-name">${esc(SLOT_LABEL[item.slot])}</div><div class="tt-muted">An unknown item. Usually magic, sometimes rare, once in a while unique.</div><div class="tt-gold">Gamble for ${price} gold (click)</div></div></div>`;
      const [w, h] = item.size;
      return `<div class="item gamble-item ${run.gold < price ? 'pricey' : ''}" data-action="gamble" data-slot="${item.slot}" data-tip="${esc(tip)}" style="left:${x * CELL}px;top:${y * CELL}px;width:${w * CELL}px;height:${h * CELL}px">${artImg(SLOT_ART[item.slot as Slot] ?? '', 'unknown') || slotIcon(GAMBLE_LOOK[item.slot]?.icon ?? 'charm')}</div>`;
    })
    .join('');
  const last = lastGamble ? findLoot(run, lastGamble) : undefined;
  return panel(
    'Gambler',
    `${npcHead('gambler', 'Nobody knows what is under the cloth. Not even me.')}
    <p class="center">Every item here costs <b class="gold">${price} gold</b>, a rune <b class="gold">${runePrice}</b>. You won't know what it is until it's yours.</p>
    ${tradeGrid(tiles)}
    ${last && (last.where === 'backpack' || last.where === 'slot') ? `<p class="center">You got: <span class="${lootClass(last.loot)}" data-uid="${esc(last.loot.uid)}" data-src="${last.where}">${esc(last.loot.name)}</span> <span class="muted small">(in your backpack)</span></p>` : ''}`,
    'trade',
  );
}

// ---------- the Seer ----------

function altarBox(run: RunState, role: 'sacrifice' | 'target'): string {
  const uid = nav.altar[role];
  const found = uid ? findLoot(run, uid) : undefined;
  const ok = found && (found.where === 'backpack' || found.where === 'slot') && found.loot.kind === 'gear';
  if (uid && !ok) nav.altar[role] = null;
  const inner = ok ? itemTile(found.loot, run.level, 'altar', '', 'position:relative') : `<span class="muted small">${role === 'sacrifice' ? 'Drop an item from your backpack' : 'Drop the item to improve'}</span>`;
  return `<div class="altar-box ${role}" data-drop="altar" data-role="${role}">${inner}</div>`;
}

function seerPreview(run: RunState): string {
  const s = nav.altar.sacrifice ? findLoot(run, nav.altar.sacrifice)?.loot : undefined;
  const t = nav.altar.target ? findLoot(run, nav.altar.target)?.loot : undefined;
  if (!s || !t || s.kind !== 'gear' || t.kind !== 'gear') {
    return '<p class="muted center">Place a sacrifice on the left and the item to improve on the right. Drag them here, or Shift+click them in your inventory.</p>';
  }
  // Only items of the same kind join (user's rule, 2026-12-06).
  const mismatch = absorbMismatch(s, t);
  if (mismatch) return `<div class="seer-preview"><p><b class="gold">Absorb</b>: ${esc(mismatch)}.</p></div>`;
  // Absorb preview: shared affixes grow, else a random affix joins; plus the sacrifice's sockets as far as the target can hold them.
  const plan = absorbPlan(s, t);
  const sockets = plan.socketsGained;
  const runeNames = (ids: string[]): string => ids.map((r) => RUNES[r]?.name ?? r).join(', ');
  const socketText = sockets > 0 ? `${sockets} socket${sockets === 1 ? '' : 's'}${plan.runesMoved.length ? ` with ${runeNames(plan.runesMoved)} in ${plan.runesMoved.length === 1 ? 'it' : 'them'}` : ''}` : '';
  const socketsLost = s.sockets > sockets ? ` (${t.name} can only take ${sockets} more: ${MAX_SOCKETS} at most)` : '';
  let absorbText: string;
  const plus = socketText ? `, plus <span class="tt-blue">${socketText}</span>${esc(socketsLost)}` : '';
  const full = t.affixes.length >= MAX_AFFIXES;
  const becomes = !t.runeword && (t.rarity === 'common' || (t.rarity === 'magic' && t.affixes.length >= 2)) ? ` It becomes <span class="r-${t.rarity === 'common' ? 'magic' : 'rare'}">${t.rarity === 'common' ? 'Magic' : 'Rare'}</span>.` : '';
  if (s.affixes.length === 0 && sockets === 0) {
    absorbText = s.sockets > 0 ? `<b class="gold">Absorb</b>: ${esc(t.name)} can't hold more sockets.` : `<b class="gold">Absorb</b>: ${esc(s.name)} has no affixes or sockets to give.`;
  } else if (s.affixes.length > 0 && !t.identified) absorbText = `<b class="gold">Absorb</b>: identify ${esc(t.name)} first.`;
  else if (s.affixes.length === 0) {
    absorbText = `<b class="gold">Absorb</b> (free): gains <span class="tt-blue">${socketText}</span>${esc(socketsLost)}. It stays ${esc(RARITY_LABEL[t.rarity])}.`;
  } else if (!s.identified) {
    // Hidden affixes: the same rule, sight unseen.
    const otherwise = full ? (socketText ? `only <span class="tt-blue">${socketText}</span>` : 'nothing and it is refused') : `one of them at random${plus}`;
    absorbText = `<b class="gold">Absorb</b> (free): every one of ${esc(s.name)}'s ${s.affixes.length} hidden affix${s.affixes.length === 1 ? '' : 'es'} that ${esc(t.name)} also has adds its value to it${plus}. If none match, it gains ${otherwise}.`;
  } else {
    const shared = sharedAffixes(s, t);
    if (shared.length) {
      // User's rule (2026-12-06): every shared affix grows by the sacrifice's value, no roll.
      const lines = shared.map((a) => {
        const now = t.affixes.find((x) => x.id === a.id)!;
        const after = structuredClone(now);
        mergeAffix(after, a);
        return `<span class="tt-blue">${esc(a.name)}</span> ${esc(affixWords(now))} → ${esc(affixWords(after))}`;
      });
      absorbText = `<b class="gold">Absorb</b> (free): ${shared.length === 1 ? 'the affix they share grows' : `all ${shared.length} affixes they share grow`}:<br>${lines.join('<br>')}${plus ? `<br>Plus <span class="tt-blue">${socketText}</span>${esc(socketsLost)}.` : ''}`;
    } else if (full) {
      absorbText = socketText
        ? `<b class="gold">Absorb</b> (free): ${esc(t.name)} holds ${MAX_AFFIXES} affixes and shares none with ${esc(s.name)}, so it gains only <span class="tt-blue">${socketText}</span>${esc(socketsLost)}.`
        : `<b class="gold">Absorb</b>: ${esc(t.name)} holds ${MAX_AFFIXES} affixes and shares none with ${esc(s.name)}.`;
    } else {
      absorbText = `<b class="gold">Absorb</b> (free): they share no affix, so it gains one at random, <span class="tt-blue">${esc(s.affixes.map((a) => a.name).join(', '))}</span>${plus}.${becomes}`;
    }
  }
  const runesLost = plan.runesLost.length ? ` ${runeNames(plan.runesLost)} won't fit and ${plan.runesLost.length === 1 ? 'is' : 'are'} lost with it.` : '';
  return `<div class="seer-preview"><p>${absorbText}</p><p class="warn small">${esc(s.name)} is destroyed.${runesLost}</p></div>`;
}

function seerPanel(run: RunState): string {
  const owned = [
    ...EQUIP_SLOTS.flatMap((slot) => (run.inventory.equipped[slot] ? [run.inventory.equipped[slot]!] : [])),
    ...run.inventory.backpack.map((p) => p.loot).filter((l): l is GearInstance => l.kind === 'gear'),
  ];
  const unid = owned.filter((g) => !g.identified && g.affixes.length > 0);
  const total = unid.reduce((sum, g) => sum + identifyPrice(g), 0);
  const ready = !!(nav.altar.sacrifice && nav.altar.target);
  return panel(
    'The Seer',
    `${npcHead('seer', 'Bring me what you do not understand, and what you would give up.')}
    <section class="seer-id">
      <h3>Identify</h3>
      ${
        unid.length
          ? `<p class="muted small">Click an item to identify it. Unidentified items only give their base stats.</p>
        <div class="id-list">${unid
          .map(
            (g) => `<div class="id-slot">${itemTile(g, run.level, 'seer-id', run.gold < identifyPrice(g) ? 'pricey' : '', 'position:relative')}<span class="price ${run.gold < identifyPrice(g) ? 'tt-red' : ''}">${identifyPrice(g)}g</span></div>`,
          )
          .join('')}</div>
        ${unid.length > 1 ? `<button class="small" data-action="identify-all" ${run.gold < total ? 'disabled' : ''}>Identify all (${total} gold)</button>` : ''}`
          : '<p class="muted small">All your items are identified.</p>'
      }
    </section>
    <h3 class="center">The altar</h3>
    <p class="muted small center">Absorb an item into another of the same kind (helm into helm, weapon into weapon). To empower gear, drop a Scroll of Protection or Destruction on it.</p>
    <div class="altar">
      <div class="altar-col"><span class="label">Sacrifice</span>${altarBox(run, 'sacrifice')}<span class="muted small">from your backpack</span></div>
      <div class="altar-arrow">➜</div>
      <div class="altar-col"><span class="label">Improve</span>${altarBox(run, 'target')}<span class="muted small">usually something you wear</span></div>
    </div>
    ${seerPreview(run)}
    <div class="altar-buttons">
      <button data-action="absorb" ${ready ? '' : 'disabled'}>Absorb</button>
      <button class="small" data-action="altar-clear" ${nav.altar.sacrifice || nav.altar.target ? '' : 'disabled'}>Clear</button>
    </div>`,
    'seer',
  );
}

// ---------- codex ----------

const ORDER: Record<RunewordKnowledge['state'], number> = { discovered: 0, pieced: 1, partial: 2, none: 3 };

function runeChain(runes: (string | null)[]): string {
  return runes.map((r) => (r ? `<span class="r-rune">${esc(RUNES[r]?.name ?? r)}</span>` : '<span class="rune-unknown">?</span>')).join(' <span class="muted">·</span> ');
}

function codexPanel(run: RunState): string {
  const hints = mergeHints(storedHints(), run.hints);
  const known = [...new Set([...codex(), ...run.codex])];
  const all = runewordKnowledge(known, hints);
  const found = all.filter((k) => k.state === 'discovered').length;
  const hinted = all.filter((k) => k.state === 'partial' || k.state === 'pieced').length;
  const kind = (w: RunewordKnowledge['word']): string => `${w.category === 'weapon' ? 'Weapon' : 'Armor, helm or shield'} · ${w.runes.length} sockets · level ${w.levelReq}`;
  const wordRows = all
    .sort((a, b) => ORDER[a.state] - ORDER[b.state] || a.word.levelReq - b.word.levelReq)
    .map(({ word: w, state, runes }) => {
      if (state === 'none') return `<div class="rw unknown"><span class="muted">Undiscovered runeword</span></div>`;
      if (state !== 'discovered') {
        return `<div class="rw hinted"><span class="r-runeword">${esc(w.name)}</span> <span class="tag-hint">${state === 'pieced' ? 'pieced together: try it' : 'partly known'}</span>
          <div class="muted small">${esc(kind(w))}</div><div class="small">${runeChain(runes ?? [])}</div></div>`;
      }
      const stats = statLines(w.stats).map((l) => l.text).concat((w.triggers ?? []).map((t) => t.text));
      return `<div class="rw"><span class="r-runeword">${esc(w.name)}</span> <span class="muted small">${esc(kind(w))}</span>
        <div class="small">${runeChain(runes ?? [])}</div><div class="tt-blue small">${esc(stats.join(' · '))}</div></div>`;
    })
    .join('');
  const runeRows = Object.values(RUNES)
    .sort((a, b) => a.levelReq - b.levelReq)
    .map(
      (r) => `<tr><td><span class="r-rune">${esc(r.name)}</span><br /><span class="muted">level ${r.levelReq}</span></td><td><span class="muted">Weapon:</span> <span class="tt-blue">${esc(statLines(r.weapon).map((l) => l.text).join(', '))}</span><br /><span class="muted">Armor:</span> <span class="tt-blue">${esc(statLines(r.armor).map((l) => l.text).join(', '))}</span>${r.lore ? `<br /><span class="tt-lore">“${esc(r.lore)}”</span>` : ''}</td></tr>`,
    )
    .join('');
  return panel(
    'Codex',
    `<h3>Runewords <span class="muted small">${found} of ${all.length} discovered${hinted ? ` · ${hinted} hinted` : ''}</span></h3>
    <p class="muted small">The right runes, in the right order, in a white item with exactly that many sockets. Rune lore, the merchant's rumors and torn recipes from bright chests point the way. Everything learned stays for future runs.</p>
    ${wordRows}
    <h3>Runes</h3>
    <table class="runes">${runeRows}</table>`,
    'codex',
  );
}

// ---------- waypoint: the road ahead ----------

function warnings(run: RunState): string[] {
  const list: string[] = [];
  const points = skillPointsLeft(run);
  if (points > 0) list.push(`${points} unspent skill point${points === 1 ? '' : 's'}`);
  const relics = run.inventory.backpack.filter((p) => p.loot.kind === 'relic').length;
  if (relics > run.inventory.relicSlots.length && run.inventory.relicSlots.length < 3) list.push('Relics in your backpack are not on your belt');
  const hidden = EQUIP_SLOTS.filter((s) => {
    const g = run.inventory.equipped[s];
    return g && !g.identified && g.affixes.length > 0;
  }).length;
  if (hidden) list.push(`${hidden} worn item${hidden === 1 ? ' is' : 's are'} unidentified`);
  return list;
}

// ---------- scouting the throne (online) ----------

const JEWEL_FULL = '◆';
const JEWEL_GONE = '◇';

/** One build on offer: who it is, its gear and skills; never its relics (unless the Eye showed one). */
function candidateCard(c: ThroneCandidate, index: number, picked: boolean): string {
  const p = c.parts;
  const armor = p.equipped.armor;
  const look = (armor?.baseId && BASES[armor.baseId]?.look) || 'medium';
  const gear = EQUIP_SLOTS.flatMap((slot) => {
    const g = p.equipped[slot];
    return g ? [`<li><span class="${lootClass(g)}">${esc(g.name)}</span>${g.runes.length && !g.runeword ? ` <span class="muted small">(${g.runes.length} rune${g.runes.length === 1 ? '' : 's'})</span>` : ''}</li>`] : [];
  });
  const tree = SKILL_TREES[p.classId];
  const skills = Object.entries(p.skills)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([id, rank]) => `${esc(tree?.skills.find((sk) => sk.id === id)?.name ?? id)} ${rank}`);
  const seen = (c.seen ?? []).map((id) => RELICS[id]?.name ?? id);
  const crown = c.tier === 'king' && c.jewels !== undefined
    ? `<div class="scout-crown" title="Crown jewels: each lost defense shatters one"><span class="gold">${JEWEL_FULL.repeat(c.jewels)}</span><span class="muted">${JEWEL_GONE.repeat(Math.max(0, 3 - c.jewels))}</span> · Reign ${c.reign ?? 0} · ${c.defenses ?? 0} defense${c.defenses === 1 ? '' : 's'}</div>`
    : '';
  return `<div class="scout-card ${picked ? 'picked' : ''}">
    <div class="scout-head">${portraitHtml(heroPortrait(p.classId, look))}
      <div><div class="nf-name">${esc(c.name)}</div>
      <div class="muted small">${esc(CLASSES[p.classId]?.name ?? p.classId)} · level ${p.level} · ${esc(c.owner)}</div>${crown}</div></div>
    <ul class="scout-gear small">${gear.join('') || '<li class="muted">No gear</li>'}</ul>
    <div class="small scout-skills">${skills.join(' · ') || '<span class="muted">No skills</span>'}</div>
    <div class="small muted">Relics: ${seen.length ? esc(seen.join(', ')) : 'hidden'}</div>
    ${picked ? '<div class="gold small center">Your opponent</div>' : `<button class="scout-pick" data-action="pick" data-index="${index}">Challenge</button>`}
  </div>`;
}

/** The throne rounds online: three builds to scout, one to pick. */
function scoutHtml(o: OpponentRef): string {
  const list = o.candidates ?? [];
  if (!list.length) return '';
  const title = o.role === 'king' ? 'Kings on the throne' : o.role === 'challenger' ? 'Challengers' : 'Pretenders';
  return `<div class="scout"><div class="wp-zone">${esc(title)}: choose whom to fight</div>
    <p class="muted small">Real players' builds, saved at this very round. You see their class, gear and skills; their relics stay hidden.</p>
    <div class="scout-list">${list.map((c, i) => candidateCard(c, i, o.picked === i)).join('')}</div></div>`;
}

function roadPanel(run: RunState): string {
  const visible = new Map(visibleSchedule(run).map((o) => [o.round, o]));
  const row = (round: number): string => {
    const records = run.history.filter((h) => h.round === round);
    const won = records.some((r) => r.won);
    const lost = records.some((r) => !r.won);
    const known: OpponentRef | undefined = visible.get(round);
    const role = run.schedule[round - 1]?.role ?? 'mob';
    const current = round === run.round && run.phase !== 'ended';
    const status = won ? '<span class="ok">Won</span>' : lost ? '<span class="tt-red">Lost</span>' : current ? '<span class="gold">Next</span>' : '';
    return `<div class="wp-row ${current ? 'current' : ''} ${won ? 'won' : ''}"><span class="wp-n">${round}</span><span class="wp-role role-${role}">${esc(ROLE_LABEL[role] ?? role)}</span><span class="wp-name ${known?.rank ? `rank-${known.rank}` : ''}">${known ? esc(known.name) : '<span class="muted">Unknown</span>'}</span><span class="wp-status">${status}</span></div>`;
  };
  const group = (title: string, from: number, to: number): string =>
    `<div class="wp-group"><div class="wp-zone">${esc(title)}</div>${Array.from({ length: to - from + 1 }, (_, i) => row(from + i)).join('')}</div>`;
  const o = currentOpponent(run);
  const warns = warnings(run);
  const c0 = cycleStart(run.round);
  const next = o
    ? `<div class="wp-next">
        <div class="wp-who">
          ${portraitHtml(opponentPortrait(o), o.rank ? `rank-${o.rank}` : '')}
          <div>
            <div class="muted small">Round ${o.round} · ${esc(ROLE_LABEL[o.role] ?? o.role)} · level ${o.level}</div>
            <div class="nf-name ${o.rank ? `rank-${o.rank}` : ''}">${esc(o.name)}</div>
          </div>
          ${run.phase !== 'camp' ? '<p class="muted small wp-fight">Choose a chest first.</p>' : needsPick(o) ? '<p class="gold small wp-fight">Choose your opponent below.</p>' : '<button class="primary big wp-fight" data-action="fight">Fight</button>'}
        </div>
        ${o.rank ? `<p class="small rank-note">${o.rank === 'unique' ? 'A unique monster' : 'A champion pack'}: beat ${o.rank === 'unique' ? 'it' : 'them'} for brighter chests and more gold.</p>` : ''}
        ${o.traits.length ? `<ul class="traits">${o.traits.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>` : ''}
        ${o.kind === 'pack' ? '<p class="muted small">A pack: area damage and cleave hit all of them.</p>' : ''}
        ${run.history.some((h) => h.round === o.round && !h.won) ? '<p class="warn small">You fell to this King. Losing again costs another soul stone.</p>' : ''}
        ${warns.length ? `<ul class="warn-list">${warns.map((w) => `<li>${esc(w)}</li>`).join('')}</ul>` : ''}
        ${run.phase === 'camp' ? scoutHtml(o) : ''}
      </div>`
    : '';
  return panel(
    'Waypoint',
    // The next fight and its button come first (user's layout, 2026-12-06), then the road.
    `${next}<div class="wp-cycle">Cycle ${cycleOf(run.round)}${run.crowns ? ` · ${run.crowns} King${run.crowns === 1 ? '' : 's'} dethroned` : ''}</div>
    <div class="wp-list">${group(zoneName(run, c0), c0, c0 + 4)}${group(zoneName(run, c0 + 5), c0 + 5, c0 + 8)}${group(zoneName(run, c0 + 9), c0 + 9, c0 + 11)}</div>`,
    'waypoint',
  );
}

export function leftPanelHtml(run: RunState, which: LeftPanel): string {
  switch (which) {
    case 'character':
      return characterPanel(run);
    case 'merchant':
      return merchantPanel(run);
    case 'gambler':
      return gamblerPanel(run);
    case 'seer':
      return seerPanel(run);
    case 'codex':
      return codexPanel(run);
    case 'road':
      return roadPanel(run);
  }
}

// ---------- input ----------

/** An affix's stats and passive in words, e.g. "+12 to Life, Below 40% HP: heal 17% of max HP". */
function affixWords(affix: AffixRoll): string {
  return [...statLines(affix.stats).map((l) => l.text), affix.trigger?.text ?? ''].filter(Boolean).join(', ') || affix.name;
}

/** What an Absorb gives, in words, for the confirmation. */
function absorbGains(s: Loot, t: Loot): string {
  if (s.kind !== 'gear' || t.kind !== 'gear') return 'nothing';
  const plan = absorbPlan(s, t);
  const full = t.affixes.length >= MAX_AFFIXES;
  const shared = sharedAffixes(s, t).map((a) => a.name);
  const affix = !s.affixes.length ? ''
    : !s.identified ? (full ? 'more of any hidden affix it already has' : 'more of any hidden affix it already has, or else one at random')
    : shared.length ? `more of ${shared.length === 1 ? `its affix “${esc(shared[0]!)}”` : `each affix they share (${esc(shared.join(', '))})`}`
    : full ? '' : 'one random affix';
  const parts = [affix, plan.socketsGained ? `${plan.socketsGained} socket${plan.socketsGained === 1 ? '' : 's'}${plan.runesMoved.length ? ` (with ${plan.runesMoved.map((r) => RUNES[r]?.name ?? r).join(', ')})` : ''}` : ''];
  return parts.filter(Boolean).join(' and ') || 'nothing';
}

async function sacrifice(run: RunState): Promise<void> {
  const s = nav.altar.sacrifice ? findLoot(run, nav.altar.sacrifice)?.loot : undefined;
  const t = nav.altar.target ? findLoot(run, nav.altar.target)?.loot : undefined;
  if (!s || !t) return void toast('Place both items on the altar first', 'error');
  const ok = await confirm(
    'Absorb?',
    `<p><b class="${lootClass(s)}">${esc(s.name)}</b> will be destroyed.</p><p><b class="${lootClass(t)}">${esc(t.name)}</b> gains ${absorbGains(s, t)}.</p>`,
    'Absorb',
  );
  if (!ok) return;
  {
    const rarityBefore = t.kind === 'gear' ? t.rarity : undefined;
    const done = await roll(run, { t: 'absorb', sacrifice: s.uid, target: t.uid });
    if (!done) return;
    const result = done.result;
    // Online the run was replaced by the server's copy: look the target up again.
    const after = findLoot(run, t.uid)?.loot ?? t;
    if (report(result)) {
      const rarity = after.kind === 'gear' && after.rarity !== rarityBefore ? `. It is now ${RARITY_LABEL[after.rarity]}` : '';
      const runes = result.runesMoved?.length ? ` with ${result.runesMoved.map((r) => RUNES[r]?.name ?? r).join(', ')}` : '';
      const sockets = result.socketsGained ? `${result.socketsGained} socket${result.socketsGained === 1 ? '' : 's'}${runes}` : '';
      if (result.grown?.length) {
        // Name each affix that grew and what it adds up to now.
        const grew = result.grown.map((g) => {
          const now = after.kind === 'gear' ? after.affixes.find((a) => a.id === g.id) : undefined;
          return `${g.name} ${affixWords(g)}${now ? ` (now ${affixWords(now)})` : ''}`;
        });
        toast(`${after.name} grows stronger: ${grew.join('; ')}${sockets ? `. Also gains ${sockets}` : ''}`, 'good');
      } else {
        const got = [result.gained ? `${result.gained.name} (${affixWords(result.gained)})` : '', sockets].filter(Boolean).join(' and ');
        toast(`${after.name} absorbed ${got || 'nothing'}${rarity}`, 'good');
      }
      if (result.runeword) toast(result.newDiscovery ? `Runeword discovered: ${result.runeword.name}! Added to your Codex.` : `Runeword formed: ${result.runeword.name}`, 'good');
      nav.altar.sacrifice = null;
      store.changed();
    }
  }
}

export async function onLeftPanelClick(run: RunState, target: HTMLElement): Promise<boolean> {
  const tile = target.closest<HTMLElement>('.item[data-uid]');
  if (tile?.dataset.src === 'shop') {
    const loot = run.merchant?.stock.find((l) => l.uid === tile.dataset.uid);
    const done = loot ? await roll(run, { t: 'buy', uid: loot.uid }) : null;
    if (loot && done && report(done.result, `Bought ${loot.name}`)) store.changed();
    return true;
  }
  if (tile?.dataset.src === 'buyback') {
    const loot = run.merchant?.buyback.find((l) => l.uid === tile.dataset.uid);
    const done = loot ? await roll(run, { t: 'buyback', uid: loot.uid }) : null;
    if (loot && done && report(done.result, `Bought back ${loot.name}`)) store.changed();
    return true;
  }
  if (tile?.dataset.src === 'seer-id') {
    const loot = findLoot(run, tile.dataset.uid ?? '')?.loot;
    const done = loot ? await roll(run, { t: 'identify', uid: loot.uid }) : null;
    // Its real name is only known now (online it was hidden until the server identified it).
    if (loot && done && report(done.result, `Identified: ${findLoot(run, loot.uid)?.loot.name ?? loot.name}`)) store.changed();
    return true;
  }
  const tab = target.closest<HTMLElement>('[data-merchant-tab]');
  if (tab) {
    nav.merchantTab = (tab.dataset.merchantTab as MerchantTab) ?? 'gear';
    nav.render();
    return true;
  }
  const el = target.closest<HTMLElement>('[data-action]');
  switch (el?.dataset.action) {
    case 'gamble': {
      const done = await roll(run, { t: 'gamble', slot: el.dataset.slot as Slot });
      const result = done?.result;
      if (result && report(result) && result.ok && result.loot) {
        lastGamble = result.loot.uid;
        toast(`You got ${result.loot.name}`, 'good');
        store.changed();
      }
      return true;
    }
    case 'gamble-rune': {
      const done = await roll(run, { t: 'gambleRune' });
      const result = done?.result;
      if (result && report(result) && result.ok && result.loot) {
        lastGamble = result.loot.uid;
        toast(`You got ${result.loot.name}`, 'good');
        store.changed();
      }
      return true;
    }
    case 'identify-all': {
      const uids = [...EQUIP_SLOTS.map((s) => run.inventory.equipped[s]), ...run.inventory.backpack.map((b) => b.loot)]
        .flatMap((p) => (p?.kind === 'gear' && !p.identified && p.affixes.length > 0 ? [p.uid] : []));
      for (const uid of uids) {
        const done = await roll(run, { t: 'identify', uid });
        if (!done || !report(done.result)) break;
      }
      store.changed();
      return true;
    }
    case 'absorb':
      await sacrifice(run);
      return true;
    case 'altar-clear':
      nav.altar.sacrifice = null;
      nav.altar.target = null;
      nav.render();
      return true;
    case 'pick': {
      if (report(act(run, { t: 'pick', index: Number(el.dataset.index ?? 0) }))) store.changed();
      return true;
    }
    case 'fight':
      await startFight(run);
      return true;
    default:
      return false;
  }
}
