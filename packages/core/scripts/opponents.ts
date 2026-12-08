/**
 * Win rates against each opponent in the first nine rounds, over every class and bot plan: finds the one monster or
 * pack that makes a zone too hard. Run with: npm run opponents        (60 runs per plan)
 *                                         npm run opponents -- 200
 */
import { CLASS_PLANS, play } from './bot.js';

const N = Number(process.argv[2] ?? 60);
const s: Record<string, [number, number]> = {};
for (const c of Object.keys(CLASS_PLANS))
  for (const plan of Object.values(CLASS_PLANS[c]!))
    for (let i = 1; i <= N; i++) {
      const o = play(i, plan, c);
      for (const h of o.history.filter((h) => h.round <= 9)) {
        const k = `r${h.round} ${h.opponent.replace(/^(Champion|Unique)\s*/, '')}`;
        (s[k] ??= [0, 0])[0]++;
        if (h.won) s[k]![1]++;
      }
    }
for (const k of Object.keys(s).sort((a, b) => parseInt(a.slice(1)) - parseInt(b.slice(1)) || a.localeCompare(b)))
  if (s[k]![0] >= 30) console.log(k.padEnd(34), String(s[k]![0]).padStart(5), `${Math.round((s[k]![1] / s[k]![0]) * 100)}%`.padStart(5));
