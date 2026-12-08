import { describe, expect, it } from 'vitest';
import { encounter, exampleBuild, monsterBuild } from '../src/content.js';
import { simulateFight, type Team } from '../src/sim.js';
import { PLANS, play } from '../scripts/bot.js';
import type { Build } from '../src/types.js';

/** Guards the targets in PROGRESS.md: level-10 builds stay roughly even, fights last 20–40 s. */
const FIGHTS = 200;

function matchup(a: Build, b: Team): { rate: number; avgSeconds: number } {
  let wins = 0;
  let totalMs = 0;
  for (let seed = 1; seed <= FIGHTS; seed++) {
    // Packs stay on side 1; single builds alternate sides.
    const swap = seed % 2 === 0 && !Array.isArray(b);
    const result = swap ? simulateFight(b as Build, a, seed) : simulateFight(a, b, seed);
    totalMs += result.durationMs;
    if (result.winner === null) wins += 0.5;
    else if ((result.winner === 0) !== swap) wins += 1;
  }
  return { rate: wins / FIGHTS, avgSeconds: totalMs / FIGHTS / 1000 };
}

const LEVEL_10 = ['bleed_reaver', 'thornwall_reaver', 'pyre_reaver', 'maul_reaver'];

describe('balance targets', () => {
  for (let i = 0; i < LEVEL_10.length; i++) {
    for (let j = i + 1; j < LEVEL_10.length; j++) {
      const a = LEVEL_10[i]!;
      const b = LEVEL_10[j]!;
      // The example Reavers are hand-made, and since armor pierce (2026-12-06) the physical ones beat
      // the fire Pyre more often. Real player vs player is measured with \`npm run pvp\` (bot-made builds).
      it(`${a} vs ${b}: between 15% and 85%, fights 15–42 s`, () => {
        const { rate, avgSeconds } = matchup(exampleBuild(a), exampleBuild(b));
        expect(rate).toBeGreaterThanOrEqual(0.15);
        expect(rate).toBeLessThanOrEqual(0.85);
        expect(avgSeconds).toBeGreaterThanOrEqual(15);
        expect(avgSeconds).toBeLessThanOrEqual(42);
      });
    }
  }

  it('a level-5 example build beats the round-5 boss often (55–97%)', () => {
    // This build is better geared than a real round-5 player, who wins about half the time
    // (\`npm run opponents\`); the test guards against the boss becoming unbeatable.
    const { rate } = matchup(exampleBuild('midway_reaver'), monsterBuild('the_bonelord'));
    expect(rate).toBeGreaterThanOrEqual(0.55);
    expect(rate).toBeLessThanOrEqual(0.97);
  });

  it('the elite boss is no pushover for the plain level-9 example build (at most 70%)', () => {
    // This build carries no charms or runes, so it's far weaker than a real player at round 9 (who
    // beats the Gravewarden about 78% of the time); the run-level test below checks elites in real runs.
    const { rate } = matchup(exampleBuild('depths_reaver'), monsterBuild('gravewarden'));
    expect(rate).toBeLessThanOrEqual(0.7);
  });

  it('a level-1 starter clears a round-1 pack almost always, in a real fight (10–35 s)', () => {
    const { rate, avgSeconds } = matchup(exampleBuild('starter_reaver'), encounter('runt_pack'));
    expect(rate).toBeGreaterThanOrEqual(0.85);
    expect(avgSeconds).toBeGreaterThanOrEqual(10);
    expect(avgSeconds).toBeLessThanOrEqual(35);
  });

  it('a level-1 starter beats round-1 mobs almost always', () => {
    expect(matchup(exampleBuild('starter_reaver'), monsterBuild('fallen_ghoul')).rate).toBeGreaterThanOrEqual(0.9);
  });
});

describe('run difficulty (the ordinary bot, 150 runs per skill plan)', () => {
  // Targets from PROGRESS.md: an ordinary bot beats the first King roughly 20–30% of the time.
  // These bounds are wider, so normal tuning doesn't trip them, but a broken curve does.
  for (const [name, plan] of Object.entries(PLANS)) {
    it(`${name}: first King beaten 10–45%, round-9 elite won 45–90%, and endless runs still end by cycle 4`, () => {
      const outcomes = Array.from({ length: 150 }, (_, i) => play(1000 + i, plan));
      const crowned = outcomes.filter((o) => o.crowned).length / outcomes.length;
      const atElite = outcomes.filter((o) => o.reached >= 9);
      const eliteWins = atElite.filter((o) => o.wins[8]).length / atElite.length;
      expect(crowned).toBeGreaterThanOrEqual(0.1);
      expect(crowned).toBeLessThanOrEqual(0.45);
      expect(eliteWins).toBeGreaterThanOrEqual(0.45);
      expect(eliteWins).toBeLessThanOrEqual(0.9);
      // Every cycle multiplies opponents again, so no ordinary run gets through cycle 3.
      expect(Math.max(...outcomes.map((o) => o.reached))).toBeLessThanOrEqual(3 * 12);
    }, 60_000);
  }
});

