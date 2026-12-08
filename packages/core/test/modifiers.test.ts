import { describe, expect, it } from 'vitest';
import { MONSTERS, monsterBuild } from '../src/content.js';
import { MODIFIERS, MODIFIER_DATA, applyModifiers, modifierTraits } from '../src/modifiers.js';
import { ROUNDS, extendSchedule, fightGold, fightRound, newRun, openChest, opponentTeam, runBuild } from '../src/run.js';
import { simulateFight } from '../src/sim.js';

describe('champions and uniques', () => {
  it('every modifier changes a monster and fights without trouble', () => {
    const plain = monsterBuild('fallen_ghoul', [], 8);
    const run = newRun(4, 'reaver');
    openChest(run, 0);
    const player = runBuild(run);
    for (const id of Object.keys(MODIFIERS)) {
      const modded = applyModifiers(plain, [id]);
      expect(modded, id).not.toEqual(plain);
      expect(modded.aura, id).toMatch(/^#[0-9a-f]{6}$/);
      expect(modded.monsterId).toBe('fallen_ghoul');
      const result = simulateFight(player, modded, 5);
      expect(result.durationMs, id).toBeGreaterThan(0);
    }
    expect(modifierTraits(['fire_enchanted'])[0]).toMatch(/^Fire Enchanted: hits add fire/);
  });

  it('a unique has more life and damage, its own name, and keeps its sprite', () => {
    const plain = monsterBuild('bone_archer', [], 6);
    const unique = applyModifiers(plain, [], 'unique', 'Gorefang the Flayer');
    expect(unique.name).toBe('Gorefang the Flayer');
    expect(unique.monsterId).toBe('bone_archer');
    expect(unique.base.maxHp).toBeCloseTo(plain.base.maxHp * MODIFIER_DATA.unique.maxHp, -1);
    expect(unique.base.maxDamage).toBeGreaterThan(plain.base.maxDamage);
  });

  it('champions lead packs, uniques replace lone monsters, bosses gain one after the first King, Kings never', () => {
    let champions = 0;
    let uniques = 0;
    let packs = 0;
    let mobs = 0;
    for (let seed = 1; seed <= 60; seed++) {
      const run = newRun(seed, 'reaver');
      run.round = 2 * ROUNDS;
      extendSchedule(run);
      for (const ref of run.schedule) {
        if (ref.role === 'pack' && ref.round >= MODIFIER_DATA.fromRound) packs++;
        if (ref.role === 'mob' && ref.round >= MODIFIER_DATA.fromRound) mobs++;
        if (ref.round < MODIFIER_DATA.fromRound || ref.kind === 'king') expect(ref.rank ?? ref.mods).toBeUndefined();
        if (ref.rank === 'champion') {
          champions++;
          expect(ref.role).toBe('pack');
          expect(ref.mods).toHaveLength(MODIFIER_DATA.champion.mods);
          expect(ref.name).toMatch(/Champions$/);
        }
        if (ref.rank === 'unique') {
          uniques++;
          expect(ref.role).toBe('mob');
          expect(ref.mods).toHaveLength(ref.round > ROUNDS ? MODIFIER_DATA.unique.modsAfterKing : MODIFIER_DATA.unique.mods);
          expect(new Set(ref.mods).size).toBe(ref.mods!.length);
          expect(ref.traits[0]).toMatch(/^Unique /);
          const team = opponentTeam(ref);
          const build = Array.isArray(team) ? team[0]! : team;
          expect(build.name).toBe(ref.name);
          expect(MONSTERS[build.monsterId!]).toBeDefined();
        }
        if (ref.role === 'boss' || ref.role === 'elite') expect((ref.mods ?? []).length).toBe(ref.round > ROUNDS ? MODIFIER_DATA.bossModsAfterKing : 0);
      }
    }
    expect(champions / packs).toBeGreaterThan(MODIFIER_DATA.champion.chance - 0.15);
    expect(champions / packs).toBeLessThan(MODIFIER_DATA.champion.chance + 0.15);
    expect(uniques / mobs).toBeGreaterThan(MODIFIER_DATA.unique.chance - 0.1);
    expect(uniques / mobs).toBeLessThan(MODIFIER_DATA.unique.chance + 0.1);
  });

  it('beating a champion or unique pays more and brightens every chest', () => {
    let checked = 0;
    for (let seed = 1; seed <= 20 && checked < 3; seed++) {
      const run = newRun(seed, 'reaver');
      openChest(run, 0);
      run.schedule[0]!.rank = 'champion';
      run.schedule[0]!.mods = [];
      const gold = run.gold;
      const out = fightRound(run);
      if (!out.ok || !out.record.won) continue;
      checked++;
      expect(out.record.rank).toBe('champion');
      expect(run.gold - gold).toBe(Math.round(fightGold(1, true) * MODIFIER_DATA.reward.gold));
      expect(run.chests.every((c) => c.sparkle >= MODIFIER_DATA.reward.sparkle)).toBe(true);
    }
    expect(checked).toBeGreaterThan(0);
  });
});
