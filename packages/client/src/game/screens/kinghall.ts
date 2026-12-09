/**
 * The King hall (online): every King the player crowned, reigning or retired, with its crown jewels, Reign
 * rating and record, and a replay of each recent defense, played out in the arena from both builds and
 * the fight's seed (the same simulation, so the same fight).
 */
import { CLASSES, buildFromParts, simulateFight, type Build, type FightResult } from '@grimfall/core';
import { Arena } from '../../arena';
import { esc } from '../format';
import { api } from '../online';
import { heroPortrait, portraitHtml } from '../portraits';
import { toast } from '../ui';

export interface HallKing {
  id: string;
  name: string;
  classId: string;
  round: number;
  status: 'reigning' | 'retired';
  jewels: number;
  reign: number;
  defenses: number;
  losses: number;
  crownedAt: string;
  retiredAt: string | null;
  events: { id: string; held: boolean; ash: number; challenger: string; at: string }[];
}

interface Replay {
  result: FightResult;
  left: Build;
  right: Build;
  names: [string, string];
  held: boolean;
}

export const hall = {
  open: false,
  loading: false,
  kings: [] as HallKing[],
  replay: null as Replay | null,
  finished: false,
};

let arena: Arena | null = null;
let creating: Promise<Arena> | null = null;
let shown: Replay | null = null;

export async function openHall(render: () => void): Promise<void> {
  hall.open = true;
  hall.loading = true;
  render();
  try {
    hall.kings = (await api<{ kings: HallKing[] }>('GET', '/kings')).kings;
    await api('POST', '/kings/seen', {});
  } catch (err) {
    toast(err instanceof Error ? err.message : 'Can\'t reach the server', 'error');
  } finally {
    hall.loading = false;
    render();
  }
}

const when = (iso: string): string => new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });

function kingCard(k: HallKing): string {
  const jewels = `<span class="gold">${'◆'.repeat(k.jewels)}</span><span class="muted">${'◇'.repeat(Math.max(0, 3 - k.jewels))}</span>`;
  const events = k.events.length
    ? `<table class="hall-events small">${k.events
        .map((e) => `<tr><td>${when(e.at)}</td><td>${esc(e.challenger)}</td><td>${e.held ? `<span class="ok">Held</span>${e.ash ? ` <span class="gold">+${e.ash} Ash</span>` : ''}` : '<span class="tt-red">Fell</span>'}</td><td><button class="small" data-action="hall-watch" data-id="${esc(e.id)}">Watch</button></td></tr>`)
        .join('')}</table>`
    : '<p class="muted small">No challengers yet.</p>';
  return `<div class="hall-king ${k.status}">
    <div class="scout-head">${portraitHtml(heroPortrait(k.classId, 'heavy'))}
      <div><div class="nf-name">${esc(k.name)}</div>
        <div class="muted small">${esc(CLASSES[k.classId]?.name ?? k.classId)} · crowned at round ${k.round} on ${when(k.crownedAt)}</div>
        <div class="small">${k.status === 'reigning' ? `${jewels} · Reign ${k.reign}` : `<span class="muted">Retired${k.retiredAt ? ` ${when(k.retiredAt)}` : ''}</span>`} · ${k.defenses} held · ${k.losses} lost</div>
      </div></div>
    ${events}
  </div>`;
}

export function hallHtml(): string {
  if (hall.replay) return replayHtml(hall.replay);
  const reigning = hall.kings.filter((k) => k.status === 'reigning');
  const retired = hall.kings.filter((k) => k.status !== 'reigning');
  const body = hall.loading
    ? '<p class="muted">Opening the hall…</p>'
    : hall.kings.length
      ? `${reigning.length ? `<h3>On the throne</h3>${reigning.map(kingCard).join('')}` : ''}${retired.length ? `<h3>Retired</h3>${retired.map(kingCard).join('')}` : ''}`
      : '<p class="muted">No Kings yet. Win round 12 of an online run to be crowned: your build then defends the throne against other players while you\'re away, and every defense it holds pays you Ash.</p>';
  return `<div class="screen title-screen online-screen"><div class="title-block hall">
    <h1 class="logo small-logo">KING HALL</h1>
    <p class="muted small">You hold up to three Kings. Each has three crown jewels; every lost defense shatters one, and a King with none left retires here.</p>
    <div class="hall-list">${body}</div>
    <div class="acc-row acc-foot"><button data-action="hall-back">Back</button></div>
  </div></div>`;
}

function replayHtml(r: Replay): string {
  return `<div class="screen fight-screen hall-replay">
    <div id="replay-host"></div>
    <div class="boss-bar"><div class="boss-info"><div class="boss-name">${esc(r.names[0])} challenges ${esc(r.names[1])}</div></div></div>
    <div class="fight-controls"><button data-action="hall-replay-back">${hall.finished ? 'Back to the hall' : 'Leave'}</button></div>
    ${hall.finished ? `<div class="fight-result panel ${r.held ? 'won' : 'lost'}"><div class="fr-title">${r.held ? 'HELD' : 'FELL'}</div>
      <p class="muted">${r.held ? 'Your King held the throne.' : 'Your King lost this one: a crown jewel shattered.'}</p>
      <div class="fr-buttons"><button data-action="hall-replay-again">Watch again</button><button class="primary" data-action="hall-replay-back">Back to the hall</button></div></div>` : ''}
  </div>`;
}

/** Puts the replay in the arena once its screen is drawn. */
export async function mountReplay(render: () => void): Promise<void> {
  const r = hall.replay;
  if (!r || !document.getElementById('replay-host')) return;
  creating ??= Arena.create(document.createElement('div'), { bars: true }).then((a) => {
    a.onFinish = () => {
      hall.finished = true;
      render();
    };
    return a;
  });
  arena = await creating;
  const host = document.getElementById('replay-host');
  if (!host || hall.replay !== r) return;
  if (!host.contains(arena.canvas)) host.append(arena.canvas);
  if (shown !== r) {
    shown = r;
    hall.finished = false;
    arena.play(r.result, r.left, r.right, { names: r.names, floor: 'throne', zone: 'throne' });
  }
}

/** Clicks in the hall and its replays. Returns false when the click was not the hall's. */
export async function onHallClick(action: string | undefined, target: HTMLElement, render: () => void): Promise<boolean> {
  switch (action) {
    case 'hall-back':
      hall.open = false;
      render();
      return true;
    case 'hall-watch': {
      const id = target.closest<HTMLElement>('[data-id]')?.dataset.id ?? '';
      try {
        const d = await api<{ king: string; kingName: string; challenger: string; challengerName: string; seed: number; held: boolean }>('GET', `/kings/replay/${encodeURIComponent(id)}`);
        const left = JSON.parse(d.challenger) as Build;
        const right = buildFromParts(JSON.parse(d.king), d.kingName);
        hall.replay = { result: simulateFight(left, right, d.seed), left, right, names: [d.challengerName, d.kingName], held: d.held };
        hall.finished = false;
        shown = null;
        render();
      } catch (err) {
        toast(err instanceof Error ? err.message : 'That replay is gone', 'error');
      }
      return true;
    }
    case 'hall-replay-again':
      shown = null;
      hall.finished = false;
      render();
      return true;
    case 'hall-replay-back':
      arena?.pause();
      hall.replay = null;
      shown = null;
      render();
      return true;
    default:
      return false;
  }
}
