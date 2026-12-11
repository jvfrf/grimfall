/**
 * A build as others see it (scouting a throne round, a leaderboard entry): class, level, gear, top
 * skills, a King's crown; relics hidden unless shown.
 */
import { BASES, CLASSES, EQUIP_SLOTS, RELICS, SKILL_TREES, type BuildParts } from '@grimfall/core';
import { bannerSvg } from '../cosmetics';
import { esc, lootClass } from './format';
import { heroPortrait, portraitHtml } from './portraits';

export interface BuildCardOptions {
  name: string;
  owner: string;
  /** The owner's banner (Ash shop cosmetic id), shown before their name. */
  banner?: string;
  /** Relic ids it is known to carry (shown); the rest stay hidden. */
  relics?: string[];
  crown?: { jewels: number; reign: number; defenses: number };
  picked?: boolean;
  footer?: string;
}

const JEWEL_FULL = '◆';
const JEWEL_GONE = '◇';

export function buildCardHtml(p: BuildParts, o: BuildCardOptions): string {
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
  const seen = (o.relics ?? []).map((id) => RELICS[id]?.name ?? id);
  const crown = o.crown
    ? `<div class="scout-crown" title="Crown jewels: each lost defense shatters one"><span class="gold">${JEWEL_FULL.repeat(o.crown.jewels)}</span><span class="muted">${JEWEL_GONE.repeat(Math.max(0, 3 - o.crown.jewels))}</span> · Reign ${o.crown.reign} · ${o.crown.defenses} defense${o.crown.defenses === 1 ? '' : 's'}</div>`
    : '';
  return `<div class="scout-card ${o.picked ? 'picked' : ''}">
    <div class="scout-head">${portraitHtml(heroPortrait(p.classId, look))}
      <div><div class="nf-name">${bannerSvg(o.banner, 16)}${esc(o.name)}</div>
      <div class="muted small">${esc(CLASSES[p.classId]?.name ?? p.classId)} · level ${p.level} · ${esc(o.owner)}</div>${crown}</div></div>
    <ul class="scout-gear small">${gear.join('') || '<li class="muted">No gear</li>'}</ul>
    <div class="small scout-skills">${skills.join(' · ') || '<span class="muted">No skills</span>'}</div>
    <div class="small muted">Relics: ${seen.length ? esc(seen.join(', ')) : 'hidden'}</div>
    ${o.footer ?? ''}
  </div>`;
}
