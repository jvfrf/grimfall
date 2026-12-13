/** The title screen and class pick. */
import { openSoundSettings } from './sound';
import { CLASSES, SKILL_TREES, cycleOf } from '@grimfall/core';
import { esc } from '../format';
import { nav } from '../nav';
import { lifetimeStats, store, codex } from '../store';
import { confirm, toast } from '../ui';
import { openOnline } from './account';
import { online, startDaily, startOnlineRun } from '../online';
import { artInfo } from '../../sprites';

const CLASS_LIST: { id: string; name: string; blurb: string }[] = [
  { id: 'reaver', name: 'Reaver', blurb: 'A brute in heavy steel. Bleeds foes, hits hard, wears them down behind armor and thorns. His blows cut through armor.' },
  { id: 'huntress', name: 'Huntress', blurb: 'Bow and javelin. Shoots before the enemy can reach her: crits, venom and a hunter\'s instincts. Her arrows pierce armor.' },
  { id: 'pyromancer', name: 'Pyromancer', blurb: 'Fire, frost and lightning from a distance. Burns that stack, ice that slows, a mana shield to hide behind.' },
  { id: 'gravecaller', name: 'Gravecaller', blurb: 'Curses, bone and plague. Weakens the living, drinks their life, rots them from within. Raises no one.' },
  { id: 'templar', name: 'Templar', blurb: 'Shield, faith and retribution. Holy fire that sears the undead; outlasts what it cannot outhit.' },
  { id: 'shadowblade', name: 'Shadowblade', blurb: 'Fast, hard to hit, deadly on a crit. Katars, counters and traps that do the killing.' },
];

export function titleHtml(): string {
  const saved = store.savedRun();
  const stats = lifetimeStats();
  const found = codex().length;
  return `<div class="screen title-screen">
    <div class="title-block">
      <h1 class="logo">GRIMFALL</h1>
      <p class="tagline">Three soul stones. A throne every twelve rounds. No end but yours.</p>
      <div class="menu">
        ${saved ? `<button class="primary big" data-action="continue">Continue run<span class="small muted">Round ${saved.round} (cycle ${cycleOf(saved.round)}) · Level ${saved.level} · ${saved.soulStones} soul stone${saved.soulStones === 1 ? '' : 's'}</span></button>` : ''}
        <button class="${saved ? '' : 'primary '}big" data-action="new">New run</button>
        ${__ONLINE__ ? '<button class="big" data-action="online">Play online<span class="small muted">Early access: your runs on any device</span></button>' : ''}
        <button data-action="sound">Sound</button>
        ${['playtest', 'share', 'web'].includes(import.meta.env.MODE) ? '' : '<a class="button" href="./viewer.html">Fight viewer (dev tool)</a>'}
      </div>
      <p class="muted small">${stats.runs} run${stats.runs === 1 ? '' : 's'} · ${stats.crowns} King${stats.crowns === 1 ? '' : 's'} dethroned · best round ${stats.bestRound || '–'} · ${found} runeword${found === 1 ? '' : 's'} in your Codex</p>
    </div>
    <p class="footer muted small">${__BUILD__}${__ONLINE__ ? '' : ' · offline playtest'}</p>
  </div>`;
}

/** A class in its medium armour, standing and breathing (its camp sprite, drawn larger); a plain shape without art. */
function portrait(id: string): string {
  const art = artInfo(`${id}_medium_camp`);
  if (!art) return `<div class="class-figure cls-${id}"></div>`;
  const { cell, rows } = art.json;
  const frames = rows['front:idle']?.frames ?? 1;
  const style = [`background-image:url('${art.url}')`, `--frames:${frames}`, `--cell:${cell}px`, `width:${cell}px`, `height:${cell}px`, `animation-duration:${(frames / 6).toFixed(2)}s`].join(';');
  return `<div class="class-portrait"><span class="npc-sprite" style="${style}"></span></div>`;
}

export function classPickHtml(): string {
  const cards = CLASS_LIST.map((c) => {
    const ready = !!CLASSES[c.id] && !!SKILL_TREES[c.id];
    return `<button class="class-card${ready ? '' : ' locked'}" data-action="${ready ? 'pick-class' : ''}" data-class="${c.id}" ${ready ? '' : 'disabled'}>
      ${portrait(c.id)}
      <div class="class-name">${esc(c.name)}</div>
      <p class="small">${esc(c.blurb)}</p>
      ${ready ? '<span class="tag">Play</span>' : '<span class="tag muted">Coming in Phase 4</span>'}
    </button>`;
  }).join('');
  return `<div class="screen class-screen">
    <h2 class="screen-title">Choose your class</h2>
    <div class="class-grid">${cards}</div>
    <div class="class-foot">
      <button data-action="back">Back</button>
      ${nav.onlinePick
        ? nav.dailyPick
          ? '<span class="muted small">Today\'s Daily Run: the same seed for everyone, one attempt, Ash only</span>'
          : nav.hardcorePick
            ? '<span class="small"><b class="tt-red">Hardcore run</b>: one soul stone; every chest holds an extra scroll, charm or relic, chests sparkle more and wins pay more gold; its own throne and leaderboards; twice the Ash</span>'
            : '<span class="muted small">Online run: the server picks the seed</span>'
        : '<label class="muted small">Seed (optional, for testing) <input id="seed-input" type="number" min="1" placeholder="random" /></label>'}
    </div>
  </div>`;
}

export async function onMenuClick(target: HTMLElement): Promise<boolean> {
  const action = target.closest<HTMLElement>('[data-action]');
  switch (action?.dataset.action) {
    case 'continue':
      if (store.resume()) nav.go('run');
      return true;
    case 'sound':
      void openSoundSettings();
      return true;
    case 'online':
      await openOnline();
      return true;
    case 'new': {
      if (store.savedRun() && !(await confirm('Start a new run?', '<p>Your current run will be abandoned.</p>', 'Abandon it'))) return true;
      store.abandonRun();
      nav.onlinePick = false;
      nav.dailyPick = false;
      nav.hardcorePick = false;
      nav.go('classPick');
      return true;
    }
    case 'back':
      if (nav.onlinePick) await openOnline();
      else nav.go('title');
      return true;
    case 'pick-class': {
      const seedText = (document.getElementById('seed-input') as HTMLInputElement | null)?.value ?? '';
      const seed = Number(seedText);
      if (nav.onlinePick) {
        // Online, the server picks the seed and starts the run.
        try {
          action.setAttribute('disabled', '');
          const hardcore = nav.hardcorePick && !nav.dailyPick;
          const classId = action.dataset.class ?? 'reaver';
          store.enterOnline(nav.dailyPick ? await startDaily(classId) : await startOnlineRun(classId, true, hardcore));
        } catch (err) {
          action.removeAttribute('disabled');
          toast(err instanceof Error ? err.message : 'Could not start the run', 'error');
          return true;
        }
      } else store.startRun(action.dataset.class ?? 'reaver', seedText && seed > 0 ? Math.floor(seed) : undefined);
      // The bible's order: class, then a first skill point, then a starter chest.
      nav.left = 'seer';
      nav.right = 'skills';
      nav.go('run');
      return true;
    }
    default:
      return false;
  }
}
