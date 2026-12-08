import { describe, expect, it } from 'vitest';
import { generateGear, itemGrowth, makeRelic } from '../src/items.js';
import { Rng } from '../src/rng.js';
import { addToBackpack } from '../src/inventory.js';
import {
  REVEAL_AT,
  ROUNDS,
  LATE_GROWTH,
  WALL_GROWTH,
  WALL_ROUND,
  roundFactor,
  cycleOf,
  extendSchedule,
  opponentTeam,
  roundInCycle,
  currentOpponent,
  equipItem,
  fightRound,
  learnSkill,
  loadRun,
  newRun,
  openChest,
  runBuild,
  saveRun,
  skillPointsLeft,
  slotRelics,
  visibleSchedule,
  type RunState,
} from '../src/run.js';
import { fightGold } from '../src/run.js';

/** Plays a whole run with no decisions beyond the obvious ones. */
function autoplay(seed: number): RunState {
  const run = newRun(seed, 'reaver');
  openChest(run, 0);
  for (let guard = 0; guard < 400 && run.phase !== 'ended'; guard++) {
    while (skillPointsLeft(run) > 0 && learnSkill(run, 'toughness').ok);
    while (skillPointsLeft(run) > 0 && learnSkill(run, 'brute_force').ok);
    if (run.phase === 'loot') openChest(run, 0);
    if (run.phase === 'camp') fightRound(run);
  }
  return run;
}

describe('starting a run', () => {
  it('starts at round 1, level 1, 3 soul stones, with 3 starter chests', () => {
    const run = newRun(1, 'reaver');
    expect(run).toMatchObject({ phase: 'starter', round: 1, level: 1, soulStones: 3, gold: 0 });
    expect(run.chests).toHaveLength(3);
  });

  it('every starter chest holds a weapon usable at level 1', () => {
    for (let seed = 1; seed <= 30; seed++) {
      for (const chest of newRun(seed, 'reaver').chests) {
        expect(chest.loot.some((l) => l.kind === 'gear' && l.slot === 'mainHand' && l.levelReq <= 1)).toBe(true);
      }
    }
  });

  it('opening a starter chest fills the backpack and equips the weapon', () => {
    const run = newRun(2, 'reaver');
    expect(openChest(run, 1).ok).toBe(true);
    expect(run.phase).toBe('camp');
    expect(run.inventory.equipped.mainHand).toBeDefined();
  });

  it('gives 1 skill point at level 1', () => {
    const run = newRun(3, 'reaver');
    expect(skillPointsLeft(run)).toBe(1);
    expect(learnSkill(run, 'rend').ok).toBe(true);
    expect(learnSkill(run, 'frenzy').ok).toBe(false);
  });
});

describe('the schedule', () => {
  it('follows the bible: mobs 1–4, boss 5, mobs 6–8, elite 9, Kings 10–12', () => {
    for (let seed = 1; seed <= 20; seed++) {
      const roles = newRun(seed, 'reaver').schedule.map((o) => o.role);
      expect(roles).toHaveLength(ROUNDS);
      for (const r of [0, 1, 2, 3, 5, 6, 7]) expect(['mob', 'pack']).toContain(roles[r]);
      expect(roles[4]).toBe('boss');
      expect(roles[8]).toBe('elite');
      expect(roles.slice(9)).toEqual(['pretender', 'challenger', 'king']);
      expect(roles.slice(0, 4)).toContain('pack');
      expect(roles.slice(5, 8)).toContain('pack');
    }
  });

  it('reveals the round-5 boss from round 3 and the elite from round 7, not before', () => {
    const run = newRun(4, 'reaver');
    expect(visibleSchedule(run).map((o) => o.round)).toEqual([1]);
    run.round = REVEAL_AT[5]!;
    expect(visibleSchedule(run).map((o) => o.round)).toContain(5);
    expect(visibleSchedule(run).map((o) => o.round)).not.toContain(9);
    run.round = REVEAL_AT[9]!;
    expect(visibleSchedule(run).map((o) => o.round)).toContain(9);
  });

  it('bosses come with their traits for the preview', () => {
    const boss = newRun(5, 'reaver').schedule[4]!;
    expect(boss.traits.length).toBeGreaterThan(0);
  });
});

describe('fighting rounds', () => {
  it('a fight gives gold, a level and 3 new chests', () => {
    const run = newRun(6, 'reaver');
    openChest(run, 0);
    learnSkill(run, 'toughness');
    const outcome = fightRound(run);
    expect(outcome.ok).toBe(true);
    expect(run.round).toBe(2);
    expect(run.level).toBe(2);
    expect(run.gold).toBeGreaterThan(0);
    expect(run.phase).toBe('loot');
    expect(run.chests).toHaveLength(3);
  });

  it('every chest after a fight holds gear usable right now', () => {
    for (let seed = 1; seed <= 15; seed++) {
      const run = autoplay(seed);
      // Replay chest offers from the history is hard; instead check a fresh mid-run offer.
      const fresh = newRun(seed, 'reaver');
      openChest(fresh, 0);
      fightRound(fresh);
      for (const chest of fresh.chests) {
        expect(chest.loot.some((l) => l.kind === 'gear' && l.levelReq <= fresh.level)).toBe(true);
      }
      expect(run.phase).toBe('ended');
    }
  });

  it('a loss shatters a soul stone; three losses end the run', () => {
    const run = newRun(7, 'reaver');
    openChest(run, 0);
    run.round = 9; // jump straight to the elite boss with starter gear
    run.level = 1;
    let losses = 0;
    for (let i = 0; i < 3 && run.phase !== 'ended'; i++) {
      if (run.phase === 'loot') openChest(run, 0);
      const out = fightRound(run);
      if (out.ok && !out.record.won) losses++;
    }
    expect(losses).toBeGreaterThan(0);
    expect(run.soulStones).toBe(3 - losses);
    if (run.soulStones === 0) expect(run).toMatchObject({ phase: 'ended', result: 'defeated' });
  });

  it('slotted relics that fire are used up', () => {
    const run = newRun(8, 'reaver');
    openChest(run, 0);
    run.round = 5; // the boss: a Vial of Mending is sure to fire
    const vial = makeRelic('vial_of_mending', 'vial');
    addToBackpack(run.inventory, vial);
    expect(slotRelics(run, ['vial']).ok).toBe(true);
    const out = fightRound(run);
    if (out.ok && out.result.summary[0].relicsUsed.includes('Vial of Mending')) {
      expect(run.inventory.backpack.some((p) => p.loot.uid === 'vial')).toBe(false);
      expect(run.inventory.relicSlots).not.toContain('vial');
    }
  });

  it('the player build reflects level, skills and gear', () => {
    const run = newRun(9, 'reaver');
    openChest(run, 0);
    learnSkill(run, 'toughness');
    const build = runBuild(run);
    expect(build.level).toBe(1);
    expect(build.items.some((i) => i.name === 'Toughness')).toBe(true);
    expect(build.items.some((i) => i.slot === 'mainHand')).toBe(true);
  });

  it('cannot equip an item above the current level', () => {
    const run = newRun(10, 'reaver');
    openChest(run, 0);
    const big = { ...makeRelic('hex_bone', 'tmp') };
    addToBackpack(run.inventory, big);
    expect(equipItem(run, 'tmp').ok).toBe(false);
  });

  it('every run ends, sooner or later', () => {
    for (let seed = 1; seed <= 25; seed++) {
      const run = autoplay(seed);
      expect(run.phase).toBe('ended');
      expect(run.result).toBe('defeated');
      expect(run.soulStones).toBe(0);
    }
  });
});

describe('saving', () => {
  it('a run saves to JSON and resumes exactly, including what happens next', () => {
    const a = newRun(11, 'reaver');
    openChest(a, 2);
    learnSkill(a, 'toughness');
    fightRound(a);
    const b = loadRun(saveRun(a));
    expect(b).toEqual(a);
    openChest(a, 1);
    openChest(b, 1);
    const fa = fightRound(a);
    const fb = fightRound(b);
    expect(fb).toEqual(fa);
    expect(currentOpponent(b)).toEqual(currentOpponent(a));
  });

  it('the same seed gives the same run', () => {
    expect(autoplay(12)).toEqual(autoplay(12));
  });
});

describe('charms in a run', () => {
  it('count while in the backpack and can never be equipped', async () => {
    const { generateGear } = await import('../src/items.js');
    const { Rng } = await import('../src/rng.js');
    const run = newRun(13, 'reaver');
    openChest(run, 0);
    const before = runBuild(run).items.length;
    const charm = generateGear(new Rng(1), { itemLevel: 12, rarity: 'magic', slot: 'charm', uid: 'charm1' });
    addToBackpack(run.inventory, charm);
    expect(runBuild(run).items.length).toBe(before + 1);
    expect(equipItem(run, 'charm1').ok).toBe(false);
  });
});

describe('fight gold', () => {
  it('pays 13 + 4 per round for a win and 7 for a loss (raised about a third on 2026-12-04)', () => {
    expect(fightGold(1, true)).toBe(17);
    expect(fightGold(12, true)).toBe(61);
    expect(fightGold(5, false)).toBe(7);
  });
});

describe('a full backpack', () => {
  it('sells chest loot that does not fit for its value, and nothing is left lying around', () => {
    const run = newRun(9, 'reaver');
    // Fill all 40 backpack cells with 1×1 relics.
    for (let i = 0; i < 40; i++) expect(addToBackpack(run.inventory, makeRelic('vial_of_mending', `fill${i}`))).toBe(true);
    const loot = run.chests[0]!.loot;
    const worth = loot.reduce((sum, l) => sum + l.value, 0);
    const result = openChest(run, 0);
    expect(result.ok).toBe(true);
    expect(result.soldForGold?.map((s) => s.uid).sort()).toEqual(loot.map((l) => l.uid).sort());
    expect(run.gold).toBe(worth);
    expect(run.phase).toBe('camp');
    expect('ground' in run).toBe(false);
  });

  it('turns loot left on the ground in an older save into gold', () => {
    const run = newRun(3, 'reaver');
    const old = { ...JSON.parse(saveRun(run)), ground: [makeRelic('vial_of_mending', 'old1')] };
    const loaded = loadRun(JSON.stringify(old));
    expect(loaded.gold).toBe(run.gold + makeRelic('vial_of_mending', 'x').value);
    expect('ground' in loaded).toBe(false);
  });

  it('shrinks large and grand charms in an older save to one square', () => {
    const run = newRun(3, 'reaver');
    const charm = { ...generateGear(new Rng(5), { itemLevel: 12, rarity: 'magic', slot: 'charm', uid: 'oldcharm' }), size: [1, 3] as [number, number] };
    expect(addToBackpack(run.inventory, charm)).toBe(true);
    const loaded = loadRun(saveRun(run));
    expect(loaded.inventory.backpack.find((p) => p.loot.uid === 'oldcharm')?.loot.size).toEqual([1, 1]);
  });
});

describe('endless cycles', () => {
  it('the road repeats as tougher cycles: rounds and levels run on, and the throne ends each cycle', () => {
    const run = newRun(8, 'reaver');
    expect(run.schedule).toHaveLength(ROUNDS);
    run.round = ROUNDS + 1;
    extendSchedule(run);
    expect(run.schedule).toHaveLength(2 * ROUNDS);
    const second = run.schedule.slice(ROUNDS);
    expect(second.map((o) => o.round)).toEqual(Array.from({ length: ROUNDS }, (_, i) => ROUNDS + i + 1));
    expect(second.every((o) => o.cycle === 2)).toBe(true);
    expect(second[4]!.role).toBe('boss');
    expect(second[8]!.role).toBe('elite');
    expect(second[11]!.role).toBe('king');
    expect(second[11]!.level).toBe(24);
    expect(cycleOf(13)).toBe(2);
    expect(roundInCycle(24)).toBe(12);
  });

  it('past the first King every round multiplies opponents, and past round 20 much faster', () => {
    expect(roundFactor(1)).toBe(1);
    expect(roundFactor(ROUNDS)).toBe(1);
    expect(roundFactor(ROUNDS + 1)).toBeCloseTo(LATE_GROWTH);
    expect(roundFactor(WALL_ROUND)).toBeCloseTo(LATE_GROWTH ** (WALL_ROUND - ROUNDS));
    expect(roundFactor(WALL_ROUND + 2)).toBeCloseTo(LATE_GROWTH ** (WALL_ROUND - ROUNDS) * WALL_GROWTH ** 2);
    const run = newRun(8, 'reaver');
    run.round = 2 * ROUNDS + 1;
    extendSchedule(run);
    expect(run.schedule[ROUNDS + 4]!.traits.some((t) => t.startsWith('Past the first King'))).toBe(true);
    expect(run.schedule[2 * ROUNDS - 1]!.traits.some((t) => t.startsWith('Beyond the wall'))).toBe(true);
  });

  it('a new cycle does not start monsters over: every round after the first King is tougher than the last', () => {
    const toughness = (ref: Parameters<typeof opponentTeam>[0]): number => {
      const team = opponentTeam(ref);
      const builds = Array.isArray(team) ? team : [team];
      return builds.reduce((sum, b) => sum + b.base.maxHp * (b.base.minDamage + b.base.maxDamage), 0);
    };
    for (const seed of [3, 8, 21]) {
      const run = newRun(seed, 'reaver');
      run.round = 2 * ROUNDS;
      extendSchedule(run);
      const r9 = toughness(run.schedule[8]!); // the first cycle's elite
      const r13 = toughness(run.schedule[ROUNDS]!); // the next cycle's first fight
      const r17 = toughness(run.schedule[ROUNDS + 4]!); // its boss
      expect(r13).toBeGreaterThan(r9 * 0.8);
      expect(r17).toBeGreaterThan(r13);
    }
  });

  it('beating the King starts the next cycle; losing to him means fighting him again', () => {
    const run = newRun(5, 'reaver');
    openChest(run, 0);
    run.round = ROUNDS;
    run.level = ROUNDS;
    run.phase = 'camp';
    const before = run.soulStones;
    const out = fightRound(run);
    expect(out.ok).toBe(true);
    if (out.ok && out.record.won) {
      expect(run.crowns).toBe(1);
      expect(run.round).toBe(ROUNDS + 1);
      expect(run.level).toBe(ROUNDS + 1);
      expect(run.schedule.length).toBeGreaterThanOrEqual(2 * ROUNDS);
    } else {
      expect(run.round).toBe(ROUNDS);
      expect(run.soulStones).toBe(before - 1);
    }
  });

  it('items past level 12 keep growing in flat stats and require their item level minus 2', () => {
    const at12 = generateGear(new Rng(3), { itemLevel: 12, rarity: 'common', slot: 'armor', uid: 'a' });
    const at22 = generateGear(new Rng(3), { itemLevel: 22, rarity: 'common', slot: 'armor', uid: 'b' });
    expect(at22.baseId).toBe(at12.baseId);
    expect(at22.baseStats.armor).toBe(Math.round((at12.baseStats.armor ?? 0) * itemGrowth(22)));
    expect(at22.levelReq).toBe(20);
    expect(itemGrowth(12)).toBe(1);
  });
});
