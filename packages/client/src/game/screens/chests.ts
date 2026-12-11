/**
 * Choosing a chest: the three starter chests, or the three chests after every
 * fight. Only the sparkle shows what's inside; open one and its loot pops out.
 */
import { roll } from '../act';
import { RUNES, RUNEWORDS, SPARKLE_NAMES, skillPointsLeft, tornRecipe, type RunState } from '@grimfall/core';
import { esc, lootClass } from '../format';
import { itemTile } from '../inventory';
import { nav } from '../nav';
import { store } from '../store';
import { report } from '../ui';
import { panelsHtml } from './camp';
import { mapTextHtml } from './hud';
import { chestStyle } from '../../cosmetics';
import { online } from '../online';

/** Sparkle particles per sparkle level. */
const PARTICLES = [0, 4, 9, 16, 26];

function chestHtml(sparkle: number, index: number, opened = false, locked = false): string {
  const particles = Array.from({ length: PARTICLES[sparkle] ?? 0 }, (_, i) => {
    // Spread the particles around the chest with fixed, varied delays.
    const left = 10 + ((i * 37) % 80);
    const delay = ((i * 0.37) % 2.4).toFixed(2);
    const dur = (1.6 + ((i * 0.53) % 1.4)).toFixed(2);
    return `<i style="left:${left}%;animation-delay:${delay}s;animation-duration:${dur}s"></i>`;
  }).join('');
  return `<button class="chest sparkle-${sparkle}${opened ? ' opened' : ''}" data-action="${opened || locked ? '' : 'open-chest'}" data-index="${index}" ${opened || locked ? 'disabled' : ''}>
    <div class="chest-glow"></div>
    <div class="chest-body"><div class="chest-lid"></div><div class="chest-box"></div><div class="chest-lock"></div></div>
    <div class="particles">${particles}</div>
    <div class="chest-label">${esc(SPARKLE_NAMES[sparkle] ?? '')}</div>
  </button>`;
}

/** A torn recipe found in the chest. */
function recipeHtml(wordId: string | undefined): string {
  const word = wordId ? RUNEWORDS[wordId] : undefined;
  if (!word) return '';
  const runes = tornRecipe(word)
    .map((r) => (r ? `<span class="r-rune">${esc(RUNES[r]?.name ?? r)}</span>` : '<span class="rune-unknown">?</span>'))
    .join(' · ');
  return `<div class="reveal-item torn-recipe"><div class="parchment">${runes}</div><span class="r-runeword">Torn recipe: ${esc(word.name)}</span><span class="muted small">${word.category === 'weapon' ? 'weapon' : 'armor'} · ${word.runes.length} sockets · into your Codex</span></div>`;
}

export function chestsHtml(run: RunState): string {
  const reveal = nav.reveal;
  const starter = run.phase === 'starter' || reveal?.starter;
  // The bible's order: the first skill point comes before the starter chest.
  const needSkill = run.phase === 'starter' && skillPointsLeft(run) > 0;
  if (needSkill) nav.right = 'skills';
  const last = run.history[run.history.length - 1];
  const heading = needSkill
    ? 'First, choose a skill (right)'
    : starter
      ? 'Choose a starter chest'
      : last
        ? `${last.won ? 'Victory' : 'Defeat'} in round ${last.round}. Choose one chest.`
        : 'Choose one chest';

  let middle: string;
  if (reveal) {
    const tiles = reveal.loot
      .map(
        (l) => `<div class="reveal-item">
          ${itemTile(l, run.level, 'reveal', '', 'position:relative')}
          <span class="${lootClass(l)}">${esc(l.name)}</span>
          ${reveal.sold[l.uid] !== undefined ? `<span class="gold small">No room: sold for ${reveal.sold[l.uid]} gold</span>` : ''}
          ${l.kind === 'gear' && l.levelReq > run.level && reveal.sold[l.uid] === undefined ? `<span class="tt-red small">Needs level ${l.levelReq}</span>` : ''}
        </div>`,
      )
      .join('');
    const soldGold = Object.values(reveal.sold).reduce((sum, g) => sum + g, 0);
    const note = soldGold
      ? `Your backpack was full: what didn't fit was sold for <b class="gold">${soldGold} gold</b>.`
      : `Everything went into your backpack.${reveal.starter ? ' Your weapon is already equipped.' : ''}`;
    middle = `<h2 class="screen-title">${reveal.starter ? 'Your starter loot' : 'The chest holds…'}</h2>
      <div class="reveal">
        ${chestHtml(reveal.sparkle, reveal.index, true)}
        <div class="reveal-items">${tiles}${recipeHtml(reveal.recipe)}</div>
      </div>
      <div class="reveal-foot">
        <p class="muted center small">${note}</p>
        <button class="primary big" data-action="to-camp">To camp</button>
      </div>`;
  } else {
    middle = `<h2 class="screen-title">${esc(heading)}</h2>
      <p class="muted center small">The more a chest sparkles, the better its loot tends to be. You may open only one.</p>
      <div class="chest-row">${run.chests.map((c, i) => chestHtml(c.sparkle, i, false, needSkill)).join('')}</div>
      ${run.phase === 'starter' && (run.rerolls ?? 0) > 0 && !needSkill
        ? `<p class="center"><button class="reroll" data-action="reroll-starters" title="Once per run: three new starter chests">Reroll the starter chests (${run.rerolls} left)</button></p>`
        : ''}
      ${run.fortune ? `<p class="muted center small">Fortune: sparkling chests ${Math.round(run.fortune * 100)}% likelier (from your Renown).</p>` : ''}`;
  }
  return `<div class="screen chests-screen">
    <div class="scene town dim"><div class="tent t1"></div><div class="tent t2"></div><div class="tent t3"></div><div class="palisade"></div></div>
    <div class="chest-stage" style="${chestStyle(online.me?.cosmetics?.chest)}">${middle}</div>
    ${mapTextHtml(run)}
    ${panelsHtml(run)}
  </div>`;
}

export function onChestsClick(run: RunState, target: HTMLElement): boolean {
  const el = target.closest<HTMLElement>('[data-action]');
  if (el?.dataset.action === 'open-chest') {
    const index = Number(el.dataset.index ?? 0);
    const chest = run.chests[index];
    if (!chest) return true;
    const starter = run.phase === 'starter';
    const sparkle = chest.sparkle;
    void roll(run, { t: 'open', index }).then((done) => {
      if (!done || !report(done.result) || !done.result.ok) return;
      const result = done.result;
      const sold = Object.fromEntries((result.soldForGold ?? []).map((x) => [x.uid, x.gold]));
      nav.reveal = { sparkle, index, loot: result.loot ?? [], sold, starter, ...(result.recipe ? { recipe: result.recipe } : {}) };
      nav.right = 'inventory';
      store.changed();
    });
    return true;
  }
  if (el?.dataset.action === 'reroll-starters') {
    void roll(run, { t: 'reroll' }).then((done) => {
      if (done && report(done.result)) store.changed();
    });
    return true;
  }
  if (el?.dataset.action === 'to-camp') {
    nav.reveal = null;
    nav.right = 'inventory';
    nav.render();
    return true;
  }
  return false;
}
