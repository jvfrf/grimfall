/**
 * The dev fight viewer (viewer.html): pick any two fighters, run a fight with the
 * shared core and watch it replay. The game itself lives in index.html.
 *
 * The left side is always one player build; the right side can be a build, a
 * monster, a boss (which may summon more units mid-fight) or a pack.
 */
import {
  BUILD_DEFS,
  ENCOUNTERS,
  MONSTERS,
  SKILL_TREES,
  encounter,
  exampleBuild,
  monsterBuild,
  monsterTraits,
  simulateFight,
  type Build,
  type FightResult,
  type Team,
} from '@grimfall/core';
import { Arena } from './arena';

// ---------- DOM ----------

const $ = <T extends HTMLElement>(id: string): T => {
  const el = document.getElementById(id);
  if (!el) throw new Error(`Missing #${id}`);
  return el as T;
};
const leftSelect = $<HTMLSelectElement>('left');
const rightSelect = $<HTMLSelectElement>('right');
const seedInput = $<HTMLInputElement>('seed');
const speedButton = $<HTMLButtonElement>('speed');
const logList = $<HTMLOListElement>('log');
const summaryPanel = $<HTMLDivElement>('summary');

function addGroup(select: HTMLSelectElement, label: string, options: [string, string][], selected: string): void {
  const group = document.createElement('optgroup');
  group.label = label;
  for (const [value, text] of options) group.append(new Option(text, value, false, value === selected));
  select.append(group);
}

const buildOptions: [string, string][] = Object.values(BUILD_DEFS).map((b) => [`build:${b.id}`, `${b.name} (lvl ${b.level})`]);
addGroup(leftSelect, 'Reaver builds', buildOptions, 'build:bleed_reaver');

const kindLabel: Record<string, string> = { boss: ' (boss)', elite: ' (elite boss)' };
addGroup(rightSelect, 'Reaver builds', buildOptions, 'build:pyre_reaver');
addGroup(
  rightSelect,
  'Monsters and bosses',
  Object.values(MONSTERS)
    .filter((m) => m.kind !== 'summon')
    .map((m) => [`monster:${m.id}`, `${m.name}${kindLabel[m.kind] ?? ''} (lvl ${m.level})`]),
  '',
);
addGroup(
  rightSelect,
  'Packs',
  Object.values(ENCOUNTERS).map((e) => [`pack:${e.id}`, `${e.name} (${e.members.length})`]),
  '',
);

function resolveLeft(value: string): Build {
  return exampleBuild(value.split(':')[1] ?? '');
}

function resolveRight(value: string): Team {
  const [kind, id = ''] = value.split(':');
  if (kind === 'monster') return monsterBuild(id);
  if (kind === 'pack') return encounter(id);
  return exampleBuild(id);
}

/** The boss preview: shows a boss's traits before the fight, so players can prepare. */
function showPreview(): void {
  const [kind, id = ''] = rightSelect.value.split(':');
  if (kind === 'monster' && monsterTraits(id).length > 0) {
    const m = MONSTERS[id];
    summaryPanel.innerHTML = `<p class="result">${m?.name ?? id}</p><p class="muted">Traits:</p><ul class="traits">${monsterTraits(id)
      .map((t) => `<li>${t}</li>`)
      .join('')}</ul><p class="muted">Press Fight when ready.</p>`;
  } else if (kind === 'pack') {
    const e = ENCOUNTERS[id];
    summaryPanel.innerHTML = `<p class="result">${e?.name ?? id}</p><p class="muted">A pack of ${e?.members.length ?? 0}. Area damage and cleave hit all of them.</p>`;
  } else {
    summaryPanel.innerHTML = '<p class="muted">Pick two fighters and press Fight.</p>';
  }
}
rightSelect.addEventListener('change', showPreview);

// ---------- arena ----------

const arena = await Arena.create($('stage'));
let builds: [Build, Team] | null = null;

function startFight(): void {
  const left = resolveLeft(leftSelect.value);
  const right = resolveRight(rightSelect.value);
  const seed = Math.max(1, Number(seedInput.value) || 1);
  const result = simulateFight(left, right, seed);
  builds = [left, right];
  logList.innerHTML = '';
  summaryPanel.innerHTML = '<p class="muted">Fighting…</p>';
  arena.play(result, left, right);
}

arena.onLog = (text, cls) => {
  const li = document.createElement('li');
  li.textContent = text;
  if (cls) li.className = cls;
  logList.append(li);
  logList.scrollTop = logList.scrollHeight;
};
arena.onFinish = (r) => showSummary(r);

const seconds = (ms: number): string => `${(ms / 1000).toFixed(1)}s`;

function showSummary(r: FightResult): void {
  const verdict = r.winner === null ? 'Draw' : `${r.summary[r.winner].name} wins`;
  const skillLine = (build: Build | undefined): string => {
    const tree = build ? SKILL_TREES[build.classId] : undefined;
    if (!build?.skills || !tree) return '';
    const parts = Object.entries(build.skills)
      .filter(([, rank]) => rank > 0)
      .map(([id, rank]) => `${tree.skills.find((s) => s.id === id)?.name ?? id} ${rank}`);
    return parts.length ? `<br>Skills: ${parts.join(', ')}` : '';
  };
  const sideBuild = (i: number): Build | undefined => (builds ? (Array.isArray(builds[i]) ? undefined : (builds[i] as Build)) : undefined);
  const blocks = r.summary
    .map((s, i) => {
      const sources = Object.entries(s.damageBySource)
        .sort((a, b) => b[1] - a[1])
        .map(([k, v]) => `<tr><td>${k}</td><td>${Math.round(v)}</td></tr>`)
        .join('');
      const triggers = Object.entries(s.triggersFired).map(([k, v]) => `${k} ×${v}`).join(', ') || 'none';
      const relics = s.relicsUsed.join(', ') || 'none';
      const units = s.units > 1 ? ` · ${s.units} units` : '';
      return `<h2>${s.name}</h2><p class="muted">HP ${Math.round(s.finalHp)} / ${Math.round(s.maxHp)}${units}</p>
        <table class="sources">${sources}</table>
        <p class="muted">Triggers: ${triggers}<br>Relics used: ${relics}${skillLine(sideBuild(i))}</p>`;
    })
    .join('');
  summaryPanel.innerHTML = `<p class="result">${verdict} in ${seconds(r.durationMs)}</p><p class="muted">Seed ${r.seed}</p>${blocks}`;
}

// ---------- controls ----------

$('fight').addEventListener('click', startFight);
$('reroll').addEventListener('click', () => {
  seedInput.value = String(Math.floor(Math.random() * 1_000_000) + 1);
  startFight();
});
speedButton.addEventListener('click', () => {
  arena.speed = arena.speed === 1 ? 2 : arena.speed === 2 ? 3 : 1;
  speedButton.textContent = `Speed: ${arena.speed}×`;
});
