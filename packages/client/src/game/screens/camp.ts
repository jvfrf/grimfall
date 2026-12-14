/**
 * The camp between rounds, as a D2 town: a scene with the Merchant, the Gambler,
 * the Seer, the Codex and the waypoint to click on. Their windows stay docked on
 * the left and the inventory (or skill tree) on the right, so the camp is always
 * in view between them; the control bar runs along the bottom.
 */
import { stockMerchant } from '../act';
import { BASES, currentOpponent, type RunState } from '@grimfall/core';
import { heroSheets } from '../../looks';
import { layeredCampArt, layeredCampReady, layeredLook, skinIsLayered } from '../../layered';
import { artInfo } from '../../sprites';
import { esc } from '../format';
import { inventoryContext, inventoryHtml } from '../inventory';
import { nav, type LeftPanel } from '../nav';
import { store } from '../store';
import { barHtml, mapTextHtml } from './hud';
import { leftPanelHtml, onLeftPanelClick } from './panels';
import { skillsHtml } from './skills';
import { cosmeticCss, fireArt } from '../../cosmetics';
import { online } from '../online';

interface Npc {
  id: LeftPanel;
  name: string;
  role: string;
  x: number;
  y: number;
}

/**
 * Where everyone stands in camp (frame pixels). The side windows are always
 * open, so the camp gathers in the middle third of the screen (x 420–860),
 * around the fire.
 */
const NPCS: Npc[] = [
  { id: 'road', name: 'Waypoint', role: 'The road ahead', x: 640, y: 150 },
  { id: 'seer', name: 'The Seer', role: 'Identify · Absorb', x: 505, y: 275 },
  { id: 'codex', name: 'Codex', role: 'Runes and runewords', x: 780, y: 275 },
  { id: 'merchant', name: 'Merchant', role: 'Buys and sells', x: 520, y: 520 },
  { id: 'gambler', name: 'Gambler', role: 'Unknown items and runes', x: 770, y: 520 },
];

/** The camp column (x 420–860) is a Blender render, art/blender/camp.py; people stand on it as sprites. */
const CAMP_LEFT = 420;

/**
 * An animated sprite for someone standing in camp: the sheet's one row of idle frames, stepped
 * through with CSS. Positioned so the sprite's feet land on the button's feet (40, 110).
 */
function campSprite(name: string, fps = 6): string {
  const art = artInfo(name);
  if (!art) return '';
  return campSpriteFrom(art.url, art.json, fps);
}

/** The same, from an image URL and its layout (a stacked layered figure). */
function campSpriteFrom(url: string, json: { cell: number; anchor: [number, number]; rows: Record<string, { frames: number }> }, fps = 6): string {
  const { cell, anchor, rows } = json;
  const frames = rows['front:idle']?.frames ?? 1;
  const style = [
    `left:${40 - anchor[0]}px`, `top:${110 - anchor[1]}px`, `width:${cell}px`, `height:${cell}px`,
    `background-image:url('${url}')`, `--frames:${frames}`, `--cell:${cell}px`, `animation-duration:${(frames / fps).toFixed(2)}s`,
  ].join(';');
  return `<span class="npc-sprite" style="${style}"></span>`;
}

/** The player's camp figure: their armour tier and weapon, as in the arena (shields are left off in camp). */
function playerSprite(run: RunState): string {
  const worn = Object.entries(run.inventory.equipped).map(([slot, it]) => ({ slot, baseId: it?.baseId }));
  // an armour dye (Ash shop) recolours the figure the same way it does in fights
  const dye = cosmeticCss(run.dye);
  // a layered hero (D2-style pieces): stacked once for this gear; until then the whole sheet stands in
  const look = run.skin && !skinIsLayered(run.skin) ? undefined : layeredLook(run.classId, worn, true, run.skin);
  if (look) {
    const ready = layeredCampReady(look.key);
    if (ready) {
      const html = campSpriteFrom(ready.url, ready.index, 6);
      return dye ? html.replace('style="', `style="filter:${dye};`) : html;
    }
    void layeredCampArt(look).then((art) => {
      const el = document.querySelector('.player-figure');
      if (!art || !el) return;
      const html = campSpriteFrom(art.url, art.index, 6);
      el.querySelector('.npc-sprite')?.remove();
      el.querySelector('.npc-figure')?.remove();
      el.insertAdjacentHTML('beforeend', dye ? html.replace('style="', `style="filter:${dye};`) : html);
      el.classList.add('has-sprite');
    });
  }
  for (const name of [...heroSheets(run.classId, worn, '_camp', run.skin).body, 'reaver_light_camp']) {
    const html = campSprite(name, 6);
    if (html) return dye ? html.replace('style="', `style="filter:${dye};`) : html;
  }
  return '';
}

/** The camp fire's colour: a fire bought in the Ash shop (online accounts that wear one). */
function campFireStyle(): string {
  const css = cosmeticCss(online.me?.cosmetics?.fire);
  return css ? `filter:${css}` : '';
}

function sceneHtml(run: RunState): string {
  const next = currentOpponent(run);
  const backdrop = artInfo('camp_town');
  const figures = NPCS.map((n) => {
    const label = n.id === 'road' && next ? `Next: ${next.name}` : n.role;
    const sprite = backdrop && n.id !== 'road' && n.id !== 'codex' ? campSprite(`camp_${n.id}`, n.id === 'gambler' ? 7 : 5) : '';
    return `<button class="npc npc-${n.id} ${nav.left === n.id ? 'active' : ''} ${sprite ? 'has-sprite' : ''}" data-npc="${n.id}" style="left:${n.x}px;top:${n.y}px">
      <span class="npc-shadow"></span>${sprite || '<span class="npc-figure"></span>'}
      <span class="npc-label"><b>${esc(n.name)}</b><small>${esc(label)}</small></span>
    </button>`;
  }).join('');
  // the player's own class in the armour they wear (the Reaver's if a class has no camp art yet)
  const player = backdrop ? playerSprite(run) : '';
  if (backdrop) {
    // the rendered camp: palisade, waypoint, tents, the wagon, the Gambler's table, the lectern and the fire
    return `<div class="scene town has-art">
      <img class="camp-art" src="${backdrop.url}" alt="" style="left:${CAMP_LEFT}px;width:${backdrop.json.width}px;height:${backdrop.json.height}px">
      <div class="campfire art ${fireArt() ? 'rendered' : ''}" style="${campFireStyle()}"><span class="fire-glow"></span>${fireArt() || '<span class="flame f1"></span><span class="flame f2"></span><span class="flame f3"></span>'}</div>
      <div class="wp-glow"></div>
      <button class="player-figure cls-${run.classId} ${player ? 'has-sprite' : ''}" data-npc="character" title="Character (C)"><span class="npc-shadow"></span>${player || '<span class="npc-figure"></span>'}</button>
      ${figures}
    </div>`;
  }
  return `<div class="scene town">
    <div class="tent t1"></div><div class="tent t2"></div>
    <div class="palisade"></div>
    <div class="torch" style="left:445px;top:160px"></div><div class="torch" style="left:830px;top:160px"></div>
    <div class="campfire"><span class="fire-glow"></span><span class="logs"></span><span class="flame f1"></span><span class="flame f2"></span><span class="flame f3"></span></div>
    <button class="player-figure cls-${run.classId}" data-npc="character" title="Character (C)"><span class="npc-shadow"></span><span class="npc-figure"></span></button>
    ${figures}
  </div>`;
}

/** Panels and the bar, shared by every in-run screen that isn't a fight. */
export function panelsHtml(run: RunState): string {
  inventoryContext.merchantOpen = nav.left === 'merchant';
  inventoryContext.seerOpen = nav.left === 'seer';
  const right = nav.right === 'skills' ? skillsHtml(run) : inventoryHtml(run);
  return `${leftPanelHtml(run, nav.left)}${right}${barHtml(run)}`;
}

export function campHtml(run: RunState): string {
  stockMerchant(run);
  return `<div class="screen camp-screen">
    ${sceneHtml(run)}
    ${mapTextHtml(run)}
    ${panelsHtml(run)}
  </div>`;
}

export async function onCampClick(run: RunState, target: HTMLElement): Promise<boolean> {
  const npc = target.closest<HTMLElement>('[data-npc]');
  if (npc) {
    nav.openLeft(npc.dataset.npc as LeftPanel);
    return true;
  }
  return onLeftPanelClick(run, target);
}
