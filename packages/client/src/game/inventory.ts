/**
 * The D2 inventory on screen: paper doll, three relic slots, the 10×4 backpack,
 * and the relic belt. Items are picked up and put down the D2 way: click to
 * lift an item onto the cursor and click again to place it, or simply drag it.
 * Right-click (or double-click) does the obvious thing: equip, take off, slot a
 * relic. Every move goes through the core's rules, so the screen can't cheat.
 */
import { act, roll } from './act';
import {
  backpackCharms,
  equippedGear,
  leavesOffHand,
  scrollPreview,
  BACKPACK_COLS,
  BACKPACK_ROWS,
  EQUIP_SLOTS,
  buyPrice,
  fitsAt,
  identifyPrice,
  sellPrice,
  slotsForGear,
  canDualWield,
  socketCategory,
  type EquipSlot,
  type GearInstance,
  type Loot,
  type RunState,
} from '@grimfall/core';
import { esc, lootClass, lootTooltip, SLOT_LABEL, type TooltipContext } from './format';
import { lootIcon, slotIcon } from './icons';
import { nav } from './nav';
import { store } from './store';
import { confirm, frame, hideTooltip, report, showTooltip, toast, toElement, toFrame } from './ui';

export const CELL = 40;

/** Paper-doll layout in cells (D2 arrangement); the doll is as wide as the backpack. */
const DOLL: Record<EquipSlot, { x: number; y: number; w: number; h: number; icon: string }> = {
  mainHand: { x: 0.25, y: 0.8, w: 2, h: 4, icon: 'sword' },
  helm: { x: 4, y: 0, w: 2, h: 2, icon: 'helm' },
  amulet: { x: 6.3, y: 0.5, w: 1, h: 1, icon: 'amulet' },
  offHand: { x: 7.75, y: 0.8, w: 2, h: 4, icon: 'shield' },
  armor: { x: 4, y: 2.2, w: 2, h: 3, icon: 'armor' },
  gloves: { x: 0.25, y: 5.45, w: 2, h: 2, icon: 'gloves' },
  ring1: { x: 2.7, y: 5.6, w: 1, h: 1, icon: 'ring' },
  belt: { x: 4, y: 5.6, w: 2, h: 1, icon: 'belt' },
  ring2: { x: 6.3, y: 5.6, w: 1, h: 1, icon: 'ring' },
  boots: { x: 7.75, y: 5.45, w: 2, h: 2, icon: 'boots' },
};
const DOLL_H = 7.45;

/** What the rest of the screen tells the inventory (set each time the screen is drawn). */
export const inventoryContext = {
  merchantOpen: false,
  seerOpen: false,
};

/** Loot shown outside the inventory (shop stock, chest reveals), so tooltips can find it. */
export const extraLoot = new Map<string, { loot: Loot; ctx?: Partial<TooltipContext> }>();

// ---------- rendering ----------

/** One item as a tile. `src` says where it lives, for the input handlers. */
export function itemTile(loot: Loot, level: number, src: string, extra = '', style = ''): string {
  const [w, h] = loot.size;
  const classes = ['item', lootClass(loot)];
  if (loot.kind === 'gear' && loot.levelReq > level) classes.push('unusable');
  if (extra) classes.push(extra);
  const sockets =
    loot.kind === 'gear' && loot.sockets > 0
      ? `<span class="sockets">${Array.from({ length: loot.sockets }, (_, i) => `<i class="${loot.runes[i] ? 'full' : ''}"></i>`).join('')}</span>`
      : '';
  const unid = loot.kind === 'gear' && !loot.identified && loot.affixes.length > 0 ? '<span class="badge unid">?</span>' : '';
  const emp = loot.kind === 'gear' && loot.empower > 0 ? `<span class="badge emp">+${loot.empower}</span>` : '';
  return `<div class="${classes.join(' ')}" data-uid="${esc(loot.uid)}" data-src="${src}" style="width:${w * CELL}px;height:${h * CELL}px;${style}">${lootIcon(loot)}${sockets}${unid}${emp}</div>`;
}

export function inventoryHtml(run: RunState): string {
  const inv = run.inventory;
  const slots = EQUIP_SLOTS.map((slot) => {
    const box = DOLL[slot];
    const gear = inv.equipped[slot];
    // A two-hander shows greyed in the shield hand too, like D2.
    const ghost2h = slot === 'offHand' && !gear && !leavesOffHand(inv.equipped.mainHand);
    const inner = gear
      ? itemTile(gear, run.level, 'slot', '', 'position:static')
      : ghost2h
        ? `<div class="twohand-ghost">${lootIcon(inv.equipped.mainHand!)}</div>`
        : `<div class="slot-empty">${slotIcon(box.icon)}</div>`;
    return `<div class="slot" data-drop="slot" data-slot="${slot}" style="left:${box.x * CELL}px;top:${box.y * CELL}px;width:${box.w * CELL}px;height:${box.h * CELL}px">${inner}</div>`;
  }).join('');

  const altar = [nav.altar.sacrifice, nav.altar.target];
  const backpack = inv.backpack
    .map((p) => {
      const marks = [inv.relicSlots.includes(p.loot.uid) ? 'slotted' : '', altar.includes(p.loot.uid) ? 'on-altar' : ''].filter(Boolean).join(' ');
      return itemTile(p.loot, run.level, 'backpack', marks, `left:${p.x * CELL}px;top:${p.y * CELL}px`);
    })
    .join('');

  return `<div class="d2-panel right-panel inventory">
    <div class="panel-title">Inventory</div>
    <div class="doll" style="width:${BACKPACK_COLS * CELL}px;height:${DOLL_H * CELL}px">${slots}</div>
    <div class="backpack" data-drop="backpack" style="width:${BACKPACK_COLS * CELL}px;height:${BACKPACK_ROWS * CELL}px">${backpack}<div class="drop-hint" hidden></div></div>
    <div class="inv-foot">
      <span class="gold-box">${run.gold} gold</span>
      <button class="small" data-action="sort">Sort</button>
      <div class="discard" data-drop="discard" data-tip="${esc('<div class="tt-row"><div class="tt"><div class="tt-white">Discard</div><div class="tt-muted">Drop an item here to throw it away.</div></div></div>')}">Discard</div>
    </div>
    <p class="inv-help muted small">Click: pick up and place · right-click: equip · runes go on gear${inventoryContext.merchantOpen ? ' · Shift+click: sell' : inventoryContext.seerOpen ? ' · Shift+click: to the altar' : ''}</p>
  </div>`;
}

// ---------- looking things up ----------

export function findLoot(run: RunState, uid: string): { loot: Loot; where: string; slot?: EquipSlot } | undefined {
  for (const slot of EQUIP_SLOTS) {
    const gear = run.inventory.equipped[slot];
    if (gear?.uid === uid) return { loot: gear, where: 'slot', slot };
  }
  const placed = run.inventory.backpack.find((p) => p.loot.uid === uid);
  if (placed) return { loot: placed.loot, where: 'backpack' };
  const shop = run.merchant?.stock.find((l) => l.uid === uid);
  if (shop) return { loot: shop, where: 'shop' };
  const back = run.merchant?.buyback.find((l) => l.uid === uid);
  if (back) return { loot: back, where: 'buyback' };
  const extra = extraLoot.get(uid);
  if (extra) return { loot: extra.loot, where: 'extra' };
  return undefined;
}

function tooltipFor(run: RunState, uid: string, src: string): string {
  const found = findLoot(run, uid);
  if (!found) return '';
  const { loot } = found;
  const worn = [...equippedGear(run.inventory), ...backpackCharms(run.inventory)];
  const ctx: TooltipContext = { level: run.level, slottedRelics: run.inventory.relicSlots, worn, ...extraLoot.get(uid)?.ctx };
  if (src === 'shop') ctx.price = `Buy for ${buyPrice(loot)} gold (click)`;
  if (src === 'buyback') ctx.price = `Buy back for ${sellPrice(loot)} gold (click)`;
  if (src === 'backpack' && inventoryContext.merchantOpen) ctx.price = `Sells for ${sellPrice(loot)} gold (Shift+click)`;
  if (src === 'altar') ctx.hints = ['Click to take it off the altar'];
  if (src === 'seer-id' && loot.kind === 'gear') ctx.price = `Identify for ${identifyPrice(loot)} gold (click)`;
  if (src === 'backpack' && loot.kind === 'relic') ctx.hints = ['Right-click to slot or unslot'];
  if (src === 'slot') ctx.hints = ['Right-click to take off'];
  if (src === 'backpack' && loot.kind === 'gear' && canDualWield(loot, run.classId)) ctx.hints = ['Can be held in the off-hand as a second weapon'];
  let html = lootTooltip(loot, ctx);
  // Compare with what's worn in the same place.
  if (loot.kind === 'gear' && src !== 'slot') {
    const wornHere = slotsForGear(loot, run.classId)
      .map((s) => run.inventory.equipped[s])
      .filter((g): g is GearInstance => !!g && g.uid !== uid);
    for (const g of wornHere) html += lootTooltip(g, { level: run.level, heading: 'Equipped', worn });
  }
  return `<div class="tt-row">${html}</div>`;
}

// ---------- input ----------

interface Held {
  uid: string;
  src: 'backpack' | 'slot';
  slot?: EquipSlot;
  loot: Loot;
  downAt: { x: number; y: number };
  moved: boolean;
  /** True once the press that lifted the item has been released (click-to-carry). */
  carried: boolean;
  ghost: HTMLDivElement;
}
let held: Held | null = null;

function run(): RunState | null {
  return store.run && store.run.phase !== 'ended' ? store.run : null;
}

function release(): void {
  if (!held) return;
  held.ghost.remove();
  document.querySelectorAll('.item.lifted').forEach((el) => el.classList.remove('lifted'));
  const hint = document.querySelector<HTMLDivElement>('.backpack .drop-hint');
  if (hint) hint.hidden = true;
  frame.classList.remove('holding');
  held = null;
}

function lift(state: RunState, el: HTMLElement, e: PointerEvent): void {
  const uid = el.dataset.uid ?? '';
  const found = findLoot(state, uid);
  if (!found || (found.where !== 'backpack' && found.where !== 'slot')) return;
  const ghost = document.createElement('div');
  ghost.className = 'ghost-holder';
  ghost.innerHTML = itemTile(found.loot, state.level, 'ghost', 'ghost', 'position:static');
  frame.append(ghost);
  el.classList.add('lifted');
  frame.classList.add('holding');
  held = { uid, src: found.where, slot: found.slot, loot: found.loot, downAt: { x: e.clientX, y: e.clientY }, moved: false, carried: false, ghost };
  hideTooltip();
  moveGhost(e);
}

function moveGhost(e: PointerEvent): void {
  if (!held) return;
  const { x, y } = toFrame(e.clientX, e.clientY);
  const [w, h] = held.loot.size;
  held.ghost.style.left = `${x - (w * CELL) / 2}px`;
  held.ghost.style.top = `${y - (h * CELL) / 2}px`;
  if (Math.hypot(e.clientX - held.downAt.x, e.clientY - held.downAt.y) > 6) held.moved = true;
  // Show where the item would land in the backpack.
  const state = run();
  const hint = document.querySelector<HTMLDivElement>('.backpack .drop-hint');
  const pack = document.querySelector<HTMLDivElement>('.backpack');
  if (!state || !hint || !pack) return;
  const under = document.elementFromPoint(e.clientX, e.clientY);
  if (!under?.closest('.backpack')) {
    hint.hidden = true;
    return;
  }
  const cell = cellAt(pack, e, held.loot.size);
  const ok = fitsAt(state.inventory, held.loot.size, cell.x, cell.y, held.src === 'backpack' ? held.uid : undefined);
  hint.hidden = false;
  hint.className = `drop-hint ${ok ? 'ok' : 'bad'}`;
  hint.style.cssText = `left:${cell.x * CELL}px;top:${cell.y * CELL}px;width:${w * CELL}px;height:${h * CELL}px`;
}

function cellAt(pack: Element, e: PointerEvent, size: [number, number]): { x: number; y: number } {
  const local = toElement(pack, e.clientX, e.clientY);
  const x = Math.round(local.x / CELL - size[0] / 2);
  const y = Math.round(local.y / CELL - size[1] / 2);
  return { x: Math.max(0, Math.min(BACKPACK_COLS - size[0], x)), y: Math.max(0, Math.min(BACKPACK_ROWS - size[1], y)) };
}

async function drop(state: RunState, h: Held, e: PointerEvent): Promise<void> {
  const under = document.elementFromPoint(e.clientX, e.clientY) as HTMLElement | null;
  if (!under) return;

  // A rune dropped on a piece of gear goes into its next socket.
  if (h.loot.kind === 'rune') {
    const target = under.closest<HTMLElement>('.item[data-uid]');
    const gear = target && target.dataset.uid !== h.uid ? findLoot(state, target.dataset.uid ?? '') : undefined;
    if (gear && gear.loot.kind === 'gear' && (gear.where === 'backpack' || gear.where === 'slot')) {
      const g = gear.loot;
      // Say no before asking, when the rune can't go in anyway.
      if (!socketCategory(g.slot)) return void toast('Runes only go into weapons, body armor, helms and shields', 'error');
      if (g.runeword) return void toast('This item is already a runeword', 'error');
      if (g.runes.length >= g.sockets) return void toast(g.sockets === 0 ? 'This item has no sockets' : 'All sockets are full', 'error');
      const ok = await confirm('Socket the rune?', `<p>Put <b class="r-rune">${esc(h.loot.name)}</b> into <b class="${lootClass(gear.loot)}">${esc(gear.loot.name)}</b>?</p><p class="muted">Socketing is permanent: the rune can't be taken out again.</p>`, 'Socket');
      if (!ok) return;
      const result = act(state, { t: 'socket', gear: gear.loot.uid, rune: h.uid });
      if (report(result)) {
        if (result.ok && result.runeword) {
          toast(result.newDiscovery ? `Runeword discovered: ${result.runeword.name}! Added to your Codex.` : `Runeword formed: ${result.runeword.name}`, 'good');
        } else toast(`${h.loot.name} socketed`, 'good');
        store.changed();
      }
      return;
    }
  }

  // A scroll dropped on a piece of gear empowers it (or tries to, past +6).
  if (h.loot.kind === 'scroll') {
    const target = under.closest<HTMLElement>('.item[data-uid]');
    const gear = target && target.dataset.uid !== h.uid ? findLoot(state, target.dataset.uid ?? '') : undefined;
    if (gear && gear.loot.kind === 'gear' && (gear.where === 'backpack' || gear.where === 'slot')) {
      const g = gear.loot;
      const preview = scrollPreview(state, h.uid, g.uid);
      if (typeof preview === 'string') return void toast(preview, 'error');
      const pct = Math.round(preview.chance * 100);
      const risk =
        preview.chance < 1
          ? `<p class="warn">${pct}% chance to succeed. If it fails, <b>${esc(g.name)}</b> loses all its Empower (+${g.empower} → +0).</p>`
          : '<p class="muted">Up to +6 this always works.</p>';
      const ok = await confirm(
        'Read the scroll?',
        `<p>Empower <b class="${lootClass(g)}">${esc(g.name)}</b> from +${g.empower} to <b class="gold">+${preview.to}</b>.</p>${risk}<p class="muted">The scroll is used up either way.</p>`,
        preview.chance < 1 ? `Risk it (${pct}%)` : 'Empower',
      );
      if (!ok) return;
      // Online the server reads it (the outcome is a roll).
      const done = await roll(state, { t: 'scroll', scroll: h.uid, target: g.uid });
      const result = done?.result;
      if (result && report(result)) {
        if (result.success) toast(`${g.name} is empowered to +${result.to}`, 'good');
        else toast(`The scroll crumbles! ${g.name} loses its Empower (+${result.from} → +0)`, 'error');
        store.changed();
      }
      return;
    }
  }

  const zone = under.closest<HTMLElement>('[data-drop]');
  switch (zone?.dataset.drop) {
    case 'backpack': {
      const cell = cellAt(zone, e, h.loot.size);
      if (h.src === 'backpack') {
        if (!act(state, { t: 'move', uid: h.uid, x: cell.x, y: cell.y })) return void toast('No room there', 'error');
      } else {
        if (!fitsAt(state.inventory, h.loot.size, cell.x, cell.y)) return void toast('No room there', 'error');
        if (!report(act(state, { t: 'unequip', slot: h.slot! }))) return;
        act(state, { t: 'move', uid: h.uid, x: cell.x, y: cell.y });
      }
      store.changed();
      return;
    }
    case 'slot': {
      const slot = zone.dataset.slot as EquipSlot;
      if (h.loot.kind !== 'gear') return void toast(h.loot.kind === 'relic' ? 'Relics go in the relic slots' : h.loot.kind === 'scroll' ? 'Drop the scroll on the item to empower' : 'Runes go into sockets: drop it on an item', 'error');
      if (h.src === 'slot') {
        if (h.slot === slot) return;
        if (!slotsForGear(h.loot, state.classId).includes(slot)) return void toast(`Goes in the ${SLOT_LABEL[h.loot.slot]} slot`, 'error');
        if (!report(act(state, { t: 'unequip', slot: h.slot! }))) return;
      }
      report(act(state, { t: 'equip', uid: h.uid, slot }));
      store.changed();
      return;
    }
    case 'relic': {
      if (h.loot.kind !== 'relic') return void toast('Only relics go in relic slots', 'error');
      const slots = [...state.inventory.relicSlots];
      if (slots.includes(h.uid)) return;
      const index = Number(zone.dataset.index ?? 0);
      if (index < slots.length) slots[index] = h.uid;
      else slots.push(h.uid);
      if (report(act(state, { t: 'relics', uids: slots }))) store.changed();
      return;
    }
    case 'altar': {
      putOnAltar(h.loot, h.src, zone.dataset.role === 'sacrifice' ? 'sacrifice' : 'target');
      return;
    }
    case 'sell': {
      if (h.src === 'slot' && !report(act(state, { t: 'unequip', slot: h.slot! }))) return;
      const sold = await roll(state, { t: 'sell', uid: h.uid });
      if (sold && report(sold.result, `Sold ${h.loot.name} for ${sellPrice(h.loot)} gold`)) store.changed();
      return;
    }
    case 'discard': {
      const ok = await confirm('Throw it away?', `<p><b class="${lootClass(h.loot)}">${esc(h.loot.name)}</b> will be gone for good.</p><p class="muted">Selling it at the merchant gets you ${sellPrice(h.loot)} gold instead.</p>`, 'Throw away');
      if (!ok) return;
      if (h.src === 'slot' && !report(act(state, { t: 'unequip', slot: h.slot! }))) return;
      if (report(act(state, { t: 'discard', uid: h.uid }))) store.changed();
      return;
    }
    default:
      return;
  }
}

/** Places an item on the Seer's altar. It stays in the inventory until the Seer acts. */
export function putOnAltar(loot: Loot, src: string, role: 'sacrifice' | 'target'): void {
  if (loot.kind !== 'gear' || loot.slot === 'charm') return void toast('Only gear goes on the altar (not charms, relics or runes)', 'error');
  if (role === 'sacrifice' && src !== 'backpack') return void toast('The sacrifice must come from your backpack', 'error');
  nav.altar[role] = loot.uid;
  const other = role === 'sacrifice' ? 'target' : 'sacrifice';
  if (nav.altar[other] === loot.uid) nav.altar[other] = null;
  nav.render();
}

/** Shift+click: send an item to the open merchant (sell) or the Seer (altar). */
function sendTo(state: RunState, el: HTMLElement): boolean {
  const found = findLoot(state, el.dataset.uid ?? '');
  if (!found || (found.where !== 'backpack' && found.where !== 'slot')) return false;
  const { loot } = found;
  if (inventoryContext.merchantOpen && found.where === 'backpack') {
    void roll(state, { t: 'sell', uid: loot.uid }).then((sold) => {
      if (sold && report(sold.result, `Sold ${loot.name} for ${sellPrice(loot)} gold`)) store.changed();
    });
    return true;
  }
  if (inventoryContext.seerOpen) {
    const role = found.where === 'backpack' && !nav.altar.sacrifice && nav.altar.target !== loot.uid ? 'sacrifice' : 'target';
    putOnAltar(loot, found.where, role);
    return true;
  }
  return false;
}

/** Right-click or double-click: the obvious action for an item. */
function quickAction(state: RunState, el: HTMLElement): void {
  const uid = el.dataset.uid ?? '';
  const src = el.dataset.src;
  const found = findLoot(state, uid);
  if (!found) return;
  const { loot } = found;
  if (src === 'slot' && found.slot) {
    if (report(act(state, { t: 'unequip', slot: found.slot }))) store.changed();
  } else if (src === 'relicslot') {
    if (report(act(state, { t: 'relics', uids: state.inventory.relicSlots.filter((id) => id !== uid) }))) store.changed();
  } else if (src === 'backpack') {
    if (loot.kind === 'gear') {
      if (loot.slot === 'charm') return void toast('Charms work from your backpack', 'info');
      if (report(act(state, { t: 'equip', uid }))) store.changed();
    } else if (loot.kind === 'relic') {
      const slots = state.inventory.relicSlots;
      const next = slots.includes(uid) ? slots.filter((id) => id !== uid) : [...slots, uid];
      if (report(act(state, { t: 'relics', uids: next }))) store.changed();
    } else {
      toast('Drag the rune onto an item with a free socket', 'info');
    }
  }
}

/** Wires the inventory's pointer input once, for every screen that shows it. */
export function initInventoryInput(): void {
  frame.addEventListener('pointerdown', (e) => {
    const state = run();
    if (!state || e.button !== 0) return;
    const el = (e.target as HTMLElement).closest<HTMLElement>('.item[data-uid]');
    if (held) {
      // Second click while carrying: handled on pointerup.
      return;
    }
    if (!el) return;
    const src = el.dataset.src;
    if (src === 'relicslot') return quickAction(state, el);
    if (src === 'altar') {
      if (el.dataset.role === 'sacrifice') nav.altar.sacrifice = null;
      else nav.altar.target = null;
      nav.render();
      return;
    }
    if ((src === 'backpack' || src === 'slot') && (e.shiftKey || ((e.ctrlKey || e.metaKey) && inventoryContext.merchantOpen))) {
      if (sendTo(state, el)) return;
    }
    if (src === 'backpack' || src === 'slot') {
      e.preventDefault();
      lift(state, el, e);
    }
  });

  frame.addEventListener('pointermove', (e) => {
    const state = run();
    if (held) return moveGhost(e);
    if (!state) return;
    const el = (e.target as HTMLElement).closest<HTMLElement>('[data-uid], [data-tip]');
    if (!el) return hideTooltip();
    const html = el.dataset.uid ? tooltipFor(state, el.dataset.uid, el.dataset.src ?? '') : (el.dataset.tip ?? '');
    if (html) showTooltip(html, e.clientX, e.clientY);
    else hideTooltip();
  });

  frame.addEventListener('pointerleave', () => hideTooltip());

  frame.addEventListener('pointerup', (e) => {
    const state = run();
    if (!held || !state) return;
    if (!held.carried && !held.moved) {
      // A plain click lifted it: keep carrying until the next click.
      held.carried = true;
      return;
    }
    const h = held;
    release();
    void drop(state, h, e);
  });

  frame.addEventListener('contextmenu', (e) => {
    const state = run();
    if (!state) return;
    const el = (e.target as HTMLElement).closest<HTMLElement>('.item[data-uid]');
    if (held) {
      e.preventDefault();
      release();
      return;
    }
    if (!el) return;
    e.preventDefault();
    quickAction(state, el);
  });

  frame.addEventListener('dblclick', (e) => {
    const state = run();
    const el = (e.target as HTMLElement).closest<HTMLElement>('.item[data-uid]');
    if (!state || !el || held) return;
    quickAction(state, el);
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') release();
  });

  frame.addEventListener('click', (e) => {
    const state = run();
    if (!state) return;
    const target = e.target as HTMLElement;
    if (target.closest('[data-action="sort"]')) {
      act(state, { t: 'sort' });
      store.changed();
      return;
    }
  });
}

/** Drops whatever is being carried (when the screen changes). */
export function releaseHeld(): void {
  release();
}
