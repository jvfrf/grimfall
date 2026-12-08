# Grimfall — Game Design Bible

Dec 2, 2026 · @BIG AL

## 0. Vision

Grimfall is a dark, Diablo 2–inspired auto-battler: you build a warrior from loot over a 12-round climb, then fight other players' saved builds for a throne. It is free to play offline in any browser, and a one-time purchase unlocks the online game.

| Topic | Decision |
| --- | --- |
| Working title | Grimfall (no game by that name found; trademark search still needed before branding) |
| Team | One developer with Unreal experience, working with Claude |
| Goal | Commercial: a free offline game plus a paid online version |
| Timeline | No fixed dates; each phase ships when it passes its quality gate |
| Budget | Up to a few hundred dollars a month |
| Target player | D2 veterans aged 25–45 with little time for ARPGs; auto-battler fans who want a darker, deeper game |
| Sessions | A full run takes 15–25 minutes; a fight lasts 20–40 seconds; runs save after every round |

**Pillars.** Every design decision is checked against these six rules.

1. **Strategy first.** Wins come from build decisions. RNG adds variety; lifetime progression adds breadth, never raw power.
2. **Dark and gritty.** A crude, atmospheric D2-style world with loot that feels great to find.
3. **Familiar in 60 seconds.** Instantly readable to anyone who has played an ARPG; depth unfolds over time.
4. **One more run.** Short sessions, fast fights, and a King on the throne as the reason to return.
5. **Play anywhere.** Any browser, PC or phone, landscape, one account.
6. **Fair to buy.** One purchase, no pay-to-win, ever.

## 1. Run & combat design

A run is a 12-round climb with 3 lives, and every fight is a deterministic real-time simulation the player prepares for but never touches.

**Starting a run**

1. Pick a class.
2. Spend the first skill point in its skill tree.
3. Open 1 of 3 random starter chests. Each holds basic white items, sometimes a blue, and always a usable weapon for the class.

**Run structure**

- Three **soul stones** (lives). Any loss shatters one, whether to a mob, a boss or a King; losing all three ends the run.
- Rounds 1–4 mobs, round 5 boss, rounds 6–8 tougher mobs, round 9 elite boss, rounds 10–12 the King's Throne.
- Beating the round-12 King is a full clear: the build is **Crowned** and takes a throne.
- A run that ends early still pays out, scaled to how far it got.
- The player gains a level every round (win or loss), reaching level 12 at the final King. Each level gives 1 skill point.

**Combat**

- Real-time simulation: each fighter acts on its own timers (attack speed, cooldowns, effects over time, triggers).
- Every fight runs on a fixed seed, so the same two builds always produce the same result. The server replays it to verify, and King defenses can be replayed.
- No live input of any kind. The only pre-fight decision is which relics to slot.
- Fighters stay mostly in place; movement only happens inside actions (lunges, knockbacks, dodges, staggers). An optional distance stat lets ranged attackers land free hits first.
- Full heal after every fight.
- 2× speed button (3× after a zone is cleared), plus a post-fight summary and an optional detailed combat log.
- **Sudden Death** starts around 60 seconds: both sides take increasing damage every second.

**Relics**

- **3 relic slots**, separate from gear. Before each round the player chooses which carried relics to slot.
- Each relic has a built-in trigger and is **single use**: consumed when it fires, gone for the rest of the run.
- Found in chests and sold by the merchant. Kings carry relics too; a King's relics restock for each defense.

| Relic | Fires when | Effect |
| --- | --- | --- |
| Vial of Mending | you drop below 30% HP | heals 35% of max HP |
| Hex Bone | the enemy's first trigger goes off | cancels it |
| Frost Ward | you're set on fire | 5 seconds of burn immunity |
| Purifying Salts | you reach 5 Bleed or Poison stacks | clears all stacks |
| Mirror Shard | you're stunned for the first time | reflects the stun |
| Rage Draught | the fight starts | +50% attack speed for 5 seconds |
| Crystal Ball | used at camp, not in fights | reveals the best item in one chest |
| Eye of the Usurper (very rare) | used before a throne fight, max 1 per round | reveals one of the opponent's three relics |

**World and classes**

Dark fantasy with full magic: fire, cold, lightning and poison, plus curses, necromancy and demonic power. All six classes ship at launch.

| Class | Fantasy | Core build directions |
| --- | --- | --- |
| Reaver | Brutal melee berserker | Two-handers, dual wield, bleed, war cries |
| Huntress | Ranged hunter | Bows and javelins, crits, poison, free hits from range |
| Pyromancer | Elemental caster | Fire, cold and lightning spells, mana shields, burn stacking |
| Gravecaller | Death magic | Curses, bone spells, life drain, poison; no summoned minions |
| Templar | Holy warrior | Shields and block, auras, holy damage, thorns |
| Shadowblade | Assassin | Speed, dodge, traps, burst crits |

Each class has 3 skill trees of about 10 skills, with D2-style synergy bonuses between skills.

## 2. Items, loot & builds

Every run starts with fresh gear, and builds come from chests, levels, runes, relics and the Seer's sacrifices, inside a faithful D2 inventory.

**Inventory (D2 layout, our own art)**

- **Paper doll, 10 slots:** helm and amulet on top; main hand, body armor and off-hand in the middle; gloves, belt, boots and a ring each side of the belt at the bottom. Two-handed weapons fill both hands.
- **Off-hands by class:** shield for anyone; second weapon for Reaver and Shadowblade; quiver for Huntress; orb or focus for Pyromancer; skull or totem for Gravecaller.
- **Class-specific bases** that only one class can use.
- **Backpack:** 10 × 4 grid. Items take their real shape: rings and amulets 1×1, daggers 1×2, swords 1×3, helms and gloves 2×2, body armor 2×3, polearms and staves 2×4.
- **Charms** give passive bonuses from the backpack: small 1×1, large 1×2, grand 1×3.
- The belt is a normal gear slot; relics have their own 3 slots.

**Loot chests**

- After every round, 3 chests appear and the player opens one. Loot spills onto the ground with names in rarity colors.
- **Sparkle** is the only signal: the brighter a chest (dull, glimmer, sparkle, radiant, golden flare), the better its likely contents. A hint, not a guarantee.
- Early chests hold 1–3 items; piles grow as the run goes on (roughly 2–4 mid-run, 3–5 before the Kings).
- Chests hold gear, relics and runes. Every round guarantees at least one gear piece the player can equip right now.

**Levels and requirements**

- Items have a required level. A level-10 unique can drop in round 1 but can't be equipped until level 10, so players plan around future items and spend backpack space holding them.
- Required level is the main balance lever: the strongest items come online for the elite boss and the Kings.

**Rarity tiers**

| Tier | Color | What it is |
| --- | --- | --- |
| Common | White | Base items, often socketed |
| Magic | Blue | 1–2 affixes |
| Rare | Yellow | 3–5 random affixes |
| Set | Green | Fixed bonuses, extra bonuses at 2, 3 or 4 pieces worn |
| Unique | Gold | Fixed, build-defining items that bend the rules |
| Corrupted | Blood red | Very powerful with a real drawback ("+60% damage, but you can't be healed") |

Runewords show in distinctive gold-and-grey text.

**Tags and triggers.** Affixes carry tags (Fire, Cold, Lightning, Poison, Bleed, Thorns, Block, Speed, Crit), and many carry triggers ("On block: deal 20 Fire damage", "Every 3rd hit: apply Bleed", "Below 50% HP: +40% attack speed"). Triggers on one item can set off effects on another; that is where synergies come from.

**Runes and runewords**

- About 25 runes. Each works alone, with a bonus that depends on the item it sits in (weapon: +fire damage; armor: +fire resistance).
- Runes in the right order in a white item with exactly the right sockets form a **runeword**.
- **Recipes are hidden.** Discovering one records it in the Codex, which then shows the recipe. Hints come from lore, merchant rumors and partial recipes in chests.

**Camp (between rounds, one screen)**

| Station | Role |
| --- | --- |
| The 3 chests | Pick one; loot spills out |
| Merchant | Buy and sell for gold; stock refreshes each round |
| Gambler | Pay gold for an unknown item of a chosen type |
| The Seer | Identify, Empower and Absorb |

- **Identify:** rare and better items drop unidentified; identifying costs a little gold.
- **Empower:** sacrifice an equipped item to give another equipped item flat +1 to its stats. The sacrificed slot stays empty until loot fills it. Stat scale stays small so +1 always matters.
- **Absorb:** sacrifice an equipped item; the target gains one random affix from it. Absorbing from an unidentified item is allowed, as a blind gamble.
- **Gold** comes from fights and selling, is spent only at camp, and resets every run.
- Weapon swap is cut. It may return later as an item effect ("Below 50% HP, draw your second weapon").

**Launch content targets**

| Content | Target |
| --- | --- |
| Base item types | \~70 |
| Affixes | \~90, about a third with triggers |
| Uniques | \~60 (about 6 per class, \~24 for anyone) |
| Sets | \~12 (2 per class, 3–4 pieces each) |
| Corrupted items | \~30 |
| Runes | \~25 |
| Runewords | \~30 |
| Relics | \~30 |
| Skills | \~30 per class |

## 3. Lifetime progression & economy

Account progress adds status, knowledge, cosmetics and a small capped luck bonus; it never makes fights easier. All of it is online-only (paid version).

| Reward | What it does | Power or breadth |
| --- | --- | --- |
| Renown | Account level, earned every run, scaled by how far you got; shown on profile and Kings | Status |
| Fortune | Better odds of sparkly chests | Small, capped |
| Codex | Discovered runewords plus a collection of uniques, sets and Corrupted items found | Knowledge |
| Cosmetics | Armor dyes, chest and altar skins, throne decorations, titles | Looks only |
| Starter reroll | Reroll the 3 starter chests once per run | Choice |
| King hall | Every King you crowned, with its defense record | Status |

All six classes are available from the start.

**Fortune.** +1% relative sparkle chance per 5 Renown levels, capped at +10%. It applies in every round, including King rounds, because it only affects chests after fights. It is shown openly on the profile.

**Currencies**

- **Gold:** inside a run only (merchant, gambler, identify); resets every run.
- **Ash:** across runs. Earned from runs (more the further you get), crowning a King, and King tribute. Spent only in the cosmetic shop.
- Any paid cosmetics added later are sold for real money at clear prices. No premium currency.

**Seasons**

- 10–12 weeks. The King's Throne and leaderboards reset; every King retires to its owner's King hall.
- Seasonal cosmetic rewards by placement.
- One seasonal twist per season, such as season-only runewords or "Corrupted items drop twice as often".
- Renown, Fortune, Codex, Ash and cosmetics carry over.

**Hardcore (at launch)**

- One soul stone instead of three.
- Separate Hardcore throne, Kings, ghosts and leaderboards.
- More Ash and Renown, plus Hardcore-only cosmetics.
- Unlocked after the player's first crown. Online and paid only.

**Daily Run**

- Optional. One attempt a day on the same seed for everyone: same starter chests, chest contents, monsters and bosses.
- Rewards Ash only. A daily leaderboard is shown as a display, with no rewards attached.
- No weekly challenges, login streaks or chore-style tasks.

## 4. PvE content

A run is a journey through two random zones to a fixed throne room, and every boss is a known strategy check rather than a surprise.

&#91;embedded content: the 12-round run · 3 stages, 7 steps\]

Zones are picked at random for each run; the throne room never changes.

**Zones**

| Rounds | Stage | Options at launch |
| --- | --- | --- |
| 1–5 | Outer lands | 1 of 3 at random (working names: Blighted Moors, Rotwood, Drowned Village); ends with that zone's boss |
| 6–9 | The Depths | 1 of 3 at random (working names: Sunken Catacombs, Ashen Monastery, Bone Pits); ends with that zone's elite boss |
| 10–12 | The Hollow Throne | Fixed final throne room where the Kings wait |

That gives 9 zone combinations and about 7 arena backdrops at launch. Each zone's monsters have their own traits.

**Mob rounds**

- Most mob rounds are one strong monster.
- Some are packs of 2–4 weaker monsters, shown in the round preview.
- Bosses and Kings are always single targets, so players weigh area damage against single-target damage.

**Bosses**

- Round 5 boss: random from a pool of about 6. 1–2 traits ("Immune to poison", "Heals when it hits", "Thorns 15%") and one phase change at 50% HP ("Summons 2 skeletons", "Attack speed +50%").
- Round 9 elite boss: random from a pool of about 4. 2–3 traits, two phase changes, and an enrage timer around 45 seconds after which its damage climbs steadily.
- The next boss is revealed a few rounds early (for example at the start of round 3), with every trait shown. Nothing is hidden.

**Sudden Death** applies to every fight, mobs, bosses and Kings alike: after about 60 seconds both sides take increasing damage every second.

**No difficulty tiers.** Normal/Nightmare/Hell would split the King pool too thinly. Hardcore, the climb within a run, matchmaking and seasonal twists cover the same needs. An optional "Ascension" modifier ladder may come later.

## 5. Kings (asynchronous PvP)

Players always fight a saved build at the same stage of its run, and winning round 12 freezes their build onto a throne that defends while they are offline. Kings are online and paid only; the free version fights dev-made Kings.

**Throne room**

| Round | Fight | Opponent |
| --- | --- | --- |
| 10 | Pretender | A snapshot of another build as it entered round 10 (it beat the elite boss) |
| 11 | Challenger | A snapshot of a build as it entered round 11 (it beat a Pretender) |
| 12 | The King | A crowned King holding a throne |

- Win round 12 and the build is **crowned**: frozen exactly as it was (gear, runes, relics, skills).
- Dev-made Kings seed the pool at launch and at every season start.

**Matchmaking**

- Stage always matches.
- A hidden skill rating per player, based on how far their runs get; snapshots come from players of similar skill.
- A visible Reign rating per King, rising with each defense; stronger Kings face stronger challengers.
- No repeat opponents in a short span; never your own King. Matching is instant (no regions, no waiting).

**Scouting**

- At rounds 10, 11 and 12 the player is offered 3 opponents and picks one.
- Visible: class, level, all equipped gear with affixes, runes and runewords, skill tree.
- **Relics are never shown.** The very rare Eye of the Usurper reveals one of the opponent's relics, at most once per round.

**Tribute and the crown**

- Each defense won pays the owner Ash, more against higher-rated challengers. Login shows a summary ("Your King defended 14 times, fell twice, and earned 320 Ash").
- A crown has **3 jewels**; each lost defense shatters one. All three gone means dethroned, and the King retires to the owner's King hall.
- A player holds up to 3 Kings at once; a fourth crown replaces one they choose.
- Every defense is saved as a replay.

**Leaderboards (seasonal, public)**

- Most crowns, longest reign, highest Reign rating, and the Daily Run.
- Separate Hardcore boards; per-class filters.
- Click any entry to see the build (relics hidden).
- Display names only, with an offensive-name filter; players can appear as "Anonymous King".

## 6. Technical design

Grimfall runs in the browser on our own engine in TypeScript, and one shared combat core runs both on the player's device and on our server, which verifies every online fight.

**Platforms**

- Played in the browser on Grimfall's own website, on PC and mobile, landscape only.
- Offline play via an installable web app (PWA) that caches the game.
- Consoles are out of scope. Steam and mobile stores are not planned, but the portable core keeps that door open.

**Stack**

| Piece | Choice | Role |
| --- | --- | --- |
| Engine | Our own, TypeScript | Game loop, scenes, UI, inventory, animation, all game rules |
| Rendering | PixiJS (a 2D rendering library) | Draws sprites; we don't write our own WebGL renderer |
| Shared game core | One TypeScript package, no browser code | Combat simulation, loot, runs, items; runs identically on client and server |
| Content | Data files (JSON) | Items, affixes, monsters, relics, runes: never hard-coded |
| Game server | Node.js (TypeScript) | Accounts, runs, chests, fight verification, Kings, matchmaking |
| Database | PostgreSQL | Accounts, ownership, run states, King snapshots, Codex, leaderboards |
| Cache | Redis (optional at first) | Leaderboards, sessions, matchmaking lookups |
| Game files | CDN (e.g. Cloudflare) | Fast loading worldwide |
| Hosting | Managed platform (Fly.io, Railway or Render) + managed PostgreSQL | \~$20–60/month at the start |
| Payments | Stripe or a merchant of record (Paddle, Lemon Squeezy) | Checkout, worldwide sales tax and VAT, refunds |

**Free offline vs paid online**

- Free version: runs fully on the device with no account. Fights are simulated locally and nothing is verified, because nothing competitive depends on them.
- Paid version: every run, chest and fight is checked by the server. The run saves after every round; the animation plays locally while the server verifies, so short connection drops are harmless.
- **Nothing transfers from offline to online,** including the Codex. Local saves can be edited, so offline progress is never trusted.

**Accounts (our own customer system)**

- Logins: guest (upgradable), email and password, email magic link, Google, Discord. All link to one Grimfall account.
- Optional two-factor authentication later.
- Password hashing and session tokens use proven libraries (e.g. argon2); no homemade cryptography.
- Card data never touches our servers.
- Ownership: one "owns Grimfall online" flag per account, set by a payment webhook or a redeemable key code (press, streamers, giveaways).
- Admin dashboard: look up players, grant or revoke ownership, handle refunds, ban cheaters, see sales.
- Terms of service, privacy policy, and account and data deletion on request.

## 7. Art & audio bible

Grimfall should look and sound as close to Diablo 2 as possible while every asset is our own, generated with AI and finished by hand.

**The look**

- Internal resolution 640×360, scaled up cleanly to 1080p, 1440p and phone screens. Characters about 80–100 px tall.
- D2 sprites were shrunk-down 3D renders, not crisp pixel art: soft, noisy shading and slightly fuzzy edges.
- One shared limited palette (256 colors) for a gritty, slightly dithered texture. Every sprite goes through a palette-reduction step (code we write).
- Dark, desaturated colors: browns, rust, bone, sickly greens, deep blood reds. Saturated color only for magic, fire and loot.
- Fixed isometric camera, heavy darkness, light radiating around characters. Torch glow, subtle film grain and vignette.
- UI text drawn at full resolution on top, so it stays crisp.
- **Never copy D2 assets, UI art, item or rune names, or music.** We match the style, not the content.

**AI sprite pipeline**

1. Style bible first: generate 5–10 hero images until one captures the look.
2. Use that image as the reference for everything else.
3. Prompt for "pre-rendered 3D sprite, late-1990s isometric ARPG, 256-color palette, gritty", not "pixel art".
4. Animate idle, attack, cast, hit, block and death.
5. Clean up by hand (e.g. Aseprite), then palette-reduce.

- **Two combat directions only.** Fighters stay in place facing each other diagonally (up-right and down-left), plus a front view for menus. Roughly a quarter of an 8-direction workload.
- **Visible gear in tiers,** like D2: about 3 armor looks (light, medium, heavy) × 5 weapon types per class, generated as complete sprites. Individual items don't get their own sprite layers.
- **Tool:** chosen by a head-to-head test after the docs are done: one Reaver with idle and attack, made in PixelLab and in Scenario, judged against the D2 look.
- **Arenas:** about 7 static isometric backdrops (3 outer lands, 3 Depths, the Hollow Throne).

**Violence.** D2 level: blood splashes, corpses linger briefly, monsters burst on death, a dark demonic theme. Roughly a Mature / 17+ range.

**Audio (AI-generated, then hand-tweaked)**

- Camp: slow, melancholic acoustic guitar over dark ambient pads.
- Fights: low drums, droning strings, dissonant choir. Bosses and the throne: heavier and orchestral.
- Impacts distinct per damage type (fire, cold, lightning, poison).
- Loot sounds by rarity: dull clatter for white, bright chime for rare, deep resonant clang for unique.
- Chest opening, gold, the Seer's sacrifice, soul stone shattering.
- Voices: short barks only (a grunt on a crit, a line when crowned).

**AI asset rule.** Use only AI tools whose plan grants commercial rights, and log which tool and plan made each asset.

## 8. UI/UX

One landscape layout serves every device, and the interface leans on D2 conventions so players feel at home within a minute.

**Layout**

- Landscape only. The same layout scales from phone to monitor.
- Mobile: larger touch targets, tap-to-select and tap-to-place in the inventory, long-press for tooltips.
- D2 paper doll and 10 × 4 backpack (see section 2). Relic slots shown during fights so players see them fire.

**Quality of life**

- Inventory: auto-sort; right-click or double-tap to equip with automatic swapping; "fits here" highlight; item lock; shift-click to send an item to the merchant or the Seer.
- Information: comparison tooltips (green and red against what's equipped); full stat breakdowns with sources; a build summary of tags and active triggers; runeword progress for discovered recipes.
- Loot: names float above drops in rarity colors; uniques get a pillar of light; a key or tap shows all names; gold is picked up automatically.
- Fights: 2× speed (3× after a zone is cleared); skip for fights already won; post-fight summary of damage by source, triggers fired and relics fired; optional detailed combat log.
- Camp: undo the last action (buy back a sold item).
- Settings: colorblind modes, screen shake toggle, UI scale, volume per channel.

**Tutorial**

- A simple guided first run that can be turned on or off at any time in settings.
- One-line hints at the moment they matter ("More sparkle, better loot").
- The first two fights can't be lost.
- Systems appear gradually: gear and chests first; runes and relics in run 2; the Seer, gambler and Corrupted items as they first come up.
- No text walls and no forced tutorial level. An in-game Tome explains every mechanic in depth.

## 9. Business

The full PvE game is free offline, and a $14.99 one-time purchase unlocks the online game: real Kings, Hardcore, seasons and cosmetics.

| Feature | Free (offline, no account) | Paid (online account) |
| --- | --- | --- |
| All 6 classes, all zones, full PvE | Yes | Yes |
| Throne room (rounds 10–12) | Against dev-made Kings | Against real players' Kings |
| Getting crowned, defending, tribute | No | Yes |
| Hardcore | No | Yes |
| Seasons and leaderboards | No | Yes |
| Daily Run | No | Yes |
| Ash, cosmetics, Renown, Fortune | No | Yes |
| Codex | Saved on the device | Saved to the account |
| One account across devices | No | Yes |

- **Price:** $14.99 one-time, with a launch discount to $11.99 for the first few weeks. For reference, Backpack Battles sells for [$14.99 on Steam](https://store.steampowered.com/app/2427700/).
- **No subscription, no battle pass, no ads, no premium currency.**
- **Distribution:** our own website only; checkout through Stripe or a merchant of record.
- **Later, maybe:** paid cosmetics sold directly for real money at clear prices; a Steam release using the same build.

## 10. Production

Grimfall launches as the full game with no fixed dates: six phases, each closed by a quality gate.

&#91;embedded content: production roadmap · 6 phases, 6 quality gates\]

Phase 1 builds one class, the Reaver, until combat feels great, so the other five are added onto a proven system. Players never see this internal order.

**Testing and community**

- A Discord server from phase 2, even while small.
- Closed playtests from phase 2, growing with each phase.
- An open beta of the free offline version before launch; it doubles as marketing.
- Development progress posted as it happens (fight clips, rare drops, sprite work) on TikTok, YouTube Shorts and Reddit (r/diablo2, r/autobattlers, r/indiegaming).

## 11. Open questions and parked ideas

Everything in sections 0–10 is decided; these items still need an answer or are deliberately left for later.

**To decide**

- [ ] Trademark search for "Grimfall", and secure a domain and social handles
- [ ] AI sprite tool: run the PixelLab vs Scenario test
- [ ] AI music and sound tools (commercial-rights plans only)
- [ ] Stripe or a merchant of record (Paddle, Lemon Squeezy) for checkout
- [ ] Final names: zones, bosses, the Seer, runes, relics, uniques
- [ ] Number scale for stats, so Empower's flat +1 always matters
- [ ] Balance numbers: chest pile sizes per round, sparkle odds, gold income and prices, Ash payouts and tribute, Reign rating
- [ ] Exact round when the next boss is revealed

**Parked for later**

- Weapon swap, returning as an item effect ("Below 50% HP, draw your second weapon")
- An "Ascension" ladder of extra rule modifiers for top players
- A Steam release of the same build
- Paid cosmetics sold directly for real money
- Optional two-factor authentication
