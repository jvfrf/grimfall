import os
import torch
import soundfile as sf
import numpy as np
from diffusers import StableAudioPipeline
import random
import time

# Output folder: Grimfall's audio folder. The game plays any file here whose
# name matches a sound, e.g. hit/fire_1.ogg is the fire hit. Numbered files
# (_1, _2, ...) are versions of one sound; the game picks one at random.
output_dir = r"C:\Users\EZ\Desktop\MealzOnWheelz\Grimfall\packages\client\src\audio"
os.makedirs(output_dir, exist_ok=True)

# One line = one audio file: (file name in the game, seconds, prompt)
prompts = [
    # --- Music (loops) ---
    ("music/title_1", 47, "Dark fantasy ambient orchestral loop, slow 60 BPM, lone mournful low cello melody over a deep drone, distant male choir, minor key, gothic, haunting, Diablo-like"),
    ("music/title_2", 47, "Dark fantasy ambient orchestral loop, slow 60 BPM, lone mournful low cello melody over a deep drone, distant male choir, minor key, gothic, haunting, Diablo-like"),
    ("music/camp_1", 47, "Melancholic dark fantasy campfire music, solo medieval lute and nylon guitar fingerpicking, slow 70 BPM, warm and intimate, minor key, folk"),
    ("music/camp_2", 47, "Melancholic dark fantasy campfire music, solo medieval lute and nylon guitar fingerpicking, slow 70 BPM, warm and intimate, minor key, folk"),
    ("music/fight_1", 47, "Dark fantasy battle music loop, driving war drums and low staccato strings, 120 BPM, tense, minor key, gritty, steady rhythm"),
    ("music/fight_2", 47, "Dark fantasy battle music loop, driving war drums and low staccato strings, 120 BPM, tense, minor key, gritty, steady rhythm"),
    ("music/boss_1", 47, "Epic dark fantasy boss battle music, huge taiko drums, heavy brass stabs, ominous choir, low string ostinato, 130 BPM, minor key, intense"),
    ("music/boss_2", 47, "Epic dark fantasy boss battle music, huge taiko drums, heavy brass stabs, ominous choir, low string ostinato, 130 BPM, minor key, intense"),
    ("music/throne_1", 47, "Sinister royal coronation music, slow regal brass fanfare, pipe organ, dark choir and timpani, 90 BPM, minor key, ominous dark fantasy"),
    ("music/throne_2", 47, "Sinister royal coronation music, slow regal brass fanfare, pipe organ, dark choir and timpani, 90 BPM, minor key, ominous dark fantasy"),

    # --- Ambience (loop) ---
    ("ambience/camp_1", 47, "Campfire crackling at night, soft wood pops and embers, gentle distant wind, an occasional far-off crow caw, field recording, no music"),

    # --- Stings ---
    ("stinger/victory_1", 4, "Short triumphant orchestral victory sting, brass fanfare and a timpani hit, dark fantasy"),
    ("stinger/victory_2", 4, "Short triumphant orchestral victory sting, brass fanfare and a timpani hit, dark fantasy"),
    ("stinger/defeat_1", 4, "Short grim orchestral defeat sting, low descending strings and one deep drum hit, dark fantasy"),
    ("stinger/defeat_2", 4, "Short grim orchestral defeat sting, low descending strings and one deep drum hit, dark fantasy"),
    ("stinger/crown_1", 7, "Majestic coronation sting, cathedral bells ringing and a swelling choir chord, dark fantasy orchestral"),
    ("stinger/crown_2", 7, "Majestic coronation sting, cathedral bells ringing and a swelling choir chord, dark fantasy orchestral"),
    ("stinger/run_over_1", 6, "A single deep church bell toll with a long reverberant decay, solemn"),
    ("stinger/run_over_2", 6, "A single deep church bell toll with a long reverberant decay, solemn"),
    ("stinger/level_up_1", 3, "Bright magical level up shimmer, rising chimes and a harp glissando, fantasy game"),
    ("stinger/level_up_2", 3, "Bright magical level up shimmer, rising chimes and a harp glissando, fantasy game"),

    # --- Interface ---
    ("ui/click_1", 1, "Soft wooden button click, light leather tap, very short"),
    ("ui/click_2", 1, "Soft wooden button click, light leather tap, very short"),
    ("ui/click_3", 1, "Soft wooden button click, light leather tap, very short"),
    ("ui/open_1", 1.5, "Old parchment page turning, short"),
    ("ui/open_2", 1.5, "Old parchment page turning, short"),
    ("ui/open_3", 1.5, "Old parchment page turning, short"),
    ("ui/close_1", 1, "Soft leather book closing, gentle thud, short"),
    ("ui/close_2", 1, "Soft leather book closing, gentle thud, short"),
    ("ui/close_3", 1, "Soft leather book closing, gentle thud, short"),
    ("ui/error_1", 1, "Single dull wooden knock, short thud"),
    ("ui/error_2", 1, "Single dull wooden knock, short thud"),
    ("ui/error_3", 1, "Single dull wooden knock, short thud"),
    ("ui/pickup_1", 1, "Picking up chainmail and cloth, short rustle with a light metal jingle"),
    ("ui/pickup_2", 1, "Picking up chainmail and cloth, short rustle with a light metal jingle"),
    ("ui/pickup_3", 1, "Picking up chainmail and cloth, short rustle with a light metal jingle"),
    ("ui/drop_1", 1, "Setting down a leather bag with metal inside, soft short thud"),
    ("ui/drop_2", 1, "Setting down a leather bag with metal inside, soft short thud"),
    ("ui/drop_3", 1, "Setting down a leather bag with metal inside, soft short thud"),
    ("ui/equip/armor_1", 1.5, "Putting on chainmail armor, metal rings rattling and leather straps buckling"),
    ("ui/equip/armor_2", 1.5, "Putting on chainmail armor, metal rings rattling and leather straps buckling"),
    ("ui/equip/armor_3", 1.5, "Putting on chainmail armor, metal rings rattling and leather straps buckling"),
    ("ui/equip/weapon_1", 1.5, "Sword drawn from a scabbard, metallic ring"),
    ("ui/equip/weapon_2", 1.5, "Sword drawn from a scabbard, metallic ring"),
    ("ui/equip/weapon_3", 1.5, "Sword drawn from a scabbard, metallic ring"),
    ("ui/equip/jewel_1", 1, "Small gold ring and jewelry clinking, delicate"),
    ("ui/equip/jewel_2", 1, "Small gold ring and jewelry clinking, delicate"),
    ("ui/equip/jewel_3", 1, "Small gold ring and jewelry clinking, delicate"),
    ("ui/discard_1", 1, "Heavy object dropped into dirt, dull thud"),
    ("ui/discard_2", 1, "Heavy object dropped into dirt, dull thud"),
    ("ui/discard_3", 1, "Heavy object dropped into dirt, dull thud"),

    # --- Chests ---
    ("chest/open/0_1", 2, "Old wooden chest lid creaking open"),
    ("chest/open/0_2", 2, "Old wooden chest lid creaking open"),
    ("chest/open/1_1", 2.5, "Wooden chest creaking open followed by a faint small sparkle chime"),
    ("chest/open/1_2", 2.5, "Wooden chest creaking open followed by a faint small sparkle chime"),
    ("chest/open/2_1", 3, "Wooden treasure chest opening with a soft magical chime"),
    ("chest/open/2_2", 3, "Wooden treasure chest opening with a soft magical chime"),
    ("chest/open/3_1", 3.5, "Heavy iron-bound treasure chest opening, rising magical chimes"),
    ("chest/open/3_2", 3.5, "Heavy iron-bound treasure chest opening, rising magical chimes"),
    ("chest/open/4_1", 4.5, "Heavy treasure chest bursting open, bright magical whoosh, shimmering chimes and a heavenly choir note"),
    ("chest/open/4_2", 4.5, "Heavy treasure chest bursting open, bright magical whoosh, shimmering chimes and a heavenly choir note"),
    ("chest/reroll_1", 2.5, "Wooden crates shuffled and dragged across a stone floor"),
    ("chest/reroll_2", 2.5, "Wooden crates shuffled and dragged across a stone floor"),

    # --- Loot and camp ---
    ("loot/common_1", 1, "Small leather item dropped on a wooden table, soft thud"),
    ("loot/common_2", 1, "Small leather item dropped on a wooden table, soft thud"),
    ("loot/common_3", 1, "Small leather item dropped on a wooden table, soft thud"),
    ("loot/magic_1", 2, "Light magical ring, soft sparkling chime, fantasy item"),
    ("loot/magic_2", 2, "Light magical ring, soft sparkling chime, fantasy item"),
    ("loot/magic_3", 2, "Light magical ring, soft sparkling chime, fantasy item"),
    ("loot/rare_1", 2, "Bright golden chime, crisp magical sparkle, fantasy loot"),
    ("loot/rare_2", 2, "Bright golden chime, crisp magical sparkle, fantasy loot"),
    ("loot/rare_3", 2, "Bright golden chime, crisp magical sparkle, fantasy loot"),
    ("loot/set_1", 2.5, "Mystical ethereal swell, shimmering pad and a soft chime, fantasy"),
    ("loot/set_2", 2.5, "Mystical ethereal swell, shimmering pad and a soft chime, fantasy"),
    ("loot/set_3", 2.5, "Mystical ethereal swell, shimmering pad and a soft chime, fantasy"),
    ("loot/unique_1", 3, "Rich heavy golden bell chime with deep resonance, legendary item drop, fantasy game"),
    ("loot/unique_2", 3, "Rich heavy golden bell chime with deep resonance, legendary item drop, fantasy game"),
    ("loot/unique_3", 3, "Rich heavy golden bell chime with deep resonance, legendary item drop, fantasy game"),
    ("loot/corrupted_1", 2.5, "Dark corrupted magic, distorted reversed hiss and a low demonic growl, unsettling"),
    ("loot/corrupted_2", 2.5, "Dark corrupted magic, distorted reversed hiss and a low demonic growl, unsettling"),
    ("loot/corrupted_3", 2.5, "Dark corrupted magic, distorted reversed hiss and a low demonic growl, unsettling"),
    ("gold/gain_1", 2, "Handful of gold coins pouring into a leather pouch"),
    ("gold/gain_2", 2, "Handful of gold coins pouring into a leather pouch"),
    ("gold/gain_3", 2, "Handful of gold coins pouring into a leather pouch"),
    ("merchant/buy_1", 2, "Gold coins counted onto a wooden counter, clinking"),
    ("merchant/buy_2", 2, "Gold coins counted onto a wooden counter, clinking"),
    ("merchant/buy_3", 2, "Gold coins counted onto a wooden counter, clinking"),
    ("merchant/sell_1", 1.5, "A few coins dropped into a hand, clinking"),
    ("merchant/sell_2", 1.5, "A few coins dropped into a hand, clinking"),
    ("merchant/sell_3", 1.5, "A few coins dropped into a hand, clinking"),
    ("gamble/roll_1", 2.5, "Wooden box shaken with objects rattling inside, then a latch clicks open"),
    ("gamble/roll_2", 2.5, "Wooden box shaken with objects rattling inside, then a latch clicks open"),
    ("identify_1", 2.5, "Whispered magical shimmer, soft airy sparkle with faint ghostly whispers"),
    ("identify_2", 2.5, "Whispered magical shimmer, soft airy sparkle with faint ghostly whispers"),
    ("altar/absorb_1", 3, "Deep magical energy drawn in, low whooshing suction followed by one heavy pulse"),
    ("altar/absorb_2", 3, "Deep magical energy drawn in, low whooshing suction followed by one heavy pulse"),
    ("scroll/use_1", 2.5, "Parchment scroll unrolled followed by a bright magical flare whoosh"),
    ("scroll/use_2", 2.5, "Parchment scroll unrolled followed by a bright magical flare whoosh"),
    ("socket/rune_1", 1, "Stone rune clicking firmly into a metal socket"),
    ("socket/rune_2", 1, "Stone rune clicking firmly into a metal socket"),
    ("socket/rune_3", 1, "Stone rune clicking firmly into a metal socket"),
    ("runeword/forged_1", 3.5, "Ancient runes resonating, bright magical chord swelling, crystalline shimmer, fantasy"),
    ("runeword/forged_2", 3.5, "Ancient runes resonating, bright magical chord swelling, crystalline shimmer, fantasy"),
    ("skill/learn_1", 2.5, "Soft magical rise, gentle shimmer and a warm swell, glowing tome"),
    ("skill/learn_2", 2.5, "Soft magical rise, gentle shimmer and a warm swell, glowing tome"),

    # --- Weapons (an attack starts) ---
    ("swing/axe_1", 1, "Axe swung hard through the air, heavy whoosh, fight foley"),
    ("swing/axe_2", 1, "Axe swung hard through the air, heavy whoosh, fight foley"),
    ("swing/axe_3", 1, "Axe swung hard through the air, heavy whoosh, fight foley"),
    ("swing/axe_4", 1, "Axe swung hard through the air, heavy whoosh, fight foley"),
    ("swing/great_axe_1", 1.5, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    ("swing/great_axe_2", 1.5, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    ("swing/great_axe_3", 1.5, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    ("swing/great_axe_4", 1.5, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    ("swing/sword_1", 1, "Sword slash whooshing through the air, sharp"),
    ("swing/sword_2", 1, "Sword slash whooshing through the air, sharp"),
    ("swing/sword_3", 1, "Sword slash whooshing through the air, sharp"),
    ("swing/sword_4", 1, "Sword slash whooshing through the air, sharp"),
    ("swing/mace_1", 1, "Heavy mace swung, blunt deep whoosh"),
    ("swing/mace_2", 1, "Heavy mace swung, blunt deep whoosh"),
    ("swing/mace_3", 1, "Heavy mace swung, blunt deep whoosh"),
    ("swing/mace_4", 1, "Heavy mace swung, blunt deep whoosh"),
    ("swing/maul_1", 1.5, "Huge war hammer swung, very heavy slow deep whoosh"),
    ("swing/maul_2", 1.5, "Huge war hammer swung, very heavy slow deep whoosh"),
    ("swing/maul_3", 1.5, "Huge war hammer swung, very heavy slow deep whoosh"),
    ("swing/maul_4", 1.5, "Huge war hammer swung, very heavy slow deep whoosh"),
    ("swing/dagger_1", 0.8, "Quick dagger stab, short fast swish"),
    ("swing/dagger_2", 0.8, "Quick dagger stab, short fast swish"),
    ("swing/dagger_3", 0.8, "Quick dagger stab, short fast swish"),
    ("swing/dagger_4", 0.8, "Quick dagger stab, short fast swish"),
    ("swing/katar_1", 0.8, "Fast punch blade thrust, quick sharp swish"),
    ("swing/katar_2", 0.8, "Fast punch blade thrust, quick sharp swish"),
    ("swing/katar_3", 0.8, "Fast punch blade thrust, quick sharp swish"),
    ("swing/katar_4", 0.8, "Fast punch blade thrust, quick sharp swish"),
    ("swing/bow_1", 1.5, "Bowstring released with a twang and an arrow whistling through the air"),
    ("swing/bow_2", 1.5, "Bowstring released with a twang and an arrow whistling through the air"),
    ("swing/bow_3", 1.5, "Bowstring released with a twang and an arrow whistling through the air"),
    ("swing/bow_4", 1.5, "Bowstring released with a twang and an arrow whistling through the air"),
    ("swing/javelin_1", 1.5, "Spear thrown, fast whoosh flying through the air"),
    ("swing/javelin_2", 1.5, "Spear thrown, fast whoosh flying through the air"),
    ("swing/javelin_3", 1.5, "Spear thrown, fast whoosh flying through the air"),
    ("swing/javelin_4", 1.5, "Spear thrown, fast whoosh flying through the air"),
    ("swing/staff_1", 1.5, "Fireball spell cast, whooshing burst of flame"),
    ("swing/staff_2", 1.5, "Fireball spell cast, whooshing burst of flame"),
    ("swing/staff_3", 1.5, "Fireball spell cast, whooshing burst of flame"),
    ("swing/staff_4", 1.5, "Fireball spell cast, whooshing burst of flame"),
    ("swing/wand_1", 1.5, "Dark magic bolt cast, eerie whoosh with a low hum"),
    ("swing/wand_2", 1.5, "Dark magic bolt cast, eerie whoosh with a low hum"),
    ("swing/wand_3", 1.5, "Dark magic bolt cast, eerie whoosh with a low hum"),
    ("swing/wand_4", 1.5, "Dark magic bolt cast, eerie whoosh with a low hum"),
    ("swing/rod_1", 1.5, "Lightning bolt spell cast, crackling electric zap"),
    ("swing/rod_2", 1.5, "Lightning bolt spell cast, crackling electric zap"),
    ("swing/rod_3", 1.5, "Lightning bolt spell cast, crackling electric zap"),
    ("swing/rod_4", 1.5, "Lightning bolt spell cast, crackling electric zap"),
    ("swing/scepter_1", 1.5, "Holy mace swung with a bright angelic hum, whoosh"),
    ("swing/scepter_2", 1.5, "Holy mace swung with a bright angelic hum, whoosh"),
    ("swing/scepter_3", 1.5, "Holy mace swung with a bright angelic hum, whoosh"),
    ("swing/scepter_4", 1.5, "Holy mace swung with a bright angelic hum, whoosh"),
    ("swing/unarmed_1", 0.8, "Fast punch swing, short air whoosh"),
    ("swing/unarmed_2", 0.8, "Fast punch swing, short air whoosh"),
    ("swing/unarmed_3", 0.8, "Fast punch swing, short air whoosh"),
    ("swing/unarmed_4", 0.8, "Fast punch swing, short air whoosh"),
    ("swing/claw_1", 1, "Monster claws slashing through the air, fast swipe"),
    ("swing/claw_2", 1, "Monster claws slashing through the air, fast swipe"),
    ("swing/claw_3", 1, "Monster claws slashing through the air, fast swipe"),
    ("swing/claw_4", 1, "Monster claws slashing through the air, fast swipe"),
    ("swing/bite_1", 1, "Large animal jaws snapping shut, teeth clack"),
    ("swing/bite_2", 1, "Large animal jaws snapping shut, teeth clack"),
    ("swing/bite_3", 1, "Large animal jaws snapping shut, teeth clack"),
    ("swing/bite_4", 1, "Large animal jaws snapping shut, teeth clack"),

    # --- Hits ---
    ("hit/physical_1", 1, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    ("hit/physical_2", 1, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    ("hit/physical_3", 1, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    ("hit/physical_4", 1, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    ("hit/fire_1", 1.5, "Fire burst impact, flame whoosh and sizzle"),
    ("hit/fire_2", 1.5, "Fire burst impact, flame whoosh and sizzle"),
    ("hit/fire_3", 1.5, "Fire burst impact, flame whoosh and sizzle"),
    ("hit/fire_4", 1.5, "Fire burst impact, flame whoosh and sizzle"),
    ("hit/cold_1", 1.5, "Ice shattering impact, frosty crack"),
    ("hit/cold_2", 1.5, "Ice shattering impact, frosty crack"),
    ("hit/cold_3", 1.5, "Ice shattering impact, frosty crack"),
    ("hit/cold_4", 1.5, "Ice shattering impact, frosty crack"),
    ("hit/lightning_1", 1.5, "Electric shock impact, sharp lightning crack and zap"),
    ("hit/lightning_2", 1.5, "Electric shock impact, sharp lightning crack and zap"),
    ("hit/lightning_3", 1.5, "Electric shock impact, sharp lightning crack and zap"),
    ("hit/lightning_4", 1.5, "Electric shock impact, sharp lightning crack and zap"),
    ("hit/poison_1", 1.5, "Wet acidic splash impact with a bubbling hiss"),
    ("hit/poison_2", 1.5, "Wet acidic splash impact with a bubbling hiss"),
    ("hit/poison_3", 1.5, "Wet acidic splash impact with a bubbling hiss"),
    ("hit/poison_4", 1.5, "Wet acidic splash impact with a bubbling hiss"),
    ("hit/holy_1", 1.5, "Bright holy magic impact, shimmering bell-like ring"),
    ("hit/holy_2", 1.5, "Bright holy magic impact, shimmering bell-like ring"),
    ("hit/holy_3", 1.5, "Bright holy magic impact, shimmering bell-like ring"),
    ("hit/holy_4", 1.5, "Bright holy magic impact, shimmering bell-like ring"),
    ("hit/crit_1", 1, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),
    ("hit/crit_2", 1, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),
    ("hit/crit_3", 1, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),
    ("hit/crit_4", 1, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),

    # --- Damage over time ---
    ("dot/burn_1", 1, "Flesh sizzling briefly, quiet burn"),
    ("dot/burn_2", 1, "Flesh sizzling briefly, quiet burn"),
    ("dot/burn_3", 1, "Flesh sizzling briefly, quiet burn"),
    ("dot/poison_1", 1, "Sickly bubbling liquid, short and quiet"),
    ("dot/poison_2", 1, "Sickly bubbling liquid, short and quiet"),
    ("dot/poison_3", 1, "Sickly bubbling liquid, short and quiet"),
    ("dot/bleed_1", 1, "Blood dripping, small wet squelch, quiet"),
    ("dot/bleed_2", 1, "Blood dripping, small wet squelch, quiet"),
    ("dot/bleed_3", 1, "Blood dripping, small wet squelch, quiet"),

    # --- Fight effects ---
    ("status/stun_1", 2, "Dazed ringing tone after a blow to the head, short metallic whine"),
    ("status/stun_2", 2, "Dazed ringing tone after a blow to the head, short metallic whine"),
    ("status/chill_1", 2, "Frost spreading over glass, icy crackle"),
    ("status/chill_2", 2, "Frost spreading over glass, icy crackle"),
    ("dodge_1", 0.8, "Quick cloth whoosh, fast body dodge"),
    ("dodge_2", 0.8, "Quick cloth whoosh, fast body dodge"),
    ("dodge_3", 0.8, "Quick cloth whoosh, fast body dodge"),
    ("dodge_4", 0.8, "Quick cloth whoosh, fast body dodge"),
    ("block_1", 1, "Sword striking a wooden shield with a steel rim, solid clang"),
    ("block_2", 1, "Sword striking a wooden shield with a steel rim, solid clang"),
    ("block_3", 1, "Sword striking a wooden shield with a steel rim, solid clang"),
    ("block_4", 1, "Sword striking a wooden shield with a steel rim, solid clang"),
    ("barrier_1", 2, "Magical shield forming, humming energy swell"),
    ("barrier_2", 2, "Magical shield forming, humming energy swell"),
    ("absorb_1", 1, "Magical shield absorbing a hit, glassy thrum"),
    ("absorb_2", 1, "Magical shield absorbing a hit, glassy thrum"),
    ("absorb_3", 1, "Magical shield absorbing a hit, glassy thrum"),
    ("curse_1", 2.5, "Dark curse, ominous whispering voices swelling"),
    ("curse_2", 2.5, "Dark curse, ominous whispering voices swelling"),
    ("heal_1", 2, "Healing spell, warm rising chime and soft shimmer"),
    ("heal_2", 2, "Healing spell, warm rising chime and soft shimmer"),
    ("heal_3", 2, "Healing spell, warm rising chime and soft shimmer"),
    ("immune_1", 1, "Dull deflected ping, an attack bouncing off"),
    ("immune_2", 1, "Dull deflected ping, an attack bouncing off"),
    ("immune_3", 1, "Dull deflected ping, an attack bouncing off"),
    ("relic_1", 2, "Short ancient bronze gong hit, resonant"),
    ("relic_2", 2, "Short ancient bronze gong hit, resonant"),
    ("cancel_1", 1, "Sharp magical snap, a spell interrupted"),
    ("cancel_2", 1, "Sharp magical snap, a spell interrupted"),
    ("cancel_3", 1, "Sharp magical snap, a spell interrupted"),
    ("summon_1", 2.5, "Ground bursting open, bones rattling and rising, dark magic"),
    ("summon_2", 2.5, "Ground bursting open, bones rattling and rising, dark magic"),
    ("sudden_death_1", 5, "Deep war horn blast, long and ominous"),
    ("sudden_death_2", 5, "Deep war horn blast, long and ominous"),

    # --- Deaths ---
    ("death/hero_1", 2, "Armored body falling to the ground, metal armor clatter and a heavy thud"),
    ("death/hero_2", 2, "Armored body falling to the ground, metal armor clatter and a heavy thud"),
    ("death/hero_3", 2, "Armored body falling to the ground, metal armor clatter and a heavy thud"),
    ("death/monster_1", 2, "Body collapsing to the ground, heavy thud"),
    ("death/monster_2", 2, "Body collapsing to the ground, heavy thud"),
    ("death/monster_3", 2, "Body collapsing to the ground, heavy thud"),

    # --- Fight effects ---
    ("monster/attack_1", 1, "Monster growl, aggressive creature grunt"),
    ("monster/attack_2", 1, "Monster growl, aggressive creature grunt"),
    ("monster/attack_3", 1, "Monster growl, aggressive creature grunt"),
    ("monster/hurt_1", 1, "Monster pained snarl, short creature yelp"),
    ("monster/hurt_2", 1, "Monster pained snarl, short creature yelp"),
    ("monster/hurt_3", 1, "Monster pained snarl, short creature yelp"),

    # --- Monster cries: fallen runt ---
    ("monster/fallen_runt/attack_1", 1.5, "Small goblin shrieking a battle cry, high pitched"),
    ("monster/fallen_runt/attack_2", 1.5, "Small goblin shrieking a battle cry, high pitched"),
    ("monster/fallen_runt/hurt_1", 1, "Small goblin squealing in pain"),
    ("monster/fallen_runt/hurt_2", 1, "Small goblin squealing in pain"),
    ("monster/fallen_runt/death_1", 2.5, "Small goblin dying screech"),
    ("monster/fallen_runt/death_2", 2.5, "Small goblin dying screech"),

    # --- Monster cries: fallen ghoul ---
    ("monster/fallen_ghoul/attack_1", 1.5, "Ghoul hissing snarl, raspy creature"),
    ("monster/fallen_ghoul/attack_2", 1.5, "Ghoul hissing snarl, raspy creature"),
    ("monster/fallen_ghoul/hurt_1", 1, "Ghoul pained hiss"),
    ("monster/fallen_ghoul/hurt_2", 1, "Ghoul pained hiss"),
    ("monster/fallen_ghoul/death_1", 2.5, "Ghoul dying gurgle"),
    ("monster/fallen_ghoul/death_2", 2.5, "Ghoul dying gurgle"),

    # --- Monster cries: bone archer ---
    ("monster/bone_archer/attack_1", 1.5, "Skeleton bones rattling with a dry hiss"),
    ("monster/bone_archer/attack_2", 1.5, "Skeleton bones rattling with a dry hiss"),
    ("monster/bone_archer/hurt_1", 1, "Skeleton bones clattering from a hit"),
    ("monster/bone_archer/hurt_2", 1, "Skeleton bones clattering from a hit"),
    ("monster/bone_archer/death_1", 2.5, "Skeleton collapsing into a pile of bones"),
    ("monster/bone_archer/death_2", 2.5, "Skeleton collapsing into a pile of bones"),

    # --- Monster cries: plague rat ---
    ("monster/plague_rat/attack_1", 1.5, "Giant rat hissing and squeaking aggressively"),
    ("monster/plague_rat/attack_2", 1.5, "Giant rat hissing and squeaking aggressively"),
    ("monster/plague_rat/hurt_1", 1, "Rat squealing in pain"),
    ("monster/plague_rat/hurt_2", 1, "Rat squealing in pain"),
    ("monster/plague_rat/death_1", 2.5, "Rat dying squeak"),
    ("monster/plague_rat/death_2", 2.5, "Rat dying squeak"),

    # --- Monster cries: rotwood wolf ---
    ("monster/rotwood_wolf/attack_1", 1.5, "Wolf snarling and growling aggressively"),
    ("monster/rotwood_wolf/attack_2", 1.5, "Wolf snarling and growling aggressively"),
    ("monster/rotwood_wolf/hurt_1", 1, "Wolf yelping in pain"),
    ("monster/rotwood_wolf/hurt_2", 1, "Wolf yelping in pain"),
    ("monster/rotwood_wolf/death_1", 2.5, "Wolf dying whimper"),
    ("monster/rotwood_wolf/death_2", 2.5, "Wolf dying whimper"),

    # --- Monster cries: fungal shambler ---
    ("monster/fungal_shambler/attack_1", 1.5, "Wet squelching fungus creature groan"),
    ("monster/fungal_shambler/attack_2", 1.5, "Wet squelching fungus creature groan"),
    ("monster/fungal_shambler/hurt_1", 1, "Squishy wet creature gurgling in pain"),
    ("monster/fungal_shambler/hurt_2", 1, "Squishy wet creature gurgling in pain"),
    ("monster/fungal_shambler/death_1", 2.5, "Fungus creature collapsing with a wet squelch and a puff of spores"),
    ("monster/fungal_shambler/death_2", 2.5, "Fungus creature collapsing with a wet squelch and a puff of spores"),

    # --- Monster cries: drowned thrall ---
    ("monster/drowned_thrall/attack_1", 1.5, "Drowned zombie gurgling moan with water bubbling"),
    ("monster/drowned_thrall/attack_2", 1.5, "Drowned zombie gurgling moan with water bubbling"),
    ("monster/drowned_thrall/hurt_1", 1, "Drowned zombie gurgling grunt"),
    ("monster/drowned_thrall/hurt_2", 1, "Drowned zombie gurgling grunt"),
    ("monster/drowned_thrall/death_1", 2.5, "Drowned zombie collapsing with a watery splash and gurgle"),
    ("monster/drowned_thrall/death_2", 2.5, "Drowned zombie collapsing with a watery splash and gurgle"),

    # --- Monster cries: drowned harpooner ---
    ("monster/drowned_harpooner/attack_1", 1.5, "Drowned sailor zombie gurgling roar"),
    ("monster/drowned_harpooner/attack_2", 1.5, "Drowned sailor zombie gurgling roar"),
    ("monster/drowned_harpooner/hurt_1", 1, "Waterlogged zombie grunt of pain"),
    ("monster/drowned_harpooner/hurt_2", 1, "Waterlogged zombie grunt of pain"),
    ("monster/drowned_harpooner/death_1", 2.5, "Drowned zombie falling with a splash and a last gurgle"),
    ("monster/drowned_harpooner/death_2", 2.5, "Drowned zombie falling with a splash and a last gurgle"),

    # --- Monster cries: skeleton guard ---
    ("monster/skeleton_guard/attack_1", 1.5, "Armored skeleton rattle, bones and metal clanking"),
    ("monster/skeleton_guard/attack_2", 1.5, "Armored skeleton rattle, bones and metal clanking"),
    ("monster/skeleton_guard/hurt_1", 1, "Skeleton bones cracking and armor clanking"),
    ("monster/skeleton_guard/hurt_2", 1, "Skeleton bones cracking and armor clanking"),
    ("monster/skeleton_guard/death_1", 2.5, "Armored skeleton collapsing, bones and armor clattering"),
    ("monster/skeleton_guard/death_2", 2.5, "Armored skeleton collapsing, bones and armor clattering"),

    # --- Monster cries: blighted brute ---
    ("monster/blighted_brute/attack_1", 1.5, "Huge brute roaring, deep guttural"),
    ("monster/blighted_brute/attack_2", 1.5, "Huge brute roaring, deep guttural"),
    ("monster/blighted_brute/hurt_1", 1, "Big brute grunting in pain"),
    ("monster/blighted_brute/hurt_2", 1, "Big brute grunting in pain"),
    ("monster/blighted_brute/death_1", 2.5, "Huge brute dying groan and a heavy fall"),
    ("monster/blighted_brute/death_2", 2.5, "Huge brute dying groan and a heavy fall"),

    # --- Monster cries: ash monk ---
    ("monster/ash_monk/attack_1", 1.5, "Raspy hoarse grunt of effort, dry and dusty"),
    ("monster/ash_monk/attack_2", 1.5, "Raspy hoarse grunt of effort, dry and dusty"),
    ("monster/ash_monk/hurt_1", 1, "Raspy hoarse grunt of pain"),
    ("monster/ash_monk/hurt_2", 1, "Raspy hoarse grunt of pain"),
    ("monster/ash_monk/death_1", 2.5, "Raspy dying gasp fading into dust"),
    ("monster/ash_monk/death_2", 2.5, "Raspy dying gasp fading into dust"),

    # --- Monster cries: flame zealot ---
    ("monster/flame_zealot/attack_1", 1.5, "Fanatic war cry with roaring flames"),
    ("monster/flame_zealot/attack_2", 1.5, "Fanatic war cry with roaring flames"),
    ("monster/flame_zealot/hurt_1", 1, "Pained grunt with sizzling fire"),
    ("monster/flame_zealot/hurt_2", 1, "Pained grunt with sizzling fire"),
    ("monster/flame_zealot/death_1", 2.5, "Dying scream fading under crackling fire"),
    ("monster/flame_zealot/death_2", 2.5, "Dying scream fading under crackling fire"),

    # --- Monster cries: grave hound ---
    ("monster/grave_hound/attack_1", 1.5, "Demonic hound snarling and barking"),
    ("monster/grave_hound/attack_2", 1.5, "Demonic hound snarling and barking"),
    ("monster/grave_hound/hurt_1", 1, "Hound yelping in pain"),
    ("monster/grave_hound/hurt_2", 1, "Hound yelping in pain"),
    ("monster/grave_hound/death_1", 2.5, "Hound dying whine"),
    ("monster/grave_hound/death_2", 2.5, "Hound dying whine"),

    # --- Monster cries: corpse hulk ---
    ("monster/corpse_hulk/attack_1", 1.5, "Massive undead hulk bellowing, deep wet roar"),
    ("monster/corpse_hulk/attack_2", 1.5, "Massive undead hulk bellowing, deep wet roar"),
    ("monster/corpse_hulk/hurt_1", 1, "Deep wet groan of pain"),
    ("monster/corpse_hulk/hurt_2", 1, "Deep wet groan of pain"),
    ("monster/corpse_hulk/death_1", 2.5, "Huge corpse collapsing with a wet heavy thud"),
    ("monster/corpse_hulk/death_2", 2.5, "Huge corpse collapsing with a wet heavy thud"),

    # --- Monster cries: the bonelord ---
    ("monster/the_bonelord/attack_1", 1.5, "Ancient skeleton lord, deep echoing bone rattle and hiss"),
    ("monster/the_bonelord/attack_2", 1.5, "Ancient skeleton lord, deep echoing bone rattle and hiss"),
    ("monster/the_bonelord/hurt_1", 1, "Bones cracking with an echoing groan"),
    ("monster/the_bonelord/hurt_2", 1, "Bones cracking with an echoing groan"),
    ("monster/the_bonelord/death_1", 2.5, "Huge skeleton crumbling to dust, bones clattering"),
    ("monster/the_bonelord/death_2", 2.5, "Huge skeleton crumbling to dust, bones clattering"),

    # --- Monster cries: gravewarden ---
    ("monster/gravewarden/attack_1", 1.5, "Armored undead knight, heavy metal clank and a deep growl"),
    ("monster/gravewarden/attack_2", 1.5, "Armored undead knight, heavy metal clank and a deep growl"),
    ("monster/gravewarden/hurt_1", 1, "Armored undead grunt with a metal clank"),
    ("monster/gravewarden/hurt_2", 1, "Armored undead grunt with a metal clank"),
    ("monster/gravewarden/death_1", 2.5, "Armored knight falling, heavy plate armor crash"),
    ("monster/gravewarden/death_2", 2.5, "Armored knight falling, heavy plate armor crash"),

    # --- Monster cries: rotmother ---
    ("monster/rotmother/attack_1", 1.5, "Bloated monster wet gurgling hiss"),
    ("monster/rotmother/attack_2", 1.5, "Bloated monster wet gurgling hiss"),
    ("monster/rotmother/hurt_1", 1, "Wet squelching shriek"),
    ("monster/rotmother/hurt_2", 1, "Wet squelching shriek"),
    ("monster/rotmother/death_1", 2.5, "Huge bloated creature bursting, wet splatter and gurgle"),
    ("monster/rotmother/death_2", 2.5, "Huge bloated creature bursting, wet splatter and gurgle"),

    # --- Monster cries: tide witch ---
    ("monster/tide_witch/attack_1", 1.5, "Witch hissing over crashing water, eerie"),
    ("monster/tide_witch/attack_2", 1.5, "Witch hissing over crashing water, eerie"),
    ("monster/tide_witch/hurt_1", 1, "Witch shriek with a water splash"),
    ("monster/tide_witch/hurt_2", 1, "Witch shriek with a water splash"),
    ("monster/tide_witch/death_1", 2.5, "Witch dying wail fading into ocean waves"),
    ("monster/tide_witch/death_2", 2.5, "Witch dying wail fading into ocean waves"),

    # --- Monster cries: rat king ---
    ("monster/rat_king/attack_1", 1.5, "Swarm of rats squeaking and chittering"),
    ("monster/rat_king/attack_2", 1.5, "Swarm of rats squeaking and chittering"),
    ("monster/rat_king/hurt_1", 1, "Rat swarm squealing angrily"),
    ("monster/rat_king/hurt_2", 1, "Rat swarm squealing angrily"),
    ("monster/rat_king/death_1", 2.5, "Rat swarm scattering with dying squeals"),
    ("monster/rat_king/death_2", 2.5, "Rat swarm scattering with dying squeals"),

    # --- Monster cries: grimfang ---
    ("monster/grimfang/attack_1", 1.5, "Huge wolf aggressive snarl and bark"),
    ("monster/grimfang/attack_2", 1.5, "Huge wolf aggressive snarl and bark"),
    ("monster/grimfang/hurt_1", 1, "Big wolf yelp and growl"),
    ("monster/grimfang/hurt_2", 1, "Big wolf yelp and growl"),
    ("monster/grimfang/death_1", 2.5, "Huge wolf dying whine and last growl"),
    ("monster/grimfang/death_2", 2.5, "Huge wolf dying whine and last growl"),

    # --- Monster cries: old gullet ---
    ("monster/old_gullet/attack_1", 1.5, "Huge monster deep wet belch and gurgle"),
    ("monster/old_gullet/attack_2", 1.5, "Huge monster deep wet belch and gurgle"),
    ("monster/old_gullet/hurt_1", 1, "Deep bubbling groan with water gurgling"),
    ("monster/old_gullet/hurt_2", 1, "Deep bubbling groan with water gurgling"),
    ("monster/old_gullet/death_1", 2.5, "Huge creature collapsing into water, massive splash and gurgle"),
    ("monster/old_gullet/death_2", 2.5, "Huge creature collapsing into water, massive splash and gurgle"),

    # --- Monster cries: burning abbot ---
    ("monster/burning_abbot/attack_1", 1.5, "Roaring fire with an angry deep shout"),
    ("monster/burning_abbot/attack_2", 1.5, "Roaring fire with an angry deep shout"),
    ("monster/burning_abbot/hurt_1", 1, "Fire whoosh and a pained grunt"),
    ("monster/burning_abbot/hurt_2", 1, "Fire whoosh and a pained grunt"),
    ("monster/burning_abbot/death_1", 2.5, "Fire dying out with a long sizzle and a groan"),
    ("monster/burning_abbot/death_2", 2.5, "Fire dying out with a long sizzle and a groan"),

    # --- Monster cries: bone mother ---
    ("monster/bone_mother/attack_1", 1.5, "Creepy old witch cackle with rattling bones"),
    ("monster/bone_mother/attack_2", 1.5, "Creepy old witch cackle with rattling bones"),
    ("monster/bone_mother/hurt_1", 1, "Old witch shrieking in pain"),
    ("monster/bone_mother/hurt_2", 1, "Old witch shrieking in pain"),
    ("monster/bone_mother/death_1", 2.5, "Witch scream and bones crumbling"),
    ("monster/bone_mother/death_2", 2.5, "Witch scream and bones crumbling"),

    # --- Monster cries: pale regent ---
    ("monster/pale_regent/attack_1", 1.5, "Icy wind howl with a cold ghostly hiss"),
    ("monster/pale_regent/attack_2", 1.5, "Icy wind howl with a cold ghostly hiss"),
    ("monster/pale_regent/hurt_1", 1, "Ghostly cold shriek with ice cracking"),
    ("monster/pale_regent/hurt_2", 1, "Ghostly cold shriek with ice cracking"),
    ("monster/pale_regent/death_1", 2.5, "Ghost fading wail and ice shattering"),
    ("monster/pale_regent/death_2", 2.5, "Ghost fading wail and ice shattering"),

    # --- Grimfang's boss lines (howls, not words) ---
    ("voice/boss/grimfang/intro_1", 5, "A single huge wolf giving a long chilling howl at night, reverb"),
    ("voice/boss/grimfang/intro_2", 3, "Huge wolf deep rising snarl, menacing"),
    ("voice/boss/grimfang/phase_1", 5, "Wolf howling to call its pack, several wolves answering in the distance"),
    ("voice/boss/grimfang/phase_2", 3, "Furious wolf barking and snapping its jaws"),
    ("voice/boss/grimfang/death_1", 3, "Wounded wolf whining"),
    ("voice/boss/grimfang/death_2", 3, "Huge wolf's last rattling growl fading out"),

    # --- Old Gullet's last line (a sigh, not words) ---
    ("voice/boss/old_gullet/death_2", 4, "Huge bloated sea monster's long, deep gurgling sigh with water bubbling"),
]

# Music and ambience are made into seamless loops; everything else is trimmed.
loops = ("ambience/camp", "music/boss", "music/camp", "music/fight", "music/throne", "music/title")
stings = "stinger/"

# Added to every prompt
sfx_style = ", sound effect, isolated, close mic, dry, clean, high quality"
music_style = ", instrumental, high quality, stereo, mastered"
sfx_negative = "music, melody, speech, talking, words, low quality, distorted, noise, hiss, clipping"
music_negative = "vocals, lyrics, singing words, low quality, distorted, noise, clipping, abrupt ending"

# Configurable parameters
steps = 100            # more = slower, a bit cleaner
skip_existing = True   # only make files that are missing: delete a bad one and run again
use_fp16 = True        # set False if sounds come out silent (slower, uses more GPU memory)

if not torch.cuda.is_available():
    raise SystemExit(
        f"\nNo graphics card found (PyTorch {torch.__version__}, CUDA {torch.version.cuda}).\n"
        "This would run on the CPU, which is far too slow, so it's stopping.\n"
        "If CUDA above says None, PyTorch was installed without GPU support; otherwise\n"
        "update the NVIDIA driver (nvidia.com/drivers) and restart the PC."
    )
gpu = torch.cuda.get_device_properties(0)
print(f"Using GPU: {gpu.name}, {gpu.total_memory / 1e9:.1f} GB")
device = "cuda"

# Load pipeline
pipe = StableAudioPipeline.from_pretrained(
    "stabilityai/stable-audio-open-1.0",
    torch_dtype=torch.float16 if use_fp16 else torch.float32
)
pipe.to(device)
sample_rate = pipe.vae.sampling_rate

# .ogg keeps the game small; falls back to .wav (the game reads both)
can_ogg = "OGG" in sf.available_formats()


def frames_in(path):
    try:
        return sf.info(path).frames
    except Exception:
        return 0


def already_made(base):
    """A file counts as made only if it has sound in it (an empty one is remade)."""
    return any(frames_in(base + e) > 0 for e in (".ogg", ".wav"))


def save(base, audio):
    """Write base.ogg in small pieces and check it; fall back to base.wav if the .ogg is empty."""
    os.makedirs(os.path.dirname(base), exist_ok=True)
    if can_ogg:
        path = base + ".ogg"
        with sf.SoundFile(path, "w", sample_rate, audio.shape[1], format="OGG", subtype="VORBIS") as f:
            for start in range(0, len(audio), 16384):
                f.write(audio[start:start + 16384])
        if frames_in(path) >= len(audio) * 0.98:
            return path
        print(f"  The .ogg came out empty on this PC, saving a .wav instead")
        os.remove(path)
    path = base + ".wav"
    sf.write(path, audio, sample_rate, subtype="PCM_16")
    if frames_in(base + ".ogg") == 0 and os.path.exists(base + ".ogg"):
        os.remove(base + ".ogg")  # an old empty .ogg would hide the .wav
    return path


def trim(x):
    """Cut the silence before and after the sound and fade out the end."""
    level = np.abs(x).max(axis=1)
    peak = level.max()
    if peak <= 0:
        return x
    loud = np.where(level > peak * 10 ** (-36 / 20))[0]
    tail = np.where(level > peak * 10 ** (-50 / 20))[0]
    x = x[max(0, loud[0] - int(0.004 * sample_rate)): tail[-1] + int(0.06 * sample_rate)].copy()
    f = min(len(x), int(0.06 * sample_rate))
    x[-f:] *= np.linspace(1, 0, f)[:, None] ** 2
    f = min(len(x), int(0.003 * sample_rate))
    x[:f] *= np.linspace(0, 1, f)[:, None]
    return x


def make_loop(x, xfade=2.5):
    """Drop the last second (it often fades out), then blend the end into the start."""
    x = x[: len(x) - sample_rate]
    n = int(sample_rate * xfade)
    t = np.linspace(0, np.pi / 2, n)[:, None]
    out = x[: len(x) - n].copy()
    out[:n] = x[:n] * np.sin(t) + x[len(x) - n:] * np.cos(t)
    return out


for i, (name, seconds, prompt) in enumerate(prompts, 1):
    base = os.path.join(output_dir, *name.split("/"))
    if skip_existing and already_made(base):
        continue
    is_loop = name.startswith(loops)
    is_music = is_loop or name.startswith(stings)
    print(f"\nGenerating [{i}/{len(prompts)}] {name}: {prompt}")

    # Generate audio (a little longer than needed for effects; trimmed below)
    started = time.time()
    audio_tensor = pipe(
        prompt + (music_style if is_music else sfx_style),
        negative_prompt=music_negative if is_music else sfx_negative,
        num_inference_steps=steps,
        audio_end_in_s=min(47.0, seconds if is_music else seconds + 0.75),
        generator=torch.Generator(device).manual_seed(random.randrange(2**31)),
    ).audios[0]

    # Convert to CPU/NumPy, shape (samples, channels)
    audio_np = np.squeeze(audio_tensor.detach().float().cpu().numpy())
    if audio_np.ndim == 1:
        audio_np = audio_np[:, None]
    elif audio_np.ndim == 2:
        if audio_np.shape[0] < audio_np.shape[1]:  # (channels, samples) -> (samples, channels)
            audio_np = audio_np.T
    else:
        raise ValueError(f"Unexpected audio shape: {audio_np.shape}")
    audio_np = np.ascontiguousarray(audio_np)
    print(f"  made {len(audio_np) / sample_rate:.1f}s in {time.time() - started:.0f}s on the GPU, {audio_np.shape[1]} channel(s), peak {np.nanmax(np.abs(audio_np)):.3f}")
    if not np.isfinite(audio_np).all():
        print("  !! The model returned broken audio (NaN). Set use_fp16 = False at the top and run again.")
        continue
    if np.abs(audio_np).max() < 1e-4:
        print("  !! The model returned silence. Skipping; run again to retry.")
        continue

    # Loop or trim
    if is_loop:
        audio_np = make_loop(audio_np)
    else:
        audio_np = trim(audio_np)
        if is_music:  # stings: fade the very end
            f = min(len(audio_np), int(0.3 * sample_rate))
            audio_np[-f:] *= np.linspace(1, 0, f)[:, None]

    # Normalize: peaks at -1 dB
    max_amp = np.max(np.abs(audio_np))
    if max_amp > 0:
        audio_np = 0.89 * audio_np / max_amp
    audio_np = audio_np.astype(np.float32)

    if len(audio_np) < sample_rate * 0.05:
        print("  !! Nothing left after trimming. Skipping; run again to retry.")
        continue
    audio_np = np.ascontiguousarray(audio_np, dtype=np.float32)

    # Write it where the game looks for it
    filepath = save(base, audio_np)
    print(f"Saved: {filepath} ({frames_in(filepath) / sample_rate:.2f}s)")

print("\n✅ All Grimfall sounds generated!")
