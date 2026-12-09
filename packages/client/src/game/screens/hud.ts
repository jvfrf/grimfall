/**
 * The D2 control panel along the bottom of the screen: the life orb on the left,
 * the soul-stone orb on the right, the relic belt and the panel buttons between
 * them, and the road's twelve rounds as the "experience" bar.
 */
import { soundHtml } from './sound';
import { RELIC_SLOTS, ROUNDS, START_SOUL_STONES, ZONES, computeStats, cycleOf, roundInCycle, runBuild, skillPointsLeft, type RunState } from '@grimfall/core';
import { esc } from '../format';
import { itemTile } from '../inventory';
import { nav } from '../nav';
import { store } from '../store';
import { modal } from '../ui';

export const BAR_H = 88;

/** The zone a round is fought in (each cycle can draw new zones; the throne is always the Hollow Throne). */
export function zoneName(run: RunState, round = run.round): string {
  const at = roundInCycle(round);
  if (at >= 10) return 'The Hollow Throne';
  const zone = run.schedule[round - 1]?.zone ?? (at <= 5 ? run.zones.outer : run.zones.depths);
  return ZONES[zone]?.name ?? '';
}

/** The first round of the cycle a round belongs to. */
export function cycleStart(round: number): number {
  return (cycleOf(round) - 1) * ROUNDS + 1;
}

function orb(kind: 'life' | 'soul', fill: number, big: string, small: string, tip: string): string {
  const pct = Math.max(0, Math.min(1, fill)) * 100;
  return `<div class="orb orb-${kind}" data-tip="${esc(`<div class="tt-row"><div class="tt">${tip}</div></div>`)}">
    <div class="orb-fill" id="orb-${kind}-fill" style="height:${pct}%"></div>
    <div class="orb-glass"></div>
    <div class="orb-text"><b id="orb-${kind}-big">${esc(big)}</b><span>${esc(small)}</span></div>
  </div>`;
}

/** The life orb's contents during a fight are updated directly, without redrawing. */
export function setLifeOrb(hp: number, max: number): void {
  const fill = document.getElementById('orb-life-fill');
  const big = document.getElementById('orb-life-big');
  if (fill) fill.style.height = `${Math.max(0, Math.min(1, hp / max)) * 100}%`;
  if (big) big.textContent = `${Math.round(hp)}`;
}

export interface BarOptions {
  /** Show the panel buttons and relic belt (not during a fight). */
  controls?: boolean;
  /** Life to show instead of full (during a fight). */
  life?: { hp: number; max: number };
  /** How things stood before a fight, so the replay doesn't give the result away. */
  before?: { soulStones: number; level: number; gold: number; historyCount: number; round: number };
}

export function barHtml(run: RunState, opts: BarOptions = { controls: true }): string {
  const maxHp = Math.round(computeStats(runBuild(run)).maxHp);
  const life = opts.life ?? { hp: maxHp, max: maxHp };
  const b = opts.before;
  const soulStones = b?.soulStones ?? run.soulStones;
  const level = b?.level ?? run.level;
  const gold = b?.gold ?? run.gold;
  const history = b ? run.history.slice(0, b.historyCount) : run.history;
  const currentRound = b?.round ?? run.round;
  const stones = Array.from({ length: START_SOUL_STONES }, (_, i) => `<i class="${i < soulStones ? 'whole' : 'broken'}"></i>`).join('');
  const points = skillPointsLeft(run);

  // The bar shows the cycle you're in.
  const first = cycleStart(currentRound);
  const segments = Array.from({ length: ROUNDS }, (_, i) => {
    const round = first + i;
    const records = history.filter((h) => h.round === round);
    const cls = records.some((r) => r.won) ? 'won' : records.length ? 'lost' : round === currentRound && (b || run.phase !== 'ended') ? 'current' : '';
    const boss = [5, 9, 10, 11, 12].includes(i + 1) ? ' boss' : '';
    return `<i class="${cls}${boss}"></i>`;
  }).join('');

  const belt = Array.from({ length: RELIC_SLOTS }, (_, i) => {
    const uid = run.inventory.relicSlots[i];
    const loot = uid ? run.inventory.backpack.find((p) => p.loot.uid === uid)?.loot : undefined;
    return `<div class="belt-slot" data-drop="relic" data-index="${i}" data-tip="${loot ? '' : esc('<div class="tt-row"><div class="tt"><div class="tt-name r-relic">Relic slot</div><div class="tt-muted">Drag a relic here to bring it to the next fight. Single use.</div></div></div>')}">${loot ? itemTile(loot, run.level, 'relicslot', '', 'position:static') : `<span>${i + 1}</span>`}</div>`;
  }).join('');

  const buttons: [string, string, string, boolean][] = [
    ['character', 'C', 'Character', nav.left === 'character'],
    ['inventory', 'I', 'Inventory', nav.right === 'inventory'],
    ['skills', 'S', 'Skills', nav.right === 'skills'],
    ['road', 'W', 'Waypoint: the road ahead', nav.left === 'road'],
    ['codex', 'K', 'Codex', nav.left === 'codex'],
    ['menu', 'Esc', 'Menu', false],
  ];
  const mini = buttons
    .map(([id, key, label, on]) => `<button class="mini ${on ? 'on' : ''}" data-panel="${id}" data-tip="${esc(`<div class="tt-row"><div class="tt"><div class="tt-white">${label}</div><div class="tt-muted">Key: ${key}</div></div></div>`)}">${key}</button>`)
    .join('');

  const soulTip = `<div class="tt-name r-unique">Soul stones: ${soulStones} of ${START_SOUL_STONES}</div><div class="tt-muted">Each loss shatters one. When the last breaks, the run ends.</div>`;
  const lifeTip = `<div class="tt-name tt-red">Life: ${maxHp}</div><div class="tt-muted">You start every fight at full life.</div>`;

  return `<div class="ctrl-bar">
    ${orb('life', life.hp / life.max, `${Math.round(life.hp)}`, 'Life', lifeTip)}
    <div class="bar-left">
      <div class="bar-stat">Level <b>${level}</b></div>
      <div class="bar-stat gold">${gold} gold</div>
    </div>
    <div class="bar-center">
      <div class="round-bar" data-tip="${esc(`<div class="tt-row"><div class="tt"><div class="tt-white">Round ${currentRound} · cycle ${cycleOf(currentRound)}</div><div class="tt-muted">This cycle's 12 rounds. Green: won · red: lost · gold: bosses and the throne. Beat the King and a tougher cycle begins.</div></div></div>`)}">${segments}</div>
      ${opts.controls === false ? '' : `<div class="bar-row"><div class="belt">${belt}</div><div class="minis">${mini}</div></div>`}
    </div>
    <div class="bar-right">
      ${opts.controls !== false && points > 0 ? `<button class="new-skill" data-panel="skills">+ New Skill <span>${points}</span></button>` : ''}
    </div>
    ${orb('soul', soulStones / START_SOUL_STONES, `${soulStones}`, 'Soul', soulTip)}
    <div class="orb-stones">${stones}</div>
  </div>`;
}

/** D2's top-right map text: where you are and what's next. */
export function mapTextHtml(run: RunState): string {
  return `<div class="map-text">
    <div class="mt-zone">${esc(zoneName(run))}</div>
    <div>Round ${run.round} · Cycle ${cycleOf(run.round)}</div>
  </div>`;
}

export async function openMenu(): Promise<void> {
  const choice = await modal(
    'Grimfall',
    `<p class="muted center">Your run is saved after every action. You can quit at any time and continue later.</p>${soundHtml()}`,
    [
      { label: 'Abandon run', value: 'abandon' },
      { label: 'Save and exit', value: 'quit' },
      { label: 'Return to game', value: '', primary: true },
    ],
  );
  if (choice === 'quit') {
    store.leaveToTitle();
    nav.go('title');
  }
  if (choice === 'abandon') {
    const sure = await modal('Abandon this run?', '<p>The run ends for good. Runewords you discovered stay in your Codex.</p>', [
      { label: 'Keep playing', value: '', primary: true },
      { label: 'Abandon', value: 'yes' },
    ]);
    if (sure === 'yes') {
      store.abandonRun();
      nav.go('title');
    }
  }
}

/** Panel buttons in the bar (and the same keys on the keyboard). */
export async function onBarClick(target: HTMLElement): Promise<boolean> {
  const panel = target.closest<HTMLElement>('[data-panel]')?.dataset.panel;
  if (!panel) return false;
  await togglePanel(panel);
  return true;
}

export async function togglePanel(panel: string): Promise<void> {
  switch (panel) {
    case 'inventory':
      return nav.openRight('inventory');
    case 'skills':
      return nav.openRight(nav.right === 'skills' ? 'inventory' : 'skills');
    case 'character':
    case 'road':
    case 'codex':
      return nav.openLeft(panel);
    case 'menu':
      return openMenu();
  }
}
