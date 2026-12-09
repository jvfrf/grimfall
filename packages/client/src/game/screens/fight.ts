/**
 * Fighting a round: a last look at the opponent, then the replay in the arena,
 * then the results (gold, level, soul stones, what did the damage).
 */
import { roll } from '../act';
import { ROUNDS, RELICS, currentOpponent, cycleOf, roundInCycle, fightGold, type RunState } from '@grimfall/core';
import { Arena, type FloorTint } from '../../arena';
import { spriteProgress } from '../../sprites';
import { fightEndSound, fightStartSound } from '../sounds';
import { esc } from '../format';
import { nav } from '../nav';
import { store } from '../store';
import { clearToasts, confirm, report } from '../ui';
import { barHtml, setLifeOrb } from './hud';
import { buildPortrait, opponentPortrait, playerPortrait, portraitHtml } from '../portraits';

let arena: Arena | null = null;
let creating: Promise<Arena> | null = null;
let arenaFor: unknown = null;
let finished = false;
/** Live HP during the replay, kept so redraws (speed button) don't reset the orb. */
let liveHp: [number, number, number, number] = [1, 1, 1, 1];

function setBossBar(hp: number, max: number): void {
  const fill = document.getElementById('boss-fill');
  if (fill) fill.style.width = `${Math.max(0, Math.min(1, hp / max)) * 100}%`;
}

/** The pre-fight check, then the fight itself. */
export async function startFight(run: RunState): Promise<void> {
  const o = currentOpponent(run);
  if (!o) return;
  const relics = run.inventory.relicSlots
    .map((uid) => run.inventory.backpack.find((p) => p.loot.uid === uid)?.loot)
    .flatMap((l) => (l?.kind === 'relic' ? [l] : []));
  const relicList = relics.length
    ? `<ul>${relics.map((r) => `<li><span class="r-relic">${esc(r.name)}</span> <span class="muted small">${esc(RELICS[r.relicId]?.trigger.text ?? '')}</span></li>`).join('')}</ul><p class="muted small">Relics that fire are used up.</p>`
    : '<p class="muted">No relics slotted.</p>';
  const versus = `<div class="versus">${portraitHtml(playerPortrait(run), 'portrait-big')}<span class="vs">vs</span>${portraitHtml(opponentPortrait(o), `portrait-big ${o.rank ? `rank-${o.rank}` : ''}`)}</div>`;
  const ok = await confirm(`Round ${o.round}: ${o.name}`, `${versus}<p class="muted">Once it starts there is nothing more to decide. Your relics:</p>${relicList}`, 'Fight!');
  if (!ok) return;

  const before = { levelBefore: run.level, goldBefore: run.gold, stonesBefore: run.soulStones, historyBefore: run.history.length };
  // Online, the server fights it (it holds the seed) and sends both sides back for the replay.
  const done = await roll(run, { t: 'fight' });
  if (!done || !report(done.result) || !done.result.ok || !done.fight) return;
  const result = done.result;
  const { left, right } = done.fight;
  clearToasts();
  // Back in camp after the fight, the Seer's window is open: new loot to identify comes first (as on any way into camp).
  nav.left = 'seer';
  nav.right = 'inventory';
  nav.altar = { sacrifice: null, target: null };
  const prev = run.schedule.find((r) => r.round === o.round - 1);
  const newZone = o.zone && o.zone !== 'throne' && prev?.zone !== o.zone ? o.zone : undefined;
  nav.fight = { result: result.result, record: result.record, left, right, names: [left.name, o.name], round: o.round, role: o.role, ...(newZone ? { newZone } : {}), ...(o.zone ? { zone: o.zone } : {}), ...(done.throne ? { throne: done.throne } : {}), ...before };
  nav.view = 'fight';
  store.changed();
}

function floorFor(round: number): FloorTint {
  const at = roundInCycle(round);
  return at >= 10 ? 'throne' : at >= 6 ? 'depths' : 'outer';
}

function resultPanel(run: RunState): string {
  const f = nav.fight;
  if (!f) return '';
  const won = f.record.won;
  const ended = run.phase === 'ended';
  const throne = roundInCycle(f.round) === ROUNDS;
  const dethroned = won && throne;
  const lines: string[] = [];
  lines.push(`<li class="gold">+${fightGold(f.round, won)} gold</li>`);
  if (run.level > f.levelBefore) lines.push(`<li>Level up: now level ${run.level} <span class="muted">(+1 skill point)</span></li>`);
  if (!won) lines.push(`<li class="warn">A soul stone shatters. ${run.soulStones} left.</li>`);
  if (f.record.relicsUsed.length) lines.push(`<li>Relics used up: ${esc(f.record.relicsUsed.join(', '))}</li>`);
  if (!ended && run.phase === 'camp' && throne && !won) lines.push(`<li>The King still sits on the throne. Face him again.</li>`);
  if (dethroned) lines.push(`<li class="gold">The King is dethroned. Cycle ${cycleOf(f.round) + 1} begins: everything you face is stronger now.</li>`);
  // Online: a real King's crown, and your own.
  const d = f.throne?.defense;
  if (d && !d.held) lines.push(d.dethroned
    ? `<li class="gold">Its last crown jewel shatters: that King retires to its owner's King hall.</li>`
    : `<li class="gold">A crown jewel shatters: that King has ${d.jewels} left.</li>`);
  if (d?.held) lines.push(`<li>That King holds the throne: a defense for its owner.</li>`);
  if (f.throne?.crowned?.id) {
    lines.push(`<li class="gold">You are crowned! Your build now sits on the throne as it stands, and defends it against other players while you're away. It has 3 crown jewels; each lost defense shatters one.</li>`);
    if (f.throne.crowned.retired) lines.push(`<li class="muted">You hold three Kings at most: your weakest one retires to your King hall.</li>`);
  }
  const mine = f.result.summary[0];
  const sources = Object.entries(mine.damageBySource)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6)
    .map(([k, v]) => `<tr><td>${esc(k)}</td><td>${Math.round(v)}</td></tr>`)
    .join('');
  const title = dethroned ? 'DETHRONED' : won ? 'VICTORY' : ended ? 'FALLEN' : 'DEFEAT';
  const next = ended ? 'See the end of your run' : run.phase === 'loot' ? 'Choose a chest' : 'Back to camp';
  return `<div class="fight-result panel ${won ? 'won' : 'lost'}">
    <div class="fr-title">${title}</div>
    <p class="muted">Round ${f.round} · ${esc(f.names[1])} · ${(f.result.durationMs / 1000).toFixed(1)} s</p>
    <ul class="fr-lines">${lines.join('')}</ul>
    <h3>Your damage</h3>
    <table class="sources">${sources}</table>
    <div class="fr-buttons">
      <button data-action="replay">Watch again</button>
      <button class="primary" data-action="after-fight">${next}</button>
    </div>
  </div>`;
}

export function fightHtml(run: RunState): string {
  return `<div class="screen fight-screen">
    <div id="arena-host">${arena ? '' : '<div class="arena-loading"><span>Loading the arena…</span><span class="arena-loading-bar"><span id="arena-loading-fill"></span></span></div>'}</div>
    <div class="fight-me">
      ${portraitHtml(playerPortrait(run), 'portrait-small')}
      <div><div class="fight-me-name">${esc(nav.fight?.names[0] ?? '')}</div><div class="muted small">Level ${nav.fight?.levelBefore ?? run.level}</div></div>
    </div>
    <div class="boss-bar">
      ${nav.fight ? portraitHtml(buildPortrait(Array.isArray(nav.fight.right) ? nav.fight.right[0]! : nav.fight.right), `portrait-small ${nav.fight.record.rank ? `rank-${nav.fight.record.rank}` : ''}`) : ''}
      <div class="boss-info">
      <div class="boss-name ${nav.fight?.record.rank ? `rank-${nav.fight.record.rank}` : ''}">${esc(nav.fight?.names[1] ?? '')}</div>
      <div class="boss-track"><div id="boss-fill" style="width:${Math.max(0, Math.min(1, liveHp[2] / liveHp[3])) * 100}%"></div></div>
      </div>
    </div>
    ${barHtml(run, {
      controls: false,
      life: { hp: liveHp[0], max: liveHp[1] },
      before: finished || !nav.fight ? undefined : { soulStones: nav.fight.stonesBefore, level: nav.fight.levelBefore, gold: nav.fight.goldBefore, historyCount: nav.fight.historyBefore, round: nav.fight.round },
    })}
    <div class="fight-controls">
      <button data-action="speed">Speed ${store.settings.fightSpeed}×</button>
      <button data-action="skip" ${finished ? 'disabled' : ''}>Skip</button>
    </div>
    ${finished ? resultPanel(run) : ''}
  </div>`;
}

/** Puts the arena on the fight screen and starts the replay (once per fight). */
export async function mountArena(): Promise<void> {
  if (!document.getElementById('arena-host') || !nav.fight) return;
  // Until the replay starts, the life orb shows full life (not a leftover from the last fight).
  if (arenaFor !== nav.fight) {
    const max = nav.fight.result.summary[0].maxHp;
    liveHp = [max, max, 1, 1];
    setLifeOrb(max, max);
  }
  if (!arena) {
    // The first fight waits for the art: show how far it has come instead of a black screen.
    const timer = setInterval(() => {
      const fill = document.getElementById('arena-loading-fill');
      if (fill) fill.style.width = `${Math.round(spriteProgress() * 100)}%`;
    }, 150);
    // One arena for the whole game. Creating it is async (art loading), and the screen can redraw
    // meanwhile, so every caller waits on the same creation instead of starting another.
    creating ??= Arena.create(document.createElement('div'), { bars: false }).then((a) => {
      a.onFinish = () => {
        finished = true;
        if (nav.fight) fightEndSound(nav.fight.result.winner === 0, nav.fight.left.classId, nav.fight.role ?? '');
        nav.render();
      };
      a.onHp = (side, hp, max) => {
        if (side === 0) {
          liveHp[0] = hp;
          liveHp[1] = max;
          setLifeOrb(hp, max);
        } else {
          liveHp[2] = hp;
          liveHp[3] = max;
          setBossBar(hp, max);
        }
      };
      return a;
    });
    void creating.finally(() => clearInterval(timer));
    arena = await creating;
  }
  document.querySelector('#arena-host .arena-loading')?.remove();
  // the screen may have redrawn while we waited: use the host and fight as they are now
  const host = document.getElementById('arena-host');
  const f = nav.fight;
  if (!host || !f) return;
  if (!host.contains(arena.canvas)) host.append(arena.canvas);
  arena.speed = store.settings.fightSpeed;
  if (arenaFor !== f) {
    arenaFor = f;
    finished = false;
    liveHp = [f.result.summary[0].maxHp, f.result.summary[0].maxHp, 1, 1];
    arena.play(f.result, f.left, f.right, { names: f.names, floor: floorFor(f.round), ...(f.zone ? { zone: f.zone } : {}) });
    const a = arena;
    fightStartSound(f.role ?? '', f.newZone, () => a.bossLine('intro'));
    nav.render();
  }
}

export function onFightClick(run: RunState, target: HTMLElement): boolean {
  const action = target.closest<HTMLElement>('[data-action]')?.dataset.action;
  switch (action) {
    case 'speed': {
      const speeds = [1, 2, 3, 5];
      store.settings.fightSpeed = speeds[(speeds.indexOf(store.settings.fightSpeed) + 1) % speeds.length] ?? 1;
      store.saveSettings();
      if (arena) arena.speed = store.settings.fightSpeed;
      nav.render();
      return true;
    }
    case 'skip':
      arena?.skip();
      return true;
    case 'replay': {
      const f = nav.fight;
      if (f && arena) {
        finished = false;
        arena.play(f.result, f.left, f.right, { names: f.names, floor: floorFor(f.round), ...(f.zone ? { zone: f.zone } : {}) });
        nav.render();
      }
      return true;
    }
    case 'after-fight':
      arena?.pause();
      nav.fight = null;
      arenaFor = null;
      finished = false;
      if (run.phase === 'ended') store.finishRun();
      nav.go('run');
      return true;
    default:
      return false;
  }
}
