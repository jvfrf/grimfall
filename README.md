# Grimfall

A dark, Diablo 2–inspired auto-battler. The design lives in **Grimfall — Game Design Bible** (see `Docs/`); this repository is the game. Implementation status is tracked in `PROGRESS.md`.

**Current phase: 5 (the online game).** Steps 1 and 2 are built (sign-in, key codes, server-checked runs); `DEPLOY.md` puts them on free hosting.

## Getting started (Windows, macOS or Linux)

You need [Node.js](https://nodejs.org/) 20 or newer.

```bash
npm install          # once, from this folder
npm run dev          # the game at http://localhost:5173 (fight viewer: /viewer.html)
npm test             # combat simulation tests
npm run balance      # win rates and fight lengths: example builds against each other and monsters
npm run diag         # each build's damage per second by source, and how long it survives
npm run autoplay     # a bot plays full runs per skill plan: win rate per round, first King %, how far runs go
                     # (-- 300 pyromancer for one class, -- 300 all for every class; ends with a table by zone)
npm run opponents    # the bot's win rate against each monster and pack in rounds 1-9, to find the one that is off
npm run pvp          # player vs player with bot-made builds that reached the throne, tree against tree (npm run pvp -- 60 200)
npm run kings:pool   # remakes the offline throne's Kings (data/kings_pool.json) from bot runs: 3 per tree and tier
npm run build:playtest  # one self-contained HTML file to share with playtesters (packages/client/dist-playtest)
npm run build:share  # the game as a page plus its files (packages/client/dist-share, ~28 files, pictures spread over 8): what the playtest link publishes
npm run sprites      # palette-reduce Blender renders (art/renders) into game sprite sheets
npm run typecheck    # TypeScript checks for core, client and server
```

### The online game

```bash
npm run dev:server   # the online server at :8787, with its own database in packages/server/.pgdata
npm run dev          # the game; its Play online button talks to the server above
npm run keys:mint -- 3 "testing"   # key codes that unlock the online game (stop dev:server first)
npm run build:web    # the game for Cloudflare Pages (packages/client/dist-web)
```

`DEPLOY.md` puts it online on free hosting (Cloudflare Pages, Render, Supabase, itch.io).

`npm run balance -- 2000` runs 2,000 fights per pairing instead of the default 500.

## Layout

```
data/                 All game content as JSON: item bases (incl. charms) and affixes, fixed items (uniques),
                      runes and runewords, relics, classes, skill trees, monsters, packs, zones, dev-made Kings,
                      champion and unique monster modifiers, example builds
packages/core/        The shared game core: deterministic combat simulation. No browser code,
                      so the same code will run in the browser and on the server.
  src/sim.ts          The fight itself
  src/types.ts        Stats, items, relics, triggers, the event log
  src/content.ts      Turns data/ into Builds
  src/skills.ts       Skill trees: rules, rank scaling, synergies
  src/items.ts        Loot generation: bases + rolled affixes, rarity, sockets, level requirements, identify, Empower scrolls
  src/inventory.ts    Paper doll (10 slots), 10×4 backpack with item shapes, relic slots
  src/run.ts          A whole run: schedule, starter chests, fights, levels, soul stones, chests, save/resume
  src/camp.ts         Camp: merchant (buy, sell, buy back), gambler, the Seer (Identify, Absorb), Empower scrolls
  src/runes.ts        Socketing, runewords, the Codex of discovered recipes
  src/actions.ts      Every change a player makes, as data: applied in the browser, replayed by the server
  src/detmath.ts      Powers from + − × ÷ only, so every browser rolls exactly what the server rolls
  test/               Vitest tests: rules, triggers, relics, skills, packs, bosses, items, inventory, runs,
                      camp, runes, balance and run difficulty
  scripts/balance.ts  Mass-simulation balance report
  scripts/diag.ts     Per-build damage and survivability breakdown
  scripts/bot.ts      An ordinary bot that plays full runs (used by autoplay and the difficulty tests)
  scripts/autoplay.ts Runs the bot many times and reports win rates per round and per zone
  scripts/opponents.ts The bot's win rate against each opponent in the first nine rounds
packages/server/      The online server (Node, Hono, Better Auth, Postgres): accounts, key codes,
                      server-checked runs. test/ runs it against an embedded Postgres.
packages/client/      The browser game (Vite + PixiJS), placeholder art
  functions/api/      The Cloudflare Pages proxy that passes /api/* to the server
  index.html          The game: title, class pick, skills, chests, camp, fights, the end of a run
  viewer.html         Dev tool: pick any two fighters and watch a fight
  src/main.ts         Picks the screen from where the run is and routes input
  src/arena.ts        The fight replay (640×360, scaled up), shared by the game and the viewer
  src/game/           Screens (title, town, panels, chests, fight, end, online), the inventory with drag and drop, tooltips, saving to the browser
  src/game/online.ts  The online game: sign-in, and the queue of actions on their way to the server
  src/game.css        The game's look
```

## Playing a run

`npm run dev`, then open http://localhost:5173. The game is a fixed 1280×720 landscape frame that scales to any window (phones held sideways included).

- **Start:** New run → class (Reaver for now) → your first skill point → one of three starter chests.
- **Chests:** after every fight, pick one of three. Its loot goes into your backpack; anything that doesn't fit is sold on the spot for its value.
- **Camp, D2 style:** the town sits in the middle of the screen, with two windows always open beside it. Click the Merchant, the Gambler, the Seer, the Codex or the waypoint to show their window on the left; the right window is your inventory, or your skill tree. Keys: **C** character, **W** waypoint, **K** Codex (left); **I** inventory, **S** skills (right); **Esc** menu.
- **Control bar:** life orb on the left, soul-stone orb on the right, the relic belt (drag up to 3 relics onto it), panel buttons, the current cycle's 12 rounds as a progress bar, and a "New Skill" button when you have points to spend.
- **Inventory:** click an item to pick it up and click where it should go, or drag it. Right-click (or double-click) equips or takes off. Drop a rune on an item to socket it. Shift+click sends an item to the open merchant (sell) or the Seer's altar. Hover anything for its tooltip; gear shows what you're wearing next to it.
- **Runewords:** hidden recipes. Rune tooltips carry lore, the merchant shares a rumor each round, and bright chests can hold torn recipes; the Codex (K) shows what you've pieced together.
- **The Seer:** click an unidentified item in the Seer's list to identify it (or identify all). On the altar, put a sacrifice from your backpack on the left and the item to improve on the right, then **Absorb** (gains one random affix from the sacrifice, plus its sockets, runes and all, up to 6 sockets on any weapon, body armour, helm or shield, uniques included; up to 10 affixes; an affix the item already has grows stronger instead of stacking a copy).
- **Empower scrolls:** chests sometimes hold a Scroll of Protection (red band, for armour pieces and shields) or of Destruction (gold band, for weapons), +1, +2 or +3. Drop one on the item: each level is +1 to every base and affix stat (+1% attack speed). Up to +6 it always works; beyond that it can fail (90% at +7–8 down to 10% at +50 and up) and a failure strips all the item's Empower. There's no cap.
- **Fight:** from the waypoint. A last look at your relics, then the replay (speed 1–5×, or skip) with your life orb draining, then the results.
- The run saves to the browser after every action; close the tab and continue from the title screen. Runewords you discover go into this device's Codex for good.

## How a fight works

- Fixed 50 ms steps and a seeded random number generator: the same two builds and the same seed always produce the identical fight. The server will replay online fights to verify them.
- No live input. Fighters attack on their own timers (attack speed), apply statuses (Bleed, Burn, Poison, Chill, Stun) and fire item triggers. Each status stack has its own timer and falls off on its own; new stacks never refresh old ones.
- Relics: up to 3, single use, built-in triggers (Vial of Mending, Hex Bone, Frost Ward, Purifying Salts, Mirror Shard, Rage Draught). The Crystal Ball and Eye of the Usurper are camp items and are not in the simulation.
- Sudden Death starts at 60 seconds: both sides take 2% of max HP per second, rising every second.
- Every fight returns an event log (for replays and the combat log) and a summary (damage by source, triggers fired, relics used).

## Runs

`newRun(seed, classId)` starts a run; `openChest`, `learnSkill`, `equipItem`, `slotRelics` and `fightRound` play it. A run is plain JSON (`saveRun` / `loadRun`), and every random roll comes from the run's seed, so a saved run resumes exactly. The round schedule follows the bible: mobs and packs in rounds 1–4, a boss in round 5 (revealed from round 3), mobs in 6–8, an elite boss in round 9 (revealed from round 7), then Pretender, Challenger and King. Monsters scale to the round they appear in. Beating the King starts the next 12-round cycle (`extendSchedule`) in new zones. After the first King every round multiplies opponents' life and damage by 1.3, and past round 20 by 3 (`roundFactor` in `core/src/run.ts`), so a strong run ends around round 15 and none passes 20. Some pack rounds are champion packs and some lone monsters are named uniques, with D2-style modifiers (`data/modifiers.json`, `core/src/modifiers.ts`); beating them brightens the chests and pays more gold. Levels have no cap, and items keep growing past level 12. Offline, the throne room holds dev-made Kings: example builds wearing generated gear at their level.

## Camp, runes and charms

Between rounds: the **merchant** sells 4 pieces of gear, 2 relics and a rune each round, buys anything in the backpack for its value, and charges 3× that to sell; sold items can be bought back at the same price until the next fight. The **gambler** sells an unknown item of a chosen type. The **Seer** identifies items for gold, and Absorbs a backpack item into another item (usually a worn one): one of the sacrifice's affixes at random, even blind from an unidentified sacrifice (the improved item must be identified), up to 10 affixes. **Empower** comes from scrolls found in chests (`data/scrolls.json`: families, powers, drop rates and the success table), used by dropping them on an item (`applyScroll` in `core/src/camp.ts`).

**Runes** socket into weapons, body armor, helms and shields and work on their own. The right runes in the right order in a white item with exactly that many sockets make a **runeword**; recipes are hidden until discovered, then kept in the Codex. **Charms** (small, large and grand, each one backpack square; bigger kinds roll stronger values) work just by being in the backpack.

## Packs and bosses

The player's side is always one fighter; the other side can be a single build, a monster, or a pack of 2–4 monsters (`data/encounters.json`). The player attacks the front-most living enemy; every enemy attacks the player. Area effects (`"area": true` on a damage or status effect) hit every enemy, and the cleave stat splashes a % of each attack onto the other enemies.

Bosses get phases through ordinary triggers: `belowHp` for phase changes, a `summon` effect that adds monsters to their side mid-fight, and an `every` trigger with `after` for an enrage timer. Their `traits` are shown in the viewer before the fight.

## Skills

Each class has 3 skill trees of 10 skills (`data/skills/<class>.json`). A fighter gets 1 skill point per level. A skill needs its level requirement and 1 point in each prerequisite, and takes up to 5 ranks. Skills are either passive stats per rank or triggers whose numbers grow per rank (`perRank`), boosted by synergies from other skills. They compile into ordinary items, so their names show up in the combat log and summary. The five newer classes' trees are written by `python3 tools/skills/make_trees.py` (150 skills in one readable file, so they are easy to compare and tune); rerunning it overwrites their JSON files, so edit one or the other.

The Phase 4 item content (bases, affixes, uniques, sets, Corrupted items, runes, runewords, relics) was written in `python3 tools/content/phase4_content.py`, with every trigger's tooltip text made from the trigger itself (`tools/content/content_text.py`). It merges by id into the data files, so rerunning it replaces only its own entries; the data files are what the game reads. Uniques, set pieces and Corrupted items name a `base` and add their own stats to it; sets are in `data/sets.json`.

The classes: the **Reaver** (melee, bleed, war cries, armour and thorns), the **Huntress** (bows and javelins with range, crits, poison, evasion), the **Pyromancer** (fire, frost and lightning at range, burns, mana shields), the **Gravecaller** (bone spells, curses, life drain, plague; no minions), the **Templar** (holy damage that sears the undead, shields and block, thorns, auras) and the **Shadowblade** (katars, crits, dodges and counters, traps). Class weapons (`classes` in `data/bases.json`) drop only for their class; each class's starter chest holds one of its `starterWeapons`.

## Art

Sprites and arena backdrops are pre-rendered from Blender, like Diablo 2's. `art/blender/grim.py` is the shared style kit (camera, lights, materials, jointed figures, rendering); `reaver.py` (3 armour tiers; `--weapon=sword,dagger,great_axe,maul` for the other weapons, `--offhand=buckler,kite,tower` for the shield layers drawn over the body and `--offhand=axe,sword,dagger` for a second weapon in the left hand (dual wielding; `--weapon=none` renders only the layers), `--camp` for the camp version), `heroes.py` (the other five classes, the same way: `-- --class=huntress --tier=medium`, `--weapon=javelin,rod,scepter,sword,axe,dagger` for the weapons they can be drawn with besides their own (or `all`), `--camp`, `--lineup` for a still of every class and tier; options need '='), `monsters.py`, `monsters2.py` (the monsters of the newer zones, built from the parts of `monsters.py` and `heroes.py`), `backdrops.py` (the arenas: a stage, or a zone with a backdrop of its own: `-- --only=rotwood`) `camp.py` (the camp and its people, after the Rogue Encampment) `ui.py` (the interface: window frames, buttons, orbs, stone, written straight to `packages/client/src/ui/`) and `items.py` (inventory pictures for every item, written to `packages/client/src/items/`; `-- --only=broadsword,ash` for a few, `-- --sheet` for a contact sheet), `portraits.py` (a head-and-shoulders portrait of every class in each armour tier, every monster and the camp's people, from the same models, written to `packages/client/src/portraits/`; `-- --only=pyromancer_medium,plague_rat` for a few) build, animate and render each model (`blender --background --python art/blender/monsters.py -- --only=plague_rat`, Blender 5.x; add `--preview` for big quick test renders). Each also saves a `.blend` to open and tweak. The rendered frames go to `art/renders/` (not kept in the project: rerun the scripts to get them back) and `npm run sprites` packs them. The art style guide is in the design bible. To redraw items by hand, `npm run items:sheet` packs every item picture into one 3:2 sheet (`art/item-sheet/items.png`, with a guide showing each item's box and 40 px cells, and `items_reference.png`, the items on plain black for an image generator); edit it and `npm run items:unpack` cuts it back into the item files, writing only those that changed. Re-rendered pictures (an image generator's, say) go in `art/item-sheet/incoming/`, either one PNG per item named after it or a whole re-rendered sheet (each shape found on it goes to the nearest item's box, so some drift is fine); `npm run items:import` removes their background, fits each into its box, matches the game's palette, updates the sheet and the item files, and shows the result in `import_preview.png`. Skill icons too, one sheet per class: `npm run skills:icons` draws placeholder icons for every skill (`packages/client/src/skills/<class>_<skill>.png`, coloured by element, marked by how the skill works) and a `prompt.txt` per class, `npm run skills:sheet -- --set=pyromancer` packs that class's 30 icons one tree per row into `art/skill-sheet/pyromancer/`, and `npm run skills:import -- --set=pyromancer` brings a re-render back from its `incoming/` folder (each icon is cut out as a solid square, so nothing inside it is keyed away). Portraits work the same way: `npm run portraits:sheet` packs them into `art/portrait-sheet/` (`portraits_reference.png` is the one for an image generator), and `npm run portraits:import` brings re-renders from `art/portrait-sheet/incoming/` back (they keep their own colours); `--set=zone-monsters --only=...` works for portraits too (`art/portrait-sheet/zone-monsters/` holds the newer monsters, with a `prompt.txt`). The game shows them in the character window, the waypoint's next opponent, the pre-fight check, the top of the fight and the Merchant's, Gambler's and Seer's windows. To re-render just some items, pack them onto a sheet of their own: `npm run items:sheet -- --set=class-weapons --only=short_bow,javelin,...` writes `art/item-sheet/class-weapons/` (its own layout and `incoming/`), and `npm run items:import -- --set=class-weapons` brings that sheet's re-render back. `art/item-sheet/phase4/` holds the 66 pictures added with the Phase 4 content, with a `prompt.txt`. On a near-black background behind dark items, add `--tolerance=16` (how close to the background colour a pixel must be to count as background; 48 by default), or dark handles are keyed away with it. Character sprites can be re-rendered too, one sheet at a time: `npm run characters:sheet` writes a kit for every character sheet (a class in each armour and weapon, its camp pose, every monster and camp person; not the shield and second-weapon layers drawn over a body) to `art/character-sheet/<name>/`: `<name>_reference.png` (every frame on plain black, 1536 × 1024, each facing starting a new row), `<name>_guide.png` (each frame's square outlined by animation: green idle, red attack, yellow hit, grey death), `layout.json` and a `prompt.txt` naming who it is (from `art/character-sheet/characters.json`, which you can edit; `--set=<name> --force` rewrites a kit's prompt). Put the re-render (PNG or JPEG) in its `incoming/` and `npm run characters:import -- --set=<name>` brings it back: each frame is cut out, its background flood-filled away from the square's edge (tolerance 16 by default, so dark fur and armour stay; `--tolerance=40` for a blotchy background), shrunk back into its exact cell so the feet stay put, and the sheet is repacked with the palette (`npm run sprites -- --only=<name>` packs one sheet); `import_preview.png` shows before and after. The import needs the Blender frames (`art/renders/`, in the cloud session), keeps the originals in `art/renders/<name>/_before_rerender/`, and `npm run characters:revert -- --set=<name>` undoes it. Re-running that sheet's Blender script replaces an imported re-render. Overview pictures of all the art (a character line-up, animated previews, the places, every item and the interface pieces) are in `art/gallery/`; `python art/make_gallery.py` rebuilds them. `npm run sprites` then reduces the frames to Grimfall's shared 256-colour palette (`art/palette.json`; `-- --new-palette` rebuilds it) and packs them into sheets in `packages/client/src/sprites/`, which the arena picks up: monsters by id, classes as `<class>_<look>` from the worn body armour, or `<class>_<look>_<weapon>` when there is a sheet for the wielded weapon's `look`, with `<class>_<look>_off_<shield>` drawn on top for a shield; backdrops by zone id when a zone has its own, otherwise by stage.

### Skins

Skins are new looks for a class, sold for Ash in the online game's shop. `npm run skins:new -- all` (or `-- reaver templar`) makes one new skin per class named: the next free number (`skin_000`, `skin_001`, …), an entry in `data/skins.json` (name, class, price in Ash, `forSale`: edit these by hand), and a re-render kit for every sheet of that class (each armour tier and weapon, and its camp pose) in `art/character-sheet/skin_NNN_<sheet>/`, whose `prompt.txt` asks for the skin's new look. Re-render a kit's reference sheet, put it in its `incoming/` and `npm run characters:import -- --set=skin_NNN_<sheet>` brings it in as `packages/client/src/sprites/skin_NNN_<sheet>` (no Blender frames needed). `npm run skins:status` lists what each skin still lacks; sheets it lacks show the class's own look. With `--blender`, `skins:new` also copies the class's Blender figures to `art/blender/skins/`: change their materials, render them with `blender --background --python art/blender/render_skin.py -- --skin=skin_NNN` and import with `npm run skins:add`. Once a skin is complete, set `forSale` to `true` and deploy: players buy it with Ash and wear it from their next run with that class; Kings they crown keep it.

## Adding content

Add an entry to the right file in `data/`, then run `npm test` and `npm run balance`. Triggers combine a `when` (`fightStart`, `every` N seconds, `hit` every N, `crit`, `block`, `dodge`, `belowHp`, `statusStacks`, `statusApplied`, `enemyTrigger`) with an effect (`damage`, with an optional `drain` that heals; `applyStatus`, `heal`, `buff`, `curse` (lowers an enemy stat for a while), `barrier` (a shield that soaks damage before life), `cleanse`, `immune`, `cancelEnemyTrigger`, `reflectStun`). Stats include `distance` (seconds of free ranged attacks), `holyDamage` (no resistance; monsters marked `undead` take 50% more) and `elementalBonus`.

## Status

See `PROGRESS.md` for what's done, what's next, known issues and the decisions made while building. The balance tests in `packages/core/test/balance.test.ts` fail if a change breaks the current targets.
