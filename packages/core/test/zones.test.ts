import { describe, expect, it } from 'vitest';
import { ENCOUNTERS, MONSTERS, ZONES, encounter, exampleBuild, monsterBuild } from '../src/content.js';
import { newRun } from '../src/run.js';
import { simulateFight } from '../src/sim.js';
import { emptyStats } from '../src/stats.js';
import type { Build } from '../src/types.js';

const zones = Object.values(ZONES);

describe('zones', () => {
  it('there are several zones for each stage', () => {
    expect(zones.filter((z) => z.stage === 'outer').length).toBeGreaterThanOrEqual(3);
    expect(zones.filter((z) => z.stage === 'depths').length).toBeGreaterThanOrEqual(3);
  });

  it('every mob, pack, boss and elite a zone names exists and is the right kind', () => {
    for (const z of zones) {
      for (const m of z.mobs) {
        if ('pack' in m && m.pack) expect(ENCOUNTERS[m.pack], `${z.id}: pack ${m.pack}`).toBeDefined();
        else expect(MONSTERS[(m as { monster: string }).monster]?.kind, `${z.id}: ${JSON.stringify(m)}`).toBe('mob');
      }
      if (z.stage === 'outer') {
        expect(z.bosses?.length, z.id).toBeGreaterThan(0);
        for (const b of z.bosses ?? []) expect(MONSTERS[b]?.kind, `${z.id}: ${b}`).toBe('boss');
      } else {
        expect(z.elites?.length, z.id).toBeGreaterThan(0);
        for (const e of z.elites ?? []) expect(MONSTERS[e]?.kind, `${z.id}: ${e}`).toBe('elite');
      }
    }
  });

  it('every pack member and every summon exists', () => {
    for (const p of Object.values(ENCOUNTERS)) for (const m of p.members) expect(MONSTERS[m], `${p.id}: ${m}`).toBeDefined();
    for (const m of Object.values(MONSTERS))
      for (const t of m.triggers ?? []) if (t.effect.do === 'summon') expect(MONSTERS[t.effect.monster], `${m.id} summons ${t.effect.monster}`).toBeDefined();
  });

  it('every newer boss and elite fights to an end and uses its abilities', () => {
    const cases: [string, string[]][] = [
      ['rotmother', ['summon', 'heal']],
      ['tide_witch', ['barrier', 'summon']],
      ['burning_abbot', ['summon', 'barrier']],
      ['bone_mother', ['curse', 'summon']],
      ['rat_king', ['summon']],
      ['grimfang', ['summon']],
      ['old_gullet', ['heal', 'summon']],
      ['pale_regent', ['barrier', 'summon']],
    ];
    // A sturdy dummy that lives long enough to see every phase.
    const hero: Build = {
      name: 'Dummy', classId: 'test', level: 10, items: [], relics: [],
      base: { ...emptyStats(), maxHp: 100000, attackSpeed: 1, minDamage: 60, maxDamage: 60, critMultiplier: 150 },
    };
    for (const [id, kinds] of cases) {
      const result = simulateFight(hero, monsterBuild(id), 7);
      expect(result.winner, id).toBe(0);
      const seen = new Set(result.events.filter((e) => e.side === 1).map((e) => e.kind));
      for (const k of kinds) expect(seen.has(k as never), `${id} ${k}`).toBe(true);
    }
  });

  it('every pack can be fought', () => {
    for (const id of ['wolf_pack', 'drowned_throng', 'zealot_choir', 'hound_pack']) {
      const result = simulateFight(exampleBuild('starter_reaver'), encounter(id, 3), 1);
      expect(result.summary[1].units, id).toBe(ENCOUNTERS[id]!.members.length);
    }
  });

  it('runs draw each zone over many seeds', () => {
    const seen = new Set<string>();
    for (let seed = 1; seed <= 200; seed++) {
      const run = newRun(seed, 'reaver');
      seen.add(run.zones.outer);
      seen.add(run.zones.depths);
    }
    for (const z of zones) expect(seen.has(z.id), z.id).toBe(true);
  });
});
