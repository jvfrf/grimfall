/** The end of a run: how far it got, and how it went. Runs are endless, so every run ends in a fall. */
import { RUNEWORDS, cycleOf, type RunState, HIDDEN_SEED } from '@grimfall/core';
import { esc } from '../format';
import { nav } from '../nav';
import { store } from '../store';
import { openOnline } from './account';

export function endHtml(run: RunState): string {
  const wins = run.history.filter((h) => h.won).length;
  const rows = run.history
    .map((h) => `<tr class="${h.won ? 'won' : 'lost'}"><td>${h.round}</td><td class="${h.rank ? `rank-${h.rank}` : ''}">${esc(h.opponent)}</td><td>${h.won ? 'Won' : 'Lost'}</td><td>${(h.durationMs / 1000).toFixed(1)} s</td></tr>`)
    .join('');
  const words = run.codex.map((id) => RUNEWORDS[id]?.name ?? id);
  return `<div class="screen end-screen">
    <div class="end-title ${run.crowns ? 'crowned' : 'fallen'}">Fallen in round ${run.round}</div>
    <p class="muted center">Cycle ${cycleOf(run.round)} · ${run.crowns} King${run.crowns === 1 ? '' : 's'} dethroned · level ${run.level} · ${wins} win${wins === 1 ? '' : 's'} · ${run.gold} gold</p>
    <div class="end-body">
      <div class="panel"><h3>The road</h3><div class="end-road"><table class="history"><tr><th>Round</th><th>Opponent</th><th></th><th>Time</th></tr>${rows}</table></div></div>
      <div class="panel"><h3>Codex</h3>${words.length ? `<p>${words.map((w) => `<span class="r-runeword">${esc(w)}</span>`).join(', ')}</p>` : '<p class="muted">No runewords known yet.</p>'}
      ${run.seed === HIDDEN_SEED ? '' : `<p class="muted small">Seed ${run.seed}</p>`}</div>
    </div>
    <div class="center end-buttons">
      ${run.daily
        ? `<p class="muted center">Today's Daily Run is done: it earned <span class="gold">Ash</span> for every round reached. A new one starts at midnight UTC.</p>
          <button data-action="end-title">Title</button>
          <button class="primary big" data-action="end-online">Back to Grimfall Online</button>`
        : `<button data-action="end-title">Title</button>
          <button class="primary big" data-action="end-new">New run</button>`}
    </div>
  </div>`;
}

export function onEndClick(target: HTMLElement): boolean {
  const action = target.closest<HTMLElement>('[data-action]')?.dataset.action;
  if (action === 'end-new') {
    store.abandonRun();
    nav.go('classPick');
    return true;
  }
  if (action === 'end-online') {
    store.abandonRun();
    void openOnline();
    return true;
  }
  if (action === 'end-title') {
    store.abandonRun();
    nav.go('title');
    return true;
  }
  return false;
}
