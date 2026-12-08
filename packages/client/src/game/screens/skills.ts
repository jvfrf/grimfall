/** The skill tree: three trees side by side, one point per level, click to learn. */
import { act } from '../act';
import { SKILL_TREES, scaleTrigger, skillPointsLeft, validateSkills, type RunState, type SkillDef } from '@grimfall/core';
import { esc, statLines as fmtStats } from '../format';
import { nav } from '../nav';
import { store } from '../store';
import { report } from '../ui';

function synergyBonus(skill: SkillDef, ranks: Record<string, number>): number {
  return (skill.synergies ?? []).reduce((sum, s) => sum + s.percentPerRank * (ranks[s.from] ?? 0), 0);
}

function rankText(skill: SkillDef, rank: number, ranks: Record<string, number>): string {
  const parts: string[] = [];
  if (skill.statsPerRank) {
    const scaled = Object.fromEntries(Object.entries(skill.statsPerRank).map(([k, v]) => [k, Math.round(v * rank * 100) / 100]));
    parts.push(...fmtStats(scaled).map((l) => l.text));
  }
  if (skill.trigger) parts.push(scaleTrigger(skill.trigger, rank, synergyBonus(skill, ranks)).text);
  return parts.map((p) => `<div class="tt-blue">${esc(p)}</div>`).join('');
}

export function skillTooltip(run: RunState, skill: SkillDef): string {
  const tree = SKILL_TREES[run.classId];
  const rank = run.skills[skill.id] ?? 0;
  const lines = [`<div class="tt-name r-unique">${esc(skill.name)}</div>`, `<div class="tt-white">${esc(skill.description)}</div>`];
  lines.push(`<div class="${skill.levelReq > run.level ? 'tt-red' : 'tt-muted'}">Required Level: ${skill.levelReq}</div>`);
  if (skill.requires?.length) {
    const names = skill.requires.map((id) => tree?.skills.find((s) => s.id === id)?.name ?? id);
    const met = skill.requires.every((id) => (run.skills[id] ?? 0) > 0);
    lines.push(`<div class="${met ? 'tt-muted' : 'tt-red'}">Needs: ${esc(names.join(', '))}</div>`);
  }
  if (rank > 0) lines.push(`<div class="tt-gold">Current rank ${rank}</div>${rankText(skill, rank, run.skills)}`);
  if (rank < skill.maxRank) lines.push(`<div class="tt-gold">${rank === 0 ? 'First rank' : `Next rank ${rank + 1}`}</div>${rankText(skill, rank + 1, run.skills)}`);
  for (const s of skill.synergies ?? []) {
    const from = tree?.skills.find((x) => x.id === s.from)?.name ?? s.from;
    lines.push(`<div class="tt-muted">+${s.percentPerRank}% per rank of ${esc(from)}</div>`);
  }
  return `<div class="tt-row"><div class="tt">${lines.join('')}</div></div>`;
}

function canLearn(run: RunState, skill: SkillDef): boolean {
  const tree = SKILL_TREES[run.classId];
  if (!tree || skillPointsLeft(run) <= 0) return false;
  return validateSkills(tree, { ...run.skills, [skill.id]: (run.skills[skill.id] ?? 0) + 1 }, run.level).length === 0;
}

/** Skill icons: src/skills/<class>_<skill>.png (tools/skills/make_icons.py, or re-renders via npm run skills:import). */
const SKILL_ART = Object.fromEntries(
  Object.entries(import.meta.glob<string>('../../skills/*.png', { eager: true, query: '?url', import: 'default' })).map(([path, url]) => [
    path.slice(path.lastIndexOf('/') + 1, -'.png'.length),
    url,
  ]),
);

export function skillsHtml(run: RunState): string {
  const tree = SKILL_TREES[run.classId];
  if (!tree) return '';
  const points = skillPointsLeft(run);
  const t = tree.trees[nav.skillTab] ?? tree.trees[0]!;
  const skills = tree.skills.filter((s) => s.tree === t.id);
  const tiers = [...new Set(skills.map((s) => s.levelReq))].sort((a, b) => a - b);
  const rows = tiers
    .map((tier) => {
      const cards = skills
        .filter((s) => s.levelReq === tier)
        .map((s) => {
          const rank = run.skills[s.id] ?? 0;
          const state = rank >= s.maxRank ? 'maxed' : canLearn(run, s) ? 'can' : s.levelReq > run.level ? 'locked' : 'unavailable';
          return `<button class="skill ${state}${rank > 0 ? ' has' : ''}" data-action="learn" data-skill="${s.id}" data-tip="${esc(skillTooltip(run, s))}">
            <span class="skill-icon${SKILL_ART[`${run.classId}_${s.id}`] ? ' has-art' : ''}">${SKILL_ART[`${run.classId}_${s.id}`] ? `<img src="${SKILL_ART[`${run.classId}_${s.id}`]}" alt="" draggable="false">` : esc(s.name.charAt(0))}</span>
            <span class="skill-rank">${rank}</span>
            <span class="skill-name">${esc(s.name)}</span>
          </button>`;
        })
        .join('');
      return `<div class="tier"><span class="tier-level ${tier > run.level ? 'tt-red' : ''}">Level ${tier}</span><div class="tier-skills">${cards}</div></div>`;
    })
    .join('');
  const tabs = tree.trees
    .map((x, i) => {
      const spent = tree.skills.filter((s) => s.tree === x.id).reduce((sum, s) => sum + (run.skills[s.id] ?? 0), 0);
      return `<button class="tree-tab ${i === nav.skillTab ? 'active' : ''}" data-skill-tab="${i}"><b>${esc(x.name)}</b><span>${spent} pts</span></button>`;
    })
    .join('');
  return `<div class="d2-panel right-panel skills-panel">
    <div class="panel-title">${run.phase === 'starter' ? 'Choose your first skill' : 'Skills'}</div>
    <div class="skills-points ${points > 0 ? 'has' : ''}">${points} skill point${points === 1 ? '' : 's'} remaining</div>
    <div class="tree-tabs">${tabs}</div>
    <div class="tree-body"><p class="muted small center">${esc(t.theme)}</p>${rows}</div>
    <p class="muted small center skills-help">Click a glowing skill to learn it. One point per level; points stay spent for the run. Press I for your inventory.</p>
  </div>`;
}

export function onSkillsClick(run: RunState, target: HTMLElement): boolean {
  const tab = target.closest<HTMLElement>('[data-skill-tab]');
  if (tab) {
    nav.skillTab = Number(tab.dataset.skillTab ?? 0);
    nav.render();
    return true;
  }
  const el = target.closest<HTMLElement>('[data-action="learn"]');
  if (el) {
    if (report(act(run, { t: 'learn', skill: el.dataset.skill ?? '' }))) store.changed();
    return true;
  }
  return false;
}
