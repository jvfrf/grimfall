/**
 * The season's leaderboards (online, public): furthest round, most crowns, longest reign, highest Reign
 * rating; per class; Hardcore apart. Click an entry to see its build (relics hidden).
 */
import { CLASSES, type BuildParts } from '@grimfall/core';
import { buildCardHtml } from '../buildcard';
import { esc } from '../format';
import { api } from '../online';
import { toast } from '../ui';
import { bannerSvg } from '../../cosmetics';

type Board = 'round' | 'crowns' | 'reign' | 'rating' | 'daily';

interface Entry {
  rank: number;
  name: string;
  build?: string;
  classId: string;
  value: number;
  open?: { kind: 'run' | 'king'; id: string };
  /** Their banner (Ash shop cosmetic id), if they wear one. */
  banner?: string;
}

const TITLES: Record<Board, [string, (v: number) => string]> = {
  round: ['Furthest round', (v) => `Round ${v}`],
  crowns: ['Most crowns', (v) => `${v} crown${v === 1 ? '' : 's'}`],
  reign: ['Longest reign', (v) => (v >= 48 ? `${Math.floor(v / 24)} days` : `${v} hour${v === 1 ? '' : 's'}`)],
  rating: ['Reign rating', (v) => `${v}`],
  daily: ['Daily Run', (v) => `Round ${v}`],
};

export const boards = {
  open: false,
  loading: false,
  board: 'round' as Board,
  classId: '',
  hardcore: false,
  season: 1,
  /** The Daily Run board's day (UTC). */
  day: '',
  entries: [] as Entry[],
  /** The build being looked at. */
  shown: null as { name: string; owner: string; parts: BuildParts } | null,
};

async function load(render: () => void): Promise<void> {
  boards.loading = true;
  render();
  try {
    if (boards.board === 'daily') {
      // The day's board: display only, no rewards (bible §3).
      const res = await api<{ day: string; entries: { rank: number; name: string; classId: string; round: number; crowns: number; live: boolean; open: { kind: 'run'; id: string } }[] }>('GET', '/boards/daily');
      boards.day = res.day;
      boards.entries = res.entries.map((e) => ({
        rank: e.rank, name: e.name, classId: e.classId, value: e.round, open: e.open,
        build: `${CLASSES[e.classId]?.name ?? e.classId}${e.crowns ? ' · crowned' : ''}${e.live ? ' · still playing' : ''}`,
      }));
    } else {
      const q = new URLSearchParams({ ...(boards.classId ? { class: boards.classId } : {}), ...(boards.hardcore ? { hardcore: '1' } : {}) });
      const res = await api<{ season: number; entries: Entry[] }>('GET', `/boards/${boards.board}?${q}`);
      boards.entries = res.entries;
      boards.season = res.season;
    }
  } catch (err) {
    toast(err instanceof Error ? err.message : 'Can\'t reach the server', 'error');
  } finally {
    boards.loading = false;
    render();
  }
}

export async function openBoards(render: () => void, board?: Board): Promise<void> {
  boards.open = true;
  if (board) boards.board = board;
  boards.shown = null;
  await load(render);
}

export function boardsHtml(): string {
  const [, fmt] = TITLES[boards.board];
  const daily = boards.board === 'daily';
  const tabs = (Object.keys(TITLES) as Board[])
    .map((b) => `<button class="tab ${b === boards.board ? 'active' : ''}" data-action="board-tab" data-board="${b}">${esc(TITLES[b][0])}</button>`)
    .join('');
  const classes = `<select data-action="board-class"><option value="">All classes</option>${Object.entries(CLASSES).map(([id, c]) => `<option value="${esc(id)}" ${id === boards.classId ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>`;
  const rows = boards.entries
    .map((e) => `<tr class="${e.open ? 'clickable' : ''}" ${e.open ? `data-action="board-open" data-kind="${e.open.kind}" data-id="${esc(e.open.id)}" data-name="${esc(e.build ?? CLASSES[e.classId]?.name ?? e.classId)}" data-owner="${esc(e.name)}"` : ''}>
      <td class="muted">${e.rank}</td><td>${bannerSvg(e.banner, 14)}${esc(e.name)}</td><td class="muted">${esc(e.build ?? CLASSES[e.classId]?.name ?? e.classId)}</td><td class="gold">${esc(fmt(e.value))}</td></tr>`)
    .join('');
  const shown = boards.shown
    ? `<div class="board-build">${buildCardHtml(boards.shown.parts, { name: boards.shown.name, owner: boards.shown.owner, footer: '<button data-action="board-close">Close</button>' })}</div>`
    : '';
  return `<div class="screen title-screen online-screen"><div class="title-block boards">
    <h1 class="logo small-logo">LEADERBOARDS</h1>
    <p class="muted small">${daily ? `Daily Run, ${esc(boards.day)} (UTC): everyone on the same seed. For show only, no rewards.` : `Season ${boards.season}${boards.hardcore ? ' · Hardcore' : ''}.`} Click an entry to see the build (relics stay hidden).</p>
    <div class="trade-tabs">${tabs}</div>
    ${daily ? '' : `<div class="acc-row board-filters">${classes}<label class="small"><input type="checkbox" data-action="board-hardcore" ${boards.hardcore ? 'checked' : ''} /> Hardcore</label></div>`}
    <div class="board-list">${boards.loading ? '<p class="muted">Counting…</p>' : rows ? `<table class="board">${rows}</table>` : `<p class="muted">Nobody here yet ${daily ? 'today' : 'this season'}.</p>`}</div>
    ${shown}
    <div class="acc-row acc-foot"><button data-action="board-back">Back</button></div>
  </div></div>`;
}

/** Clicks and changes on the boards. Returns false when they were not the boards'. */
export async function onBoardsAction(action: string | undefined, target: HTMLElement, render: () => void): Promise<boolean> {
  const el = target.closest<HTMLElement>('[data-action]');
  switch (action) {
    case 'board-tab':
      boards.board = (el?.dataset.board as Board) ?? 'round';
      await load(render);
      return true;
    case 'board-class':
      boards.classId = (target as HTMLSelectElement).value;
      await load(render);
      return true;
    case 'board-hardcore':
      boards.hardcore = (target as HTMLInputElement).checked;
      await load(render);
      return true;
    case 'board-open': {
      try {
        const b = await api<{ name: string; parts: BuildParts }>('GET', `/boards/build/${el?.dataset.kind}/${encodeURIComponent(el?.dataset.id ?? '')}`);
        boards.shown = { name: el?.dataset.name ?? b.name, owner: el?.dataset.owner ?? '', parts: b.parts };
        render();
      } catch (err) {
        toast(err instanceof Error ? err.message : 'That build is gone', 'error');
      }
      return true;
    }
    case 'board-close':
      boards.shown = null;
      render();
      return true;
    case 'board-back':
      boards.open = false;
      render();
      return true;
    default:
      return false;
  }
}
