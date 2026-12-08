import { describe, expect, it } from 'vitest';
import { SKILL_TREES } from '../src/content.js';
import { KING_BY_ID, KING_POOL, buildFromParts, newRun, opponentTeam, poolKing, throneClass, type OpponentRef } from '../src/run.js';
import { computeStats } from '../src/stats.js';

// The offline throne (2026-12-06): Kings are builds the bot made in real runs (data/kings_pool.json),
// fought as they were built; a Challenger at level 11 and a King at 12.

describe('the King pool', () => {
  it('has builds of every class for every tier, saved where the throne meets them', () => {
    for (const tier of ['pretender', 'challenger', 'king'] as const) {
      const pool = KING_POOL[tier];
      expect(new Set(pool.map((k) => k.classId))).toEqual(new Set(['reaver', 'huntress', 'pyromancer', 'gravecaller', 'templar', 'shadowblade']));
      for (const k of pool) {
        expect(k.level).toBe(tier === 'king' ? 11 : 10);
        expect(k.equipped.mainHand ?? k.equipped.offHand).toBeTruthy();
        expect(Object.values(k.equipped).every((g) => g!.identified)).toBe(true);
        expect(k.name).toMatch(/ (Reaver|Huntress|Pyromancer|Gravecaller|Templar|Shadowblade)$/);
      }
    }
  });

  it('a new run\'s throne draws from it, at levels 10, 11 and 12', () => {
    const run = newRun(4242, 'templar');
    const throne = run.schedule.filter((o) => o.kind === 'king');
    expect(throne.map((o) => o.role)).toEqual(['pretender', 'challenger', 'king']);
    expect(throne.map((o) => o.level)).toEqual([10, 11, 12]);
    for (const o of throne) {
      expect(KING_BY_ID[o.id]).toBeDefined();
      expect(o.name).toContain(KING_BY_ID[o.id]!.name);
      expect(throneClass(o.id)).toBe(KING_BY_ID[o.id]!.classId);
    }
  });

  it('a King fights at its tier\'s level, spending the extra skill points on the skills it has', () => {
    const king = KING_POOL.pretender[0]!;
    const ref: OpponentRef = { round: 12, role: 'king', kind: 'king', id: king.id, name: king.name, level: 12, traits: [], zone: 'throne', cycle: 1 };
    const built = poolKing(ref);
    expect(built.level).toBe(12);
    const spent = (s: Record<string, number>) => Object.values(s).reduce((a, b) => a + b, 0);
    expect(spent(built.skills!)).toBe(Math.min(spent(king.skills) + 2, Object.keys(king.skills).reduce((n, id) => n + (SKILL_TREES[king.classId]!.skills.find((s) => s.id === id)?.maxRank ?? 0), 0)));
    for (const id of Object.keys(built.skills!)) expect(king.skills[id]).toBeDefined();
    // at its own level it is exactly the build the bot fought with
    const same = poolKing({ ...ref, level: king.level });
    expect(computeStats(same)).toEqual(computeStats(buildFromParts(king)));
  });

  it('runs saved before the pool still meet their example-build King', () => {
    const ref: OpponentRef = { round: 10, role: 'pretender', kind: 'king', id: 'zealot_templar', name: 'Pretender: Zealot', level: 10, traits: [], zone: 'throne', cycle: 1 };
    const team = opponentTeam(ref, 7);
    const build = Array.isArray(team) ? team[0]! : team;
    expect(build.classId).toBe('templar');
    expect(throneClass('zealot_templar')).toBe('templar');
  });
});
