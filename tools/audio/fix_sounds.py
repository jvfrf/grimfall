# Grimfall: fix the sounds. Run from audio_gen with the Stable Audio venv:
#
#     venv\Scripts\python fix_sounds.py           # do everything below
#     venv\Scripts\python fix_sounds.py --dry     # only list what it would change
#
# 1. Remakes the sounds in CORRECTIONS with new prompts (darker, no ringing chimes,
#    low soft interface clicks, gothic fight music) and makes the new armour sounds.
# 2. Finds any other sound with a sustained high-pitched ring and remakes it darker.
# 3. Takes the harsh top end off the coin sounds.
# 4. Levels the loudness of every sound in the game, voices included, as it's heard (the
#    sub-bass rumble Stable Audio adds is cut first), and fades out sounds that run too long
#    (a monster's death cry stops at 1.8 s).
# Round two (this version): remakes the takes that came out as nothing but rumble, and
# re-levels everything with the new method. What round one did is not redone.
#
# Files are overwritten in place. fix_log.txt remembers what's done, so running it
# again only does what's left. To remake one sound again, delete its file and
# run with --again, or edit its prompt below and run with --again.
import argparse
import os
import random
import time

import numpy as np
import soundfile as sf

output_dir = r"C:\Users\EZ\Desktop\MealzOnWheelz\Grimfall\packages\client\src\audio"
steps = 100
use_fp16 = True
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fix_log.txt")

SFX_STYLE = ", sound effect, isolated, close mic, dry, clean, high quality"
MUSIC_STYLE = ", instrumental, high quality, stereo, mastered"
NO_RING = ", high pitched, ringing, chimes, bells, tinkling, sparkle, shimmer, glass, whistle, shrill, piercing, tinny, coins, jingle"
NO_RUMBLE = ", sub-bass rumble, low frequency hum, drone, earthquake, thunder, muddy"
SFX_NEGATIVE = "music, melody, speech, talking, words, low quality, distorted, noise, hiss, clipping" + NO_RING + NO_RUMBLE
MUSIC_NEGATIVE = ("vocals, lyrics, singing words, low quality, distorted, noise, clipping, abrupt ending, upbeat, happy, "
                  "heroic, epic trailer, bright, major key, pop, rock, electronic, synth, dubstep")
DARKER = ", warm, muted, soft, dull, clear midrange, no ringing, no chimes"
CLEARER = ", clear and present, warm midrange, close, no rumble"

# (sound, versions, seconds, new prompt, low-pass Hz or None). "sound" is the file name without _1, _2...
CORRECTIONS = [
    # --- Interface: low, soft, simple, like Diablo's (high end filtered off) ---
    ("ui/click", 3, 1, "Soft low muffled click of a heavy wooden button, a dull short thud, dark medieval game interface", 2500),
    ("ui/open", 3, 1.5, "Heavy leather-bound book opening, a low soft thump with a short page rustle", 3500),
    ("ui/close", 3, 1, "Heavy leather-bound book closing, a soft low thump", 3000),
    ("ui/error", 3, 1, "Single dull low wooden thunk, muffled and short", 2500),
    ("ui/pickup", 3, 1, "Picking up a heavy leather pouch, a soft low leather and cloth rustle", 4000),
    ("ui/drop", 3, 1, "Leather bag set down on a wooden table, a soft low thud", 3000),
    ("ui/discard", 3, 1, "Heavy sack dropped onto packed dirt, a dull low thud", 3000),
    ("ui/equip/weapon", 3, 1.5, "Heavy sword lifted and gripped, a leather grip creak and a low dull metal scrape, muted", 4500),
    ("ui/equip/jewel", 3, 1, "Small heavy iron ring set down on a wooden table, one dull low clink, muted", 3500),
    ("ui/equip/armor", 3, 1.5, "Putting on a thick leather jerkin, heavy leather creaking and a buckle strap pulled tight, low", 4000),
    # --- Armour by material (new: the game picks one from the item's name) ---
    ("ui/equip/cloth", 3, 1.5, "Heavy wool cloak thrown over the shoulders, a soft low cloth rustle and flap", 4000),
    ("ui/equip/leather", 3, 1.5, "Putting on a thick leather jerkin, heavy leather creaking and a buckle strap pulled tight, low", 4000),
    ("ui/equip/chain", 3, 1.5, "Heavy chainmail shirt pulled on, a dense low muffled metal shuffle, heavy and soft, not coins", 4000),
    ("ui/equip/plate", 3, 1.5, "Heavy steel plate armour strapped on, a low dull metal clank and leather straps, muffled", 4000),
    ("ui/equip/bone", 3, 1.5, "Bone helmet put on, a dry hollow low clack of bone and wood", 4000),
    # --- Stings ---
    ("stinger/level_up", 2, 4, "Dark fantasy level up sting, a deep rising swell of low male choir and a heavy drum hit, ominous and powerful", None),
    ("stinger/crown", 2, 7, "Dark coronation sting, a deep low cathedral bell toll under a swelling dark male choir and timpani, ominous and grand", None),
    # --- Chests and loot: deep and dark instead of chimes ---
    ("chest/open/1", 2, 2.5, "Wooden chest creaking open followed by a faint low magical hum", 6000),
    ("chest/open/2", 2, 3, "Wooden treasure chest creaking open with a soft low magical whoosh", 6000),
    ("chest/open/3", 2, 3.5, "Heavy iron-bound chest lid opening, followed by a deep magical swell, low and warm", 6000),
    ("chest/open/4", 2, 4.5, "Heavy treasure chest bursting open, a deep magical whoosh and a low dark choir swell", 6000),
    ("loot/magic", 3, 2, "Soft low magical whoosh, a dark fantasy item dropping onto stone", 5000),
    ("loot/rare", 3, 2, "Deep magical pulse with a low resonant hum, an item dropping onto stone, dark fantasy", 5000),
    ("loot/set", 3, 2.5, "Mystical low ethereal swell, a dark warm pad rising, dark fantasy", 5000),
    ("loot/unique", 3, 3, "Heavy item dropping onto stone with a deep resonant boom and a low dark choir note, legendary, dark fantasy", 5000),
    # --- Camp ---
    ("identify", 2, 2.5, "Low whispering voices and a soft dark magical breath", 5000),
    ("altar/absorb", 2, 3, "Dark magical energy drawn in, a low rumbling suction and one heavy deep bass pulse", 5000),
    ("scroll/use", 2, 2.5, "Parchment scroll unrolled followed by a low magical whoosh of fire", 6000),
    ("socket/rune", 3, 1, "Heavy stone rune pressed into an iron socket, a dull low click and thud", 4000),
    ("runeword/forged", 2, 3.5, "Ancient runes awakening, a deep resonant drone swelling with a low dark choir, powerful", 5000),
    ("skill/learn", 2, 2.5, "Old tome page turned followed by a low warm magical swell, soft, dark fantasy", 5000),
    # --- Fight ---
    ("hit/holy", 4, 1.5, "Holy magic impact, a warm low burst of light, a deep whoomp", 5000),
    ("heal", 3, 2, "Healing spell, a warm low rising swell, soft breathy magic", 5000),
    ("barrier", 2, 2, "Magical shield forming, a low humming energy swell, deep", 5000),
    ("absorb", 3, 1, "Magical shield absorbing a blow, a low muffled thump with a deep hum", 4000),
    ("status/stun", 2, 2, "Dazed after a heavy blow to the head, a low muffled thump and a dull wobble", 3500),
    ("immune", 3, 1, "Blow deflected off thick armour, a dull low thud", 4000),
    ("relic", 2, 2, "Deep ancient stone drum struck once, resonant and low", 5000),
    ("cancel", 3, 1, "Spell snuffed out, a low sharp magical whoosh cut short", 5000),
    # --- Music: the fight tracks, darker and gothic like the rest ---
    # (the music is remade by make_music.py)
    ("music/fight", 2, 47, "Dark gothic dungeon battle music in the style of Diablo, heavy slow tribal drums, low droning cello, distorted dark strings, ominous low male choir, 95 BPM, minor key, grim and menacing", None),
]

# Round two: these came out as almost pure rumble (under 3% of their sound above 100 Hz) in round one,
# so they're asked for a warm, clear midrange instead of "deep" and "low".
ROUND2 = [
    ("altar/absorb", 2, 3, "Dark magic drawn into an altar, a muffled whoosh sucking inward and a soft thump, warm midrange, clearly audible", 5000),
    ("barrier", 2, 2, "Magical ward forming around a warrior, a soft whooshing swell with a warm hum, clearly audible", 5000),
    ("loot/rare", 3, 2, "Item dropping onto stone with a soft warm magical whoosh, muffled, dark fantasy", 5000),
    ("loot/unique", 3, 3, "Heavy item dropping onto stone, a solid thud followed by a short warm dark choir note, dark fantasy", 5000),
    ("loot/set", 3, 2.5, "Item dropping onto stone with a soft mystical breathy swell, dark fantasy", 5000),
    ("status/stun", 2, 2, "Dazed after a heavy blow, a muffled thump and a short woozy warble, warm and soft", 3500),
    ("absorb", 3, 1, "Magical ward absorbing a blow, a muffled thump with a soft warm whoosh", 4000),
    ("immune", 3, 1, "Blow glancing off thick armour, a dull muffled thud and scrape", 4000),
    ("cancel", 3, 1, "Spell snuffed out like a candle, a short soft whoosh cut off", 5000),
    ("chest/open/2", 2, 3, "Wooden treasure chest creaking open with a soft warm magical whoosh", 6000),
    ("chest/open/3", 2, 3.5, "Heavy iron-bound chest lid creaking open, then a warm magical swell", 6000),
    ("hit/holy", 4, 1.5, "Holy magic striking, a warm soft burst of light, a muffled whoomp with a breathy swell", 5000),
    ("ui/equip/weapon", 3, 1.5, "Sword lifted and gripped, a leather grip creak and a soft dull metal scrape, close", 4500),
    ("ui/pickup", 3, 1, "Picking up a leather pouch, a soft leather and cloth rustle, close", 4000),
    ("ui/error", 3, 1, "Single dull wooden knock on a table, short, close", 2500),
    ("ui/equip/cloth", 3, 1.5, "Wool cloak thrown over the shoulders, a soft cloth rustle and flap, close", 4000),
    ("skill/learn", 2, 2.5, "Old tome page turned, then a soft warm magical breath swelling, dark fantasy", 5000),
]

# Leave these as they are but take off the harsh top end (coins should still sound like coins).
FILTER_ONLY = [("gold/gain", 5000), ("merchant/buy", 5000), ("merchant/sell", 5000)]

# Never scanned for ringing: their high sounds are meant (squeaks, twangs, crackles), or they're voices.
NOT_SCANNED = ("voice/", "monster/", "ambience/", "swing/", "dot/", "music/")
RING_SECONDS = 0.25  # a sound with more than this much sustained high tone gets remade

# The prompts every sound was first made with (used when the scan finds a ringing one).
ORIGINAL = {
    "music/title_1": (47, "Dark fantasy ambient orchestral loop, slow 60 BPM, lone mournful low cello melody over a deep drone, distant male choir, minor key, gothic, haunting, Diablo-like"),
    "music/title_2": (47, "Dark fantasy ambient orchestral loop, slow 60 BPM, lone mournful low cello melody over a deep drone, distant male choir, minor key, gothic, haunting, Diablo-like"),
    "music/camp_1": (47, "Melancholic dark fantasy campfire music, solo medieval lute and nylon guitar fingerpicking, slow 70 BPM, warm and intimate, minor key, folk"),
    "music/camp_2": (47, "Melancholic dark fantasy campfire music, solo medieval lute and nylon guitar fingerpicking, slow 70 BPM, warm and intimate, minor key, folk"),
    "music/fight_1": (47, "Dark fantasy battle music loop, driving war drums and low staccato strings, 120 BPM, tense, minor key, gritty, steady rhythm"),
    "music/fight_2": (47, "Dark fantasy battle music loop, driving war drums and low staccato strings, 120 BPM, tense, minor key, gritty, steady rhythm"),
    "music/boss_1": (47, "Epic dark fantasy boss battle music, huge taiko drums, heavy brass stabs, ominous choir, low string ostinato, 130 BPM, minor key, intense"),
    "music/boss_2": (47, "Epic dark fantasy boss battle music, huge taiko drums, heavy brass stabs, ominous choir, low string ostinato, 130 BPM, minor key, intense"),
    "music/throne_1": (47, "Sinister royal coronation music, slow regal brass fanfare, pipe organ, dark choir and timpani, 90 BPM, minor key, ominous dark fantasy"),
    "music/throne_2": (47, "Sinister royal coronation music, slow regal brass fanfare, pipe organ, dark choir and timpani, 90 BPM, minor key, ominous dark fantasy"),
    "ambience/camp_1": (47, "Campfire crackling at night, soft wood pops and embers, gentle distant wind, an occasional far-off crow caw, field recording, no music"),
    "stinger/victory_1": (4, "Short triumphant orchestral victory sting, brass fanfare and a timpani hit, dark fantasy"),
    "stinger/victory_2": (4, "Short triumphant orchestral victory sting, brass fanfare and a timpani hit, dark fantasy"),
    "stinger/defeat_1": (4, "Short grim orchestral defeat sting, low descending strings and one deep drum hit, dark fantasy"),
    "stinger/defeat_2": (4, "Short grim orchestral defeat sting, low descending strings and one deep drum hit, dark fantasy"),
    "stinger/crown_1": (7, "Majestic coronation sting, cathedral bells ringing and a swelling choir chord, dark fantasy orchestral"),
    "stinger/crown_2": (7, "Majestic coronation sting, cathedral bells ringing and a swelling choir chord, dark fantasy orchestral"),
    "stinger/run_over_1": (6, "A single deep church bell toll with a long reverberant decay, solemn"),
    "stinger/run_over_2": (6, "A single deep church bell toll with a long reverberant decay, solemn"),
    "stinger/level_up_1": (3, "Bright magical level up shimmer, rising chimes and a harp glissando, fantasy game"),
    "stinger/level_up_2": (3, "Bright magical level up shimmer, rising chimes and a harp glissando, fantasy game"),
    "ui/click_1": (1, "Soft wooden button click, light leather tap, very short"),
    "ui/click_2": (1, "Soft wooden button click, light leather tap, very short"),
    "ui/click_3": (1, "Soft wooden button click, light leather tap, very short"),
    "ui/open_1": (1.5, "Old parchment page turning, short"),
    "ui/open_2": (1.5, "Old parchment page turning, short"),
    "ui/open_3": (1.5, "Old parchment page turning, short"),
    "ui/close_1": (1, "Soft leather book closing, gentle thud, short"),
    "ui/close_2": (1, "Soft leather book closing, gentle thud, short"),
    "ui/close_3": (1, "Soft leather book closing, gentle thud, short"),
    "ui/error_1": (1, "Single dull wooden knock, short thud"),
    "ui/error_2": (1, "Single dull wooden knock, short thud"),
    "ui/error_3": (1, "Single dull wooden knock, short thud"),
    "ui/pickup_1": (1, "Picking up chainmail and cloth, short rustle with a light metal jingle"),
    "ui/pickup_2": (1, "Picking up chainmail and cloth, short rustle with a light metal jingle"),
    "ui/pickup_3": (1, "Picking up chainmail and cloth, short rustle with a light metal jingle"),
    "ui/drop_1": (1, "Setting down a leather bag with metal inside, soft short thud"),
    "ui/drop_2": (1, "Setting down a leather bag with metal inside, soft short thud"),
    "ui/drop_3": (1, "Setting down a leather bag with metal inside, soft short thud"),
    "ui/equip/armor_1": (1.5, "Putting on chainmail armor, metal rings rattling and leather straps buckling"),
    "ui/equip/armor_2": (1.5, "Putting on chainmail armor, metal rings rattling and leather straps buckling"),
    "ui/equip/armor_3": (1.5, "Putting on chainmail armor, metal rings rattling and leather straps buckling"),
    "ui/equip/weapon_1": (1.5, "Sword drawn from a scabbard, metallic ring"),
    "ui/equip/weapon_2": (1.5, "Sword drawn from a scabbard, metallic ring"),
    "ui/equip/weapon_3": (1.5, "Sword drawn from a scabbard, metallic ring"),
    "ui/equip/jewel_1": (1, "Small gold ring and jewelry clinking, delicate"),
    "ui/equip/jewel_2": (1, "Small gold ring and jewelry clinking, delicate"),
    "ui/equip/jewel_3": (1, "Small gold ring and jewelry clinking, delicate"),
    "ui/discard_1": (1, "Heavy object dropped into dirt, dull thud"),
    "ui/discard_2": (1, "Heavy object dropped into dirt, dull thud"),
    "ui/discard_3": (1, "Heavy object dropped into dirt, dull thud"),
    "chest/open/0_1": (2, "Old wooden chest lid creaking open"),
    "chest/open/0_2": (2, "Old wooden chest lid creaking open"),
    "chest/open/1_1": (2.5, "Wooden chest creaking open followed by a faint small sparkle chime"),
    "chest/open/1_2": (2.5, "Wooden chest creaking open followed by a faint small sparkle chime"),
    "chest/open/2_1": (3, "Wooden treasure chest opening with a soft magical chime"),
    "chest/open/2_2": (3, "Wooden treasure chest opening with a soft magical chime"),
    "chest/open/3_1": (3.5, "Heavy iron-bound treasure chest opening, rising magical chimes"),
    "chest/open/3_2": (3.5, "Heavy iron-bound treasure chest opening, rising magical chimes"),
    "chest/open/4_1": (4.5, "Heavy treasure chest bursting open, bright magical whoosh, shimmering chimes and a heavenly choir note"),
    "chest/open/4_2": (4.5, "Heavy treasure chest bursting open, bright magical whoosh, shimmering chimes and a heavenly choir note"),
    "chest/reroll_1": (2.5, "Wooden crates shuffled and dragged across a stone floor"),
    "chest/reroll_2": (2.5, "Wooden crates shuffled and dragged across a stone floor"),
    "loot/common_1": (1, "Small leather item dropped on a wooden table, soft thud"),
    "loot/common_2": (1, "Small leather item dropped on a wooden table, soft thud"),
    "loot/common_3": (1, "Small leather item dropped on a wooden table, soft thud"),
    "loot/magic_1": (2, "Light magical ring, soft sparkling chime, fantasy item"),
    "loot/magic_2": (2, "Light magical ring, soft sparkling chime, fantasy item"),
    "loot/magic_3": (2, "Light magical ring, soft sparkling chime, fantasy item"),
    "loot/rare_1": (2, "Bright golden chime, crisp magical sparkle, fantasy loot"),
    "loot/rare_2": (2, "Bright golden chime, crisp magical sparkle, fantasy loot"),
    "loot/rare_3": (2, "Bright golden chime, crisp magical sparkle, fantasy loot"),
    "loot/set_1": (2.5, "Mystical ethereal swell, shimmering pad and a soft chime, fantasy"),
    "loot/set_2": (2.5, "Mystical ethereal swell, shimmering pad and a soft chime, fantasy"),
    "loot/set_3": (2.5, "Mystical ethereal swell, shimmering pad and a soft chime, fantasy"),
    "loot/unique_1": (3, "Rich heavy golden bell chime with deep resonance, legendary item drop, fantasy game"),
    "loot/unique_2": (3, "Rich heavy golden bell chime with deep resonance, legendary item drop, fantasy game"),
    "loot/unique_3": (3, "Rich heavy golden bell chime with deep resonance, legendary item drop, fantasy game"),
    "loot/corrupted_1": (2.5, "Dark corrupted magic, distorted reversed hiss and a low demonic growl, unsettling"),
    "loot/corrupted_2": (2.5, "Dark corrupted magic, distorted reversed hiss and a low demonic growl, unsettling"),
    "loot/corrupted_3": (2.5, "Dark corrupted magic, distorted reversed hiss and a low demonic growl, unsettling"),
    "gold/gain_1": (2, "Handful of gold coins pouring into a leather pouch"),
    "gold/gain_2": (2, "Handful of gold coins pouring into a leather pouch"),
    "gold/gain_3": (2, "Handful of gold coins pouring into a leather pouch"),
    "merchant/buy_1": (2, "Gold coins counted onto a wooden counter, clinking"),
    "merchant/buy_2": (2, "Gold coins counted onto a wooden counter, clinking"),
    "merchant/buy_3": (2, "Gold coins counted onto a wooden counter, clinking"),
    "merchant/sell_1": (1.5, "A few coins dropped into a hand, clinking"),
    "merchant/sell_2": (1.5, "A few coins dropped into a hand, clinking"),
    "merchant/sell_3": (1.5, "A few coins dropped into a hand, clinking"),
    "gamble/roll_1": (2.5, "Wooden box shaken with objects rattling inside, then a latch clicks open"),
    "gamble/roll_2": (2.5, "Wooden box shaken with objects rattling inside, then a latch clicks open"),
    "identify_1": (2.5, "Whispered magical shimmer, soft airy sparkle with faint ghostly whispers"),
    "identify_2": (2.5, "Whispered magical shimmer, soft airy sparkle with faint ghostly whispers"),
    "altar/absorb_1": (3, "Deep magical energy drawn in, low whooshing suction followed by one heavy pulse"),
    "altar/absorb_2": (3, "Deep magical energy drawn in, low whooshing suction followed by one heavy pulse"),
    "scroll/use_1": (2.5, "Parchment scroll unrolled followed by a bright magical flare whoosh"),
    "scroll/use_2": (2.5, "Parchment scroll unrolled followed by a bright magical flare whoosh"),
    "socket/rune_1": (1, "Stone rune clicking firmly into a metal socket"),
    "socket/rune_2": (1, "Stone rune clicking firmly into a metal socket"),
    "socket/rune_3": (1, "Stone rune clicking firmly into a metal socket"),
    "runeword/forged_1": (3.5, "Ancient runes resonating, bright magical chord swelling, crystalline shimmer, fantasy"),
    "runeword/forged_2": (3.5, "Ancient runes resonating, bright magical chord swelling, crystalline shimmer, fantasy"),
    "skill/learn_1": (2.5, "Soft magical rise, gentle shimmer and a warm swell, glowing tome"),
    "skill/learn_2": (2.5, "Soft magical rise, gentle shimmer and a warm swell, glowing tome"),
    "swing/axe_1": (1, "Axe swung hard through the air, heavy whoosh, fight foley"),
    "swing/axe_2": (1, "Axe swung hard through the air, heavy whoosh, fight foley"),
    "swing/axe_3": (1, "Axe swung hard through the air, heavy whoosh, fight foley"),
    "swing/axe_4": (1, "Axe swung hard through the air, heavy whoosh, fight foley"),
    "swing/great_axe_1": (1.5, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    "swing/great_axe_2": (1.5, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    "swing/great_axe_3": (1.5, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    "swing/great_axe_4": (1.5, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    "swing/sword_1": (1, "Sword slash whooshing through the air, sharp"),
    "swing/sword_2": (1, "Sword slash whooshing through the air, sharp"),
    "swing/sword_3": (1, "Sword slash whooshing through the air, sharp"),
    "swing/sword_4": (1, "Sword slash whooshing through the air, sharp"),
    "swing/mace_1": (1, "Heavy mace swung, blunt deep whoosh"),
    "swing/mace_2": (1, "Heavy mace swung, blunt deep whoosh"),
    "swing/mace_3": (1, "Heavy mace swung, blunt deep whoosh"),
    "swing/mace_4": (1, "Heavy mace swung, blunt deep whoosh"),
    "swing/maul_1": (1.5, "Huge war hammer swung, very heavy slow deep whoosh"),
    "swing/maul_2": (1.5, "Huge war hammer swung, very heavy slow deep whoosh"),
    "swing/maul_3": (1.5, "Huge war hammer swung, very heavy slow deep whoosh"),
    "swing/maul_4": (1.5, "Huge war hammer swung, very heavy slow deep whoosh"),
    "swing/dagger_1": (0.8, "Quick dagger stab, short fast swish"),
    "swing/dagger_2": (0.8, "Quick dagger stab, short fast swish"),
    "swing/dagger_3": (0.8, "Quick dagger stab, short fast swish"),
    "swing/dagger_4": (0.8, "Quick dagger stab, short fast swish"),
    "swing/katar_1": (0.8, "Fast punch blade thrust, quick sharp swish"),
    "swing/katar_2": (0.8, "Fast punch blade thrust, quick sharp swish"),
    "swing/katar_3": (0.8, "Fast punch blade thrust, quick sharp swish"),
    "swing/katar_4": (0.8, "Fast punch blade thrust, quick sharp swish"),
    "swing/bow_1": (1.5, "Bowstring released with a twang and an arrow whistling through the air"),
    "swing/bow_2": (1.5, "Bowstring released with a twang and an arrow whistling through the air"),
    "swing/bow_3": (1.5, "Bowstring released with a twang and an arrow whistling through the air"),
    "swing/bow_4": (1.5, "Bowstring released with a twang and an arrow whistling through the air"),
    "swing/javelin_1": (1.5, "Spear thrown, fast whoosh flying through the air"),
    "swing/javelin_2": (1.5, "Spear thrown, fast whoosh flying through the air"),
    "swing/javelin_3": (1.5, "Spear thrown, fast whoosh flying through the air"),
    "swing/javelin_4": (1.5, "Spear thrown, fast whoosh flying through the air"),
    "swing/staff_1": (1.5, "Fireball spell cast, whooshing burst of flame"),
    "swing/staff_2": (1.5, "Fireball spell cast, whooshing burst of flame"),
    "swing/staff_3": (1.5, "Fireball spell cast, whooshing burst of flame"),
    "swing/staff_4": (1.5, "Fireball spell cast, whooshing burst of flame"),
    "swing/wand_1": (1.5, "Dark magic bolt cast, eerie whoosh with a low hum"),
    "swing/wand_2": (1.5, "Dark magic bolt cast, eerie whoosh with a low hum"),
    "swing/wand_3": (1.5, "Dark magic bolt cast, eerie whoosh with a low hum"),
    "swing/wand_4": (1.5, "Dark magic bolt cast, eerie whoosh with a low hum"),
    "swing/rod_1": (1.5, "Lightning bolt spell cast, crackling electric zap"),
    "swing/rod_2": (1.5, "Lightning bolt spell cast, crackling electric zap"),
    "swing/rod_3": (1.5, "Lightning bolt spell cast, crackling electric zap"),
    "swing/rod_4": (1.5, "Lightning bolt spell cast, crackling electric zap"),
    "swing/scepter_1": (1.5, "Holy mace swung with a bright angelic hum, whoosh"),
    "swing/scepter_2": (1.5, "Holy mace swung with a bright angelic hum, whoosh"),
    "swing/scepter_3": (1.5, "Holy mace swung with a bright angelic hum, whoosh"),
    "swing/scepter_4": (1.5, "Holy mace swung with a bright angelic hum, whoosh"),
    "swing/unarmed_1": (0.8, "Fast punch swing, short air whoosh"),
    "swing/unarmed_2": (0.8, "Fast punch swing, short air whoosh"),
    "swing/unarmed_3": (0.8, "Fast punch swing, short air whoosh"),
    "swing/unarmed_4": (0.8, "Fast punch swing, short air whoosh"),
    "swing/claw_1": (1, "Monster claws slashing through the air, fast swipe"),
    "swing/claw_2": (1, "Monster claws slashing through the air, fast swipe"),
    "swing/claw_3": (1, "Monster claws slashing through the air, fast swipe"),
    "swing/claw_4": (1, "Monster claws slashing through the air, fast swipe"),
    "swing/bite_1": (1, "Large animal jaws snapping shut, teeth clack"),
    "swing/bite_2": (1, "Large animal jaws snapping shut, teeth clack"),
    "swing/bite_3": (1, "Large animal jaws snapping shut, teeth clack"),
    "swing/bite_4": (1, "Large animal jaws snapping shut, teeth clack"),
    "hit/physical_1": (1, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    "hit/physical_2": (1, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    "hit/physical_3": (1, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    "hit/physical_4": (1, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    "hit/fire_1": (1.5, "Fire burst impact, flame whoosh and sizzle"),
    "hit/fire_2": (1.5, "Fire burst impact, flame whoosh and sizzle"),
    "hit/fire_3": (1.5, "Fire burst impact, flame whoosh and sizzle"),
    "hit/fire_4": (1.5, "Fire burst impact, flame whoosh and sizzle"),
    "hit/cold_1": (1.5, "Ice shattering impact, frosty crack"),
    "hit/cold_2": (1.5, "Ice shattering impact, frosty crack"),
    "hit/cold_3": (1.5, "Ice shattering impact, frosty crack"),
    "hit/cold_4": (1.5, "Ice shattering impact, frosty crack"),
    "hit/lightning_1": (1.5, "Electric shock impact, sharp lightning crack and zap"),
    "hit/lightning_2": (1.5, "Electric shock impact, sharp lightning crack and zap"),
    "hit/lightning_3": (1.5, "Electric shock impact, sharp lightning crack and zap"),
    "hit/lightning_4": (1.5, "Electric shock impact, sharp lightning crack and zap"),
    "hit/poison_1": (1.5, "Wet acidic splash impact with a bubbling hiss"),
    "hit/poison_2": (1.5, "Wet acidic splash impact with a bubbling hiss"),
    "hit/poison_3": (1.5, "Wet acidic splash impact with a bubbling hiss"),
    "hit/poison_4": (1.5, "Wet acidic splash impact with a bubbling hiss"),
    "hit/holy_1": (1.5, "Bright holy magic impact, shimmering bell-like ring"),
    "hit/holy_2": (1.5, "Bright holy magic impact, shimmering bell-like ring"),
    "hit/holy_3": (1.5, "Bright holy magic impact, shimmering bell-like ring"),
    "hit/holy_4": (1.5, "Bright holy magic impact, shimmering bell-like ring"),
    "hit/crit_1": (1, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),
    "hit/crit_2": (1, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),
    "hit/crit_3": (1, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),
    "hit/crit_4": (1, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),
    "dot/burn_1": (1, "Flesh sizzling briefly, quiet burn"),
    "dot/burn_2": (1, "Flesh sizzling briefly, quiet burn"),
    "dot/burn_3": (1, "Flesh sizzling briefly, quiet burn"),
    "dot/poison_1": (1, "Sickly bubbling liquid, short and quiet"),
    "dot/poison_2": (1, "Sickly bubbling liquid, short and quiet"),
    "dot/poison_3": (1, "Sickly bubbling liquid, short and quiet"),
    "dot/bleed_1": (1, "Blood dripping, small wet squelch, quiet"),
    "dot/bleed_2": (1, "Blood dripping, small wet squelch, quiet"),
    "dot/bleed_3": (1, "Blood dripping, small wet squelch, quiet"),
    "status/stun_1": (2, "Dazed ringing tone after a blow to the head, short metallic whine"),
    "status/stun_2": (2, "Dazed ringing tone after a blow to the head, short metallic whine"),
    "status/chill_1": (2, "Frost spreading over glass, icy crackle"),
    "status/chill_2": (2, "Frost spreading over glass, icy crackle"),
    "dodge_1": (0.8, "Quick cloth whoosh, fast body dodge"),
    "dodge_2": (0.8, "Quick cloth whoosh, fast body dodge"),
    "dodge_3": (0.8, "Quick cloth whoosh, fast body dodge"),
    "dodge_4": (0.8, "Quick cloth whoosh, fast body dodge"),
    "block_1": (1, "Sword striking a wooden shield with a steel rim, solid clang"),
    "block_2": (1, "Sword striking a wooden shield with a steel rim, solid clang"),
    "block_3": (1, "Sword striking a wooden shield with a steel rim, solid clang"),
    "block_4": (1, "Sword striking a wooden shield with a steel rim, solid clang"),
    "barrier_1": (2, "Magical shield forming, humming energy swell"),
    "barrier_2": (2, "Magical shield forming, humming energy swell"),
    "absorb_1": (1, "Magical shield absorbing a hit, glassy thrum"),
    "absorb_2": (1, "Magical shield absorbing a hit, glassy thrum"),
    "absorb_3": (1, "Magical shield absorbing a hit, glassy thrum"),
    "curse_1": (2.5, "Dark curse, ominous whispering voices swelling"),
    "curse_2": (2.5, "Dark curse, ominous whispering voices swelling"),
    "heal_1": (2, "Healing spell, warm rising chime and soft shimmer"),
    "heal_2": (2, "Healing spell, warm rising chime and soft shimmer"),
    "heal_3": (2, "Healing spell, warm rising chime and soft shimmer"),
    "immune_1": (1, "Dull deflected ping, an attack bouncing off"),
    "immune_2": (1, "Dull deflected ping, an attack bouncing off"),
    "immune_3": (1, "Dull deflected ping, an attack bouncing off"),
    "relic_1": (2, "Short ancient bronze gong hit, resonant"),
    "relic_2": (2, "Short ancient bronze gong hit, resonant"),
    "cancel_1": (1, "Sharp magical snap, a spell interrupted"),
    "cancel_2": (1, "Sharp magical snap, a spell interrupted"),
    "cancel_3": (1, "Sharp magical snap, a spell interrupted"),
    "summon_1": (2.5, "Ground bursting open, bones rattling and rising, dark magic"),
    "summon_2": (2.5, "Ground bursting open, bones rattling and rising, dark magic"),
    "sudden_death_1": (5, "Deep war horn blast, long and ominous"),
    "sudden_death_2": (5, "Deep war horn blast, long and ominous"),
    "death/hero_1": (2, "Armored body falling to the ground, metal armor clatter and a heavy thud"),
    "death/hero_2": (2, "Armored body falling to the ground, metal armor clatter and a heavy thud"),
    "death/hero_3": (2, "Armored body falling to the ground, metal armor clatter and a heavy thud"),
    "death/monster_1": (2, "Body collapsing to the ground, heavy thud"),
    "death/monster_2": (2, "Body collapsing to the ground, heavy thud"),
    "death/monster_3": (2, "Body collapsing to the ground, heavy thud"),
    "monster/attack_1": (1, "Monster growl, aggressive creature grunt"),
    "monster/attack_2": (1, "Monster growl, aggressive creature grunt"),
    "monster/attack_3": (1, "Monster growl, aggressive creature grunt"),
    "monster/hurt_1": (1, "Monster pained snarl, short creature yelp"),
    "monster/hurt_2": (1, "Monster pained snarl, short creature yelp"),
    "monster/hurt_3": (1, "Monster pained snarl, short creature yelp"),
    "monster/fallen_runt/attack_1": (1.5, "Small goblin shrieking a battle cry, high pitched"),
    "monster/fallen_runt/attack_2": (1.5, "Small goblin shrieking a battle cry, high pitched"),
    "monster/fallen_runt/hurt_1": (1, "Small goblin squealing in pain"),
    "monster/fallen_runt/hurt_2": (1, "Small goblin squealing in pain"),
    "monster/fallen_runt/death_1": (2.5, "Small goblin dying screech"),
    "monster/fallen_runt/death_2": (2.5, "Small goblin dying screech"),
    "monster/fallen_ghoul/attack_1": (1.5, "Ghoul hissing snarl, raspy creature"),
    "monster/fallen_ghoul/attack_2": (1.5, "Ghoul hissing snarl, raspy creature"),
    "monster/fallen_ghoul/hurt_1": (1, "Ghoul pained hiss"),
    "monster/fallen_ghoul/hurt_2": (1, "Ghoul pained hiss"),
    "monster/fallen_ghoul/death_1": (2.5, "Ghoul dying gurgle"),
    "monster/fallen_ghoul/death_2": (2.5, "Ghoul dying gurgle"),
    "monster/bone_archer/attack_1": (1.5, "Skeleton bones rattling with a dry hiss"),
    "monster/bone_archer/attack_2": (1.5, "Skeleton bones rattling with a dry hiss"),
    "monster/bone_archer/hurt_1": (1, "Skeleton bones clattering from a hit"),
    "monster/bone_archer/hurt_2": (1, "Skeleton bones clattering from a hit"),
    "monster/bone_archer/death_1": (2.5, "Skeleton collapsing into a pile of bones"),
    "monster/bone_archer/death_2": (2.5, "Skeleton collapsing into a pile of bones"),
    "monster/plague_rat/attack_1": (1.5, "Giant rat hissing and squeaking aggressively"),
    "monster/plague_rat/attack_2": (1.5, "Giant rat hissing and squeaking aggressively"),
    "monster/plague_rat/hurt_1": (1, "Rat squealing in pain"),
    "monster/plague_rat/hurt_2": (1, "Rat squealing in pain"),
    "monster/plague_rat/death_1": (2.5, "Rat dying squeak"),
    "monster/plague_rat/death_2": (2.5, "Rat dying squeak"),
    "monster/rotwood_wolf/attack_1": (1.5, "Wolf snarling and growling aggressively"),
    "monster/rotwood_wolf/attack_2": (1.5, "Wolf snarling and growling aggressively"),
    "monster/rotwood_wolf/hurt_1": (1, "Wolf yelping in pain"),
    "monster/rotwood_wolf/hurt_2": (1, "Wolf yelping in pain"),
    "monster/rotwood_wolf/death_1": (2.5, "Wolf dying whimper"),
    "monster/rotwood_wolf/death_2": (2.5, "Wolf dying whimper"),
    "monster/fungal_shambler/attack_1": (1.5, "Wet squelching fungus creature groan"),
    "monster/fungal_shambler/attack_2": (1.5, "Wet squelching fungus creature groan"),
    "monster/fungal_shambler/hurt_1": (1, "Squishy wet creature gurgling in pain"),
    "monster/fungal_shambler/hurt_2": (1, "Squishy wet creature gurgling in pain"),
    "monster/fungal_shambler/death_1": (2.5, "Fungus creature collapsing with a wet squelch and a puff of spores"),
    "monster/fungal_shambler/death_2": (2.5, "Fungus creature collapsing with a wet squelch and a puff of spores"),
    "monster/drowned_thrall/attack_1": (1.5, "Drowned zombie gurgling moan with water bubbling"),
    "monster/drowned_thrall/attack_2": (1.5, "Drowned zombie gurgling moan with water bubbling"),
    "monster/drowned_thrall/hurt_1": (1, "Drowned zombie gurgling grunt"),
    "monster/drowned_thrall/hurt_2": (1, "Drowned zombie gurgling grunt"),
    "monster/drowned_thrall/death_1": (2.5, "Drowned zombie collapsing with a watery splash and gurgle"),
    "monster/drowned_thrall/death_2": (2.5, "Drowned zombie collapsing with a watery splash and gurgle"),
    "monster/drowned_harpooner/attack_1": (1.5, "Drowned sailor zombie gurgling roar"),
    "monster/drowned_harpooner/attack_2": (1.5, "Drowned sailor zombie gurgling roar"),
    "monster/drowned_harpooner/hurt_1": (1, "Waterlogged zombie grunt of pain"),
    "monster/drowned_harpooner/hurt_2": (1, "Waterlogged zombie grunt of pain"),
    "monster/drowned_harpooner/death_1": (2.5, "Drowned zombie falling with a splash and a last gurgle"),
    "monster/drowned_harpooner/death_2": (2.5, "Drowned zombie falling with a splash and a last gurgle"),
    "monster/skeleton_guard/attack_1": (1.5, "Armored skeleton rattle, bones and metal clanking"),
    "monster/skeleton_guard/attack_2": (1.5, "Armored skeleton rattle, bones and metal clanking"),
    "monster/skeleton_guard/hurt_1": (1, "Skeleton bones cracking and armor clanking"),
    "monster/skeleton_guard/hurt_2": (1, "Skeleton bones cracking and armor clanking"),
    "monster/skeleton_guard/death_1": (2.5, "Armored skeleton collapsing, bones and armor clattering"),
    "monster/skeleton_guard/death_2": (2.5, "Armored skeleton collapsing, bones and armor clattering"),
    "monster/blighted_brute/attack_1": (1.5, "Huge brute roaring, deep guttural"),
    "monster/blighted_brute/attack_2": (1.5, "Huge brute roaring, deep guttural"),
    "monster/blighted_brute/hurt_1": (1, "Big brute grunting in pain"),
    "monster/blighted_brute/hurt_2": (1, "Big brute grunting in pain"),
    "monster/blighted_brute/death_1": (2.5, "Huge brute dying groan and a heavy fall"),
    "monster/blighted_brute/death_2": (2.5, "Huge brute dying groan and a heavy fall"),
    "monster/ash_monk/attack_1": (1.5, "Raspy hoarse grunt of effort, dry and dusty"),
    "monster/ash_monk/attack_2": (1.5, "Raspy hoarse grunt of effort, dry and dusty"),
    "monster/ash_monk/hurt_1": (1, "Raspy hoarse grunt of pain"),
    "monster/ash_monk/hurt_2": (1, "Raspy hoarse grunt of pain"),
    "monster/ash_monk/death_1": (2.5, "Raspy dying gasp fading into dust"),
    "monster/ash_monk/death_2": (2.5, "Raspy dying gasp fading into dust"),
    "monster/flame_zealot/attack_1": (1.5, "Fanatic war cry with roaring flames"),
    "monster/flame_zealot/attack_2": (1.5, "Fanatic war cry with roaring flames"),
    "monster/flame_zealot/hurt_1": (1, "Pained grunt with sizzling fire"),
    "monster/flame_zealot/hurt_2": (1, "Pained grunt with sizzling fire"),
    "monster/flame_zealot/death_1": (2.5, "Dying scream fading under crackling fire"),
    "monster/flame_zealot/death_2": (2.5, "Dying scream fading under crackling fire"),
    "monster/grave_hound/attack_1": (1.5, "Demonic hound snarling and barking"),
    "monster/grave_hound/attack_2": (1.5, "Demonic hound snarling and barking"),
    "monster/grave_hound/hurt_1": (1, "Hound yelping in pain"),
    "monster/grave_hound/hurt_2": (1, "Hound yelping in pain"),
    "monster/grave_hound/death_1": (2.5, "Hound dying whine"),
    "monster/grave_hound/death_2": (2.5, "Hound dying whine"),
    "monster/corpse_hulk/attack_1": (1.5, "Massive undead hulk bellowing, deep wet roar"),
    "monster/corpse_hulk/attack_2": (1.5, "Massive undead hulk bellowing, deep wet roar"),
    "monster/corpse_hulk/hurt_1": (1, "Deep wet groan of pain"),
    "monster/corpse_hulk/hurt_2": (1, "Deep wet groan of pain"),
    "monster/corpse_hulk/death_1": (2.5, "Huge corpse collapsing with a wet heavy thud"),
    "monster/corpse_hulk/death_2": (2.5, "Huge corpse collapsing with a wet heavy thud"),
    "monster/the_bonelord/attack_1": (1.5, "Ancient skeleton lord, deep echoing bone rattle and hiss"),
    "monster/the_bonelord/attack_2": (1.5, "Ancient skeleton lord, deep echoing bone rattle and hiss"),
    "monster/the_bonelord/hurt_1": (1, "Bones cracking with an echoing groan"),
    "monster/the_bonelord/hurt_2": (1, "Bones cracking with an echoing groan"),
    "monster/the_bonelord/death_1": (2.5, "Huge skeleton crumbling to dust, bones clattering"),
    "monster/the_bonelord/death_2": (2.5, "Huge skeleton crumbling to dust, bones clattering"),
    "monster/gravewarden/attack_1": (1.5, "Armored undead knight, heavy metal clank and a deep growl"),
    "monster/gravewarden/attack_2": (1.5, "Armored undead knight, heavy metal clank and a deep growl"),
    "monster/gravewarden/hurt_1": (1, "Armored undead grunt with a metal clank"),
    "monster/gravewarden/hurt_2": (1, "Armored undead grunt with a metal clank"),
    "monster/gravewarden/death_1": (2.5, "Armored knight falling, heavy plate armor crash"),
    "monster/gravewarden/death_2": (2.5, "Armored knight falling, heavy plate armor crash"),
    "monster/rotmother/attack_1": (1.5, "Bloated monster wet gurgling hiss"),
    "monster/rotmother/attack_2": (1.5, "Bloated monster wet gurgling hiss"),
    "monster/rotmother/hurt_1": (1, "Wet squelching shriek"),
    "monster/rotmother/hurt_2": (1, "Wet squelching shriek"),
    "monster/rotmother/death_1": (2.5, "Huge bloated creature bursting, wet splatter and gurgle"),
    "monster/rotmother/death_2": (2.5, "Huge bloated creature bursting, wet splatter and gurgle"),
    "monster/tide_witch/attack_1": (1.5, "Witch hissing over crashing water, eerie"),
    "monster/tide_witch/attack_2": (1.5, "Witch hissing over crashing water, eerie"),
    "monster/tide_witch/hurt_1": (1, "Witch shriek with a water splash"),
    "monster/tide_witch/hurt_2": (1, "Witch shriek with a water splash"),
    "monster/tide_witch/death_1": (2.5, "Witch dying wail fading into ocean waves"),
    "monster/tide_witch/death_2": (2.5, "Witch dying wail fading into ocean waves"),
    "monster/rat_king/attack_1": (1.5, "Swarm of rats squeaking and chittering"),
    "monster/rat_king/attack_2": (1.5, "Swarm of rats squeaking and chittering"),
    "monster/rat_king/hurt_1": (1, "Rat swarm squealing angrily"),
    "monster/rat_king/hurt_2": (1, "Rat swarm squealing angrily"),
    "monster/rat_king/death_1": (2.5, "Rat swarm scattering with dying squeals"),
    "monster/rat_king/death_2": (2.5, "Rat swarm scattering with dying squeals"),
    "monster/grimfang/attack_1": (1.5, "Huge wolf aggressive snarl and bark"),
    "monster/grimfang/attack_2": (1.5, "Huge wolf aggressive snarl and bark"),
    "monster/grimfang/hurt_1": (1, "Big wolf yelp and growl"),
    "monster/grimfang/hurt_2": (1, "Big wolf yelp and growl"),
    "monster/grimfang/death_1": (2.5, "Huge wolf dying whine and last growl"),
    "monster/grimfang/death_2": (2.5, "Huge wolf dying whine and last growl"),
    "monster/old_gullet/attack_1": (1.5, "Huge monster deep wet belch and gurgle"),
    "monster/old_gullet/attack_2": (1.5, "Huge monster deep wet belch and gurgle"),
    "monster/old_gullet/hurt_1": (1, "Deep bubbling groan with water gurgling"),
    "monster/old_gullet/hurt_2": (1, "Deep bubbling groan with water gurgling"),
    "monster/old_gullet/death_1": (2.5, "Huge creature collapsing into water, massive splash and gurgle"),
    "monster/old_gullet/death_2": (2.5, "Huge creature collapsing into water, massive splash and gurgle"),
    "monster/burning_abbot/attack_1": (1.5, "Roaring fire with an angry deep shout"),
    "monster/burning_abbot/attack_2": (1.5, "Roaring fire with an angry deep shout"),
    "monster/burning_abbot/hurt_1": (1, "Fire whoosh and a pained grunt"),
    "monster/burning_abbot/hurt_2": (1, "Fire whoosh and a pained grunt"),
    "monster/burning_abbot/death_1": (2.5, "Fire dying out with a long sizzle and a groan"),
    "monster/burning_abbot/death_2": (2.5, "Fire dying out with a long sizzle and a groan"),
    "monster/bone_mother/attack_1": (1.5, "Creepy old witch cackle with rattling bones"),
    "monster/bone_mother/attack_2": (1.5, "Creepy old witch cackle with rattling bones"),
    "monster/bone_mother/hurt_1": (1, "Old witch shrieking in pain"),
    "monster/bone_mother/hurt_2": (1, "Old witch shrieking in pain"),
    "monster/bone_mother/death_1": (2.5, "Witch scream and bones crumbling"),
    "monster/bone_mother/death_2": (2.5, "Witch scream and bones crumbling"),
    "monster/pale_regent/attack_1": (1.5, "Icy wind howl with a cold ghostly hiss"),
    "monster/pale_regent/attack_2": (1.5, "Icy wind howl with a cold ghostly hiss"),
    "monster/pale_regent/hurt_1": (1, "Ghostly cold shriek with ice cracking"),
    "monster/pale_regent/hurt_2": (1, "Ghostly cold shriek with ice cracking"),
    "monster/pale_regent/death_1": (2.5, "Ghost fading wail and ice shattering"),
    "monster/pale_regent/death_2": (2.5, "Ghost fading wail and ice shattering"),
    "voice/boss/grimfang/intro_1": (5, "A single huge wolf giving a long chilling howl at night, reverb"),
    "voice/boss/grimfang/intro_2": (3, "Huge wolf deep rising snarl, menacing"),
    "voice/boss/grimfang/phase_1": (5, "Wolf howling to call its pack, several wolves answering in the distance"),
    "voice/boss/grimfang/phase_2": (3, "Furious wolf barking and snapping its jaws"),
    "voice/boss/grimfang/death_1": (3, "Wounded wolf whining"),
    "voice/boss/grimfang/death_2": (3, "Huge wolf's last rattling growl fading out"),
    "voice/boss/old_gullet/death_2": (4, "Huge bloated sea monster's long, deep gurgling sigh with water bubbling"),
}

# ---------------------------------------------------------------- analysis and levelling
import numpy as np  # noqa: E402  (kept next to the helpers below)
def ringing(x, sr):
    """Share of the loud part that is a sharp, sustained high tone (2-10 kHz), and the high-band energy share."""
    if x.ndim > 1: x = x.mean(1)
    n, hop = 2048, 512
    if len(x) < n: x = np.pad(x, (0, n - len(x)))
    fr = np.lib.stride_tricks.sliding_window_view(x, n)[::hop] * np.hanning(n)
    S = np.abs(np.fft.rfft(fr, axis=1)) ** 2
    f = np.fft.rfftfreq(n, 1 / sr)
    tot = S.sum(1) + 1e-12
    loud = tot > tot.max() * 0.02
    band = (f > 2000) & (f < 10000)
    B = S[loud][:, band]
    tone = B.max(1) / (np.median(B, 1) + 1e-12) > 1000          # a single bin towering over the band
    toneshare = (B.sum(1) / tot[loud]) > 0.35                    # and that band carries real energy
    ring = (tone & toneshare)
    secs = ring.sum() * hop / sr
    return secs, float((S[:, f > 3000].sum(1) / tot)[loud].mean())


def audible(x, sr):
    """Share of the energy above 100 Hz: under 3% means the take is just rumble."""
    m = x.mean(1) - x.mean()
    S = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / sr)
    return float(S[f >= 100].sum() / (S.sum() + 1e-12))



# Loudness each kind of sound is levelled to (dB, as heard: lows under ~100 Hz count less), first match wins.
TARGETS = [("voice/", -19), ("music/", -20), ("ambience/", -28), ("stinger/", -19), ("ui/", -25), ("", -21)]
# Rumble cut: everything below this is removed first (Stable Audio adds sub-bass you can't hear but that eats loudness).
HIGHPASS = [("music/", 30), ("ambience/", 30), ("voice/", 70), ("", 55)]
# Longest a sound may run (seconds); longer ones fade out at the cap. First match wins.
CAPS = [("monster/", {"death": 1.8, "attack": 1.2, "hurt": 0.9}), ("death/", 2.0), ("hit/", 1.0), ("swing/", 1.0),
        ("dot/", 1.0), ("dodge", 0.6), ("block", 0.8), ("immune", 0.8), ("cancel", 0.8), ("ui/", 1.2), ("heal", 1.8)]
MAX_BOOST = 24  # dB: a sound that needs more than this is mostly rumble or noise, so it's left quieter and reported


def _first(table, name):
    return next(v for p, v in table if name.startswith(p))


def _filter(x, sr, gain_fn):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(x.shape[0], 1 / sr)
    g = gain_fn(np.maximum(f, 1e-3))
    return np.fft.irfft(X * g[:, None], n=x.shape[0], axis=0).astype(np.float32)


def highpass(x, sr, hz, order=4):
    return _filter(x, sr, lambda f: 1 / np.sqrt(1 + (hz / f) ** (2 * order)))


def lowpass(x, sr, hz):
    x = x if x.ndim > 1 else x[:, None]
    return _filter(x, sr, lambda f: 1 / np.sqrt(1 + (f / hz) ** 8))


def heard(x, sr):
    """A copy weighted roughly like hearing: lows rolled off below ~100 Hz, a small lift above 2 kHz."""
    return _filter(x, sr, lambda f: (1 / np.sqrt(1 + (100 / f) ** 4)) * (1 + 0.6 / (1 + (2000 / f) ** 2)))


def loudness(x, sr):
    m = heard(x, sr).mean(1)
    n, h = int(sr * 0.4), int(sr * 0.1)
    if len(m) < n:
        m = np.pad(m, (0, n - len(m)))
    ms = (np.lib.stride_tricks.sliding_window_view(m, n)[::h] ** 2).mean(1) + 1e-12
    db = 10 * np.log10(ms)
    return float(10 * np.log10(ms[db > db.max() - 20].mean()))


def cap_for(name):
    for p, c in CAPS:
        if name.startswith(p):
            if isinstance(c, dict):
                return c.get(name.rsplit("/", 1)[-1].rsplit("_", 1)[0])
            return c
    return None


def level(x, sr, name):
    """Cut rumble, cap the length, level to how loud it sounds, keep peaks under -1 dB.
    Returns (audio, boost in dB); a boost at MAX_BOOST means the sound has little you can hear."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    x = x - x.mean(0)
    x = highpass(x, sr, _first(HIGHPASS, name))
    cap = cap_for(name)
    if cap and len(x) > cap * sr:
        x = x[: int(cap * sr)].copy()
        f = min(len(x), int(min(0.3, cap * 0.3) * sr))
        x[-f:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, f)))[:, None]
    if np.abs(x).max() < 1e-6:
        return x, MAX_BOOST
    boost = min(MAX_BOOST, _first(TARGETS, name) - loudness(x, sr))
    x = x * 10 ** (boost / 20)
    if np.abs(x).max() > 0.89:
        t = 0.6
        a = np.abs(x)
        over = a > t
        a[over] = t + (1 - t) * np.tanh((a[over] - t) / (1 - t))
        x = np.sign(x) * a
        x *= min(1.0, 0.89 / np.abs(x).max())
    return x.astype(np.float32), float(boost)


# ---------------------------------------------------------------- files
can_ogg = "OGG" in sf.available_formats()


def find(name):
    for e in (".ogg", ".wav"):
        p = os.path.join(output_dir, *name.split("/")) + e
        if os.path.exists(p):
            return p
    return None


def read(path):
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    return x, sr


def save(name, audio, sr):
    """Write name.ogg in small pieces and check it; .wav if the .ogg comes out empty."""
    base = os.path.join(output_dir, *name.split("/"))
    os.makedirs(os.path.dirname(base), exist_ok=True)
    audio = np.ascontiguousarray(audio, dtype=np.float32)
    if can_ogg:
        path = base + ".ogg"
        with sf.SoundFile(path, "w", sr, audio.shape[1], format="OGG", subtype="VORBIS") as f:
            for s in range(0, len(audio), 16384):
                f.write(audio[s:s + 16384])
        if sf.info(path).frames >= len(audio) * 0.98:
            if os.path.exists(base + ".wav"):
                os.remove(base + ".wav")
            return path
        os.remove(path)
    path = base + ".wav"
    sf.write(path, audio, sr, subtype="PCM_16")
    return path


def all_sounds():
    out = []
    for root, _, files in os.walk(output_dir):
        for f in files:
            if f.endswith((".ogg", ".wav")):
                rel = os.path.relpath(os.path.join(root, f), output_dir).replace(os.sep, "/")
                out.append(rel.rsplit(".", 1)[0])
    return sorted(out)


def load_log():
    try:
        return set(open(LOG, encoding="utf-8").read().split("\n"))
    except FileNotFoundError:
        return set()


def log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(entry + "\n")


def trim(x, sr):
    level_ = np.abs(x).max(axis=1)
    peak = level_.max()
    if peak <= 0:
        return x
    loud = np.where(level_ > peak * 10 ** (-36 / 20))[0]
    tail = np.where(level_ > peak * 10 ** (-50 / 20))[0]
    x = x[max(0, loud[0] - int(0.004 * sr)): tail[-1] + int(0.06 * sr)].copy()
    f = min(len(x), int(0.06 * sr))
    x[-f:] *= np.linspace(1, 0, f)[:, None] ** 2
    return x


def make_loop(x, sr, xfade=2.5):
    x = x[: len(x) - sr]
    n = int(sr * xfade)
    t = np.linspace(0, np.pi / 2, n)[:, None]
    out = x[: len(x) - n].copy()
    out[:n] = x[:n] * np.sin(t) + x[len(x) - n:] * np.cos(t)
    return out


# ---------------------------------------------------------------- plan
ap = argparse.ArgumentParser()
ap.add_argument("--dry", action="store_true", help="only list what would change")
ap.add_argument("--again", action="store_true", help="redo everything, even what fix_log.txt says is done")
args = ap.parse_args()
done = set() if args.again else load_log()

jobs = []  # (file name, seconds, prompt, low-pass, why)
covered = set()
for sound, versions, seconds, prompt, lp in CORRECTIONS:
    covered.add(sound)
    for n in range(1, versions + 1):
        name = f"{sound}_{n}"
        if "remake " + name not in done:
            jobs.append((name, seconds, prompt, lp, "new prompt"))

for sound, versions, seconds, prompt, lp in ROUND2:
    covered.add(sound)
    for n in range(1, versions + 1):
        name = f"{sound}_{n}"
        if "remake2 " + name not in done:
            jobs = [j for j in jobs if j[0] != name]
            jobs.append((name, seconds, prompt, lp, "round two: was rumble"))

print("Scanning for high-pitched ringing and rumble-only takes...")
for name in all_sounds():
    sound = name.rsplit("_", 1)[0]
    if sound in covered or name.startswith(("voice/", "music/", "ambience/")) or any(sound == s for s, _ in FILTER_ONLY):
        continue
    if name not in ORIGINAL:
        continue
    x, sr = read(find(name))
    if "remake2 " + name not in done and audible(x, sr) < 0.03:
        seconds, prompt = ORIGINAL[name]
        jobs.append((name, seconds, prompt + CLEARER, None, "only rumble"))
    elif "remake " + name not in done and not name.startswith(NOT_SCANNED):
        secs, _ = ringing(x, sr)
        if secs > RING_SECONDS:
            seconds, prompt = ORIGINAL[name]
            jobs.append((name, seconds, prompt + DARKER, 6000, f"rings for {secs:.1f}s"))

filters = [(n, hz) for s, hz in FILTER_ONLY for n in all_sounds() if n.rsplit("_", 1)[0] == s and "filter " + n not in done]

print(f"\n{len(jobs)} sounds to remake:")
for name, seconds, prompt, lp, why in jobs:
    print(f"  {name:28s} ({why}) {prompt[:80]}")
print(f"{len(filters)} to soften (top end off): {', '.join(n for n, _ in filters) or '-'}")
if args.dry:
    print("\n(--dry: nothing changed)")
    raise SystemExit

# ---------------------------------------------------------------- remake
if jobs:
    import torch
    from diffusers import StableAudioPipeline

    if not torch.cuda.is_available():
        raise SystemExit("No graphics card found by PyTorch: stopping rather than running on the CPU.")
    gpu = torch.cuda.get_device_properties(0)
    print(f"\nUsing GPU: {gpu.name}, {gpu.total_memory / 1e9:.1f} GB")
    pipe = StableAudioPipeline.from_pretrained(
        "stabilityai/stable-audio-open-1.0", torch_dtype=torch.float16 if use_fp16 else torch.float32
    ).to("cuda")
    sr = pipe.vae.sampling_rate
    for i, (name, seconds, prompt, lp, why) in enumerate(jobs, 1):
        is_loop = name.startswith(("music/", "ambience/"))
        is_music = is_loop or name.startswith("stinger/")
        print(f"\n[{i}/{len(jobs)}] {name}: {prompt}")
        started = time.time()
        audio = pipe(
            prompt + (MUSIC_STYLE if is_music else SFX_STYLE),
            negative_prompt=MUSIC_NEGATIVE if is_music else SFX_NEGATIVE,
            num_inference_steps=steps,
            audio_end_in_s=min(47.0, seconds if is_music else seconds + 0.75),
            generator=torch.Generator("cuda").manual_seed(random.randrange(2**31)),
        ).audios[0]
        x = np.squeeze(audio.detach().float().cpu().numpy())
        x = x[:, None] if x.ndim == 1 else (x.T if x.shape[0] < x.shape[1] else x)
        x = np.ascontiguousarray(x)
        if not np.isfinite(x).all() or np.abs(x).max() < 1e-4:
            print("  !! broken or silent output, skipped (run again to retry; set use_fp16 = False if it keeps happening)")
            continue
        x = make_loop(x, sr) if is_loop else trim(x, sr)
        if lp:
            x = lowpass(x, sr, lp)
        x, _ = level(x, sr, name)
        path = save(name, x, sr)
        log("remake " + name)
        log("remake2 " + name)
        log("level2 " + name)
        print(f"  saved {os.path.basename(path)}, {len(x) / sr:.1f}s, made in {time.time() - started:.0f}s")

# ---------------------------------------------------------------- soften
for name, hz in filters:
    x, sr = read(find(name))
    save(name, level(lowpass(x, sr, hz), sr, name)[0], sr)
    log("filter " + name)
    log("level2 " + name)
    print(f"Softened {name}")

# ---------------------------------------------------------------- level everything
done = load_log()
todo = [n for n in all_sounds() if "level2 " + n not in done]
print(f"\nLevelling the loudness of {len(todo)} sounds...")
for i, name in enumerate(todo, 1):
    path = find(name)
    x, sr = read(path)
    save(name, level(x, sr, name)[0], sr)
    log("level2 " + name)
    if i % 50 == 0 or i == len(todo):
        print(f"  {i}/{len(todo)}")

print("\nDone. Tell Claude, and it'll put the fixed sounds in the online game.")
