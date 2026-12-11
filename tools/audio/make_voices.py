# Grimfall voice lines with Qwen3-TTS (free, local).
# Run from C:\Users\EZ\voicelines:   venv\Scripts\python make_voices.py
#
# One line = one audio file: (file name in the game, voice, words, how it's said)
# Files go straight into Grimfall's audio folder, named the way the game looks
# for them (voice/reaver/attack_1.ogg is the Reaver's first attack line).
# It skips files that already exist: delete a bad one and run it again.
import os
import random
import sys
import re
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "models"))  # where the installer put the models

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

# Output folder: Grimfall's audio folder
output_dir = r"C:\Users\EZ\Desktop\MealzOnWheelz\Grimfall\packages\client\src\audio"

# "design": each line is made from the voice's description plus how it's said.
#           Best acting; a character can sound slightly different line to line.
# "clone":  each voice is designed once, then every line is cloned from it.
#           Same voice every line; the acting comes only from the words.
MODE = "design"

# Only make these voices (e.g. ["reaver", "narrator"]); empty = all.
# Or name them when you run it:  venv\Scripts\python make_voices.py reaver narrator
ONLY = []

skip_existing = True
use_fp32 = False

# Who each voice is
voices = {
    "reaver": "The Reaver: a hulking barbarian, male, 40s. Deep, gravelly, few words; violence is his language. Think a war-chief who has buried every friend.",
    "huntress": "The Huntress: a lithe archer, female, late 20s. Calm, dry, precise; a hunter who never wastes a breath or an arrow.",
    "pyromancer": "The Pyromancer: a fire sorceress, female, 30s. Intense, proud, a little too fond of burning things; a smile you can hear.",
    "gravecaller": "The Gravecaller: a gaunt necromancer, male, ageless. Soft, hollow, unhurried; speaks to the dead more than the living. Never shouts.",
    "templar": "The Templar: a holy warrior, male, 40s. Steady, solemn, battle-weary faith; prayers under his breath, steel in his voice.",
    "shadowblade": "The Shadowblade: an assassin, female, early 30s. Low, quick, amused; a whisper from behind you. Cool even when hurt.",
    "the_bonelord": "An ancient skeletal lord. Dry, rattling, echoing, slow; bones grinding in every word.",
    "rotmother": "A bloated fungal matriarch. Wet, cooing, motherly and revolting; a lullaby gone rotten.",
    "tide_witch": "A drowned sea witch. Hissing, layered, like a voice underwater; storms in her breath.",
    "rat_king": "A swollen king of rats. Chittering, greedy, fast; squeaks and giggles between words.",
    "old_gullet": "A huge drowned glutton. Deep, slow, bubbling, burping; every word a wet gulp.",
    "gravewarden": "A cold undead warden. Iron and frost, formal, a jailer reading a sentence.",
    "burning_abbot": "A fanatic abbot wreathed in fire. Booming sermon, mad with zeal; crackling flames.",
    "bone_mother": "A crone of bone and sinew. Cackling, crooning, spiteful; brittle and wet at once.",
    "pale_regent": "The undead regent of the throne road. Regal, icy, contemptuous; a whisper that fills a hall.",
    "herald": "The Herald of the throne: an old, grand voice announcing who sits on the throne; ceremonial, ominous. (One actor for all throne lines.)",
    "merchant": "The merchant: a stout, cheerful trader, male, 50s, too happy given where he is. Warm, quick, always selling.",
    "gambler": "The gambler: a hulking hooded troll of a man, 50s. Deep, gruff, raspy and gravelly, with a sly, wheezing chuckle; slow, greedy and amused by risk.",
    "seer": "The Seer: a blind old woman, ancient, calm, knowing. Speaks slowly, as if seeing far away.",
    "narrator": "The narrator: a deep, weathered voice, the storyteller of Grimfall. Slow, grave, a little sorrowful. Like a tale told by a dying fire.",
}

# (file name in the game, voice, words, how it's said)
lines = [
    # --- reaver ---
    ("voice/reaver/attack_1", "reaver", "Hah!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/reaver/attack_2", "reaver", "Break!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/reaver/attack_3", "reaver", "Down you go!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/reaver/attack_4", "reaver", "Bleed!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/reaver/attack_5", "reaver", "Again!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/reaver/attack_6", "reaver", "Hrraagh!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/reaver/hurt_1", "reaver", "Hngh!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/reaver/hurt_2", "reaver", "Is that all?", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/reaver/hurt_3", "reaver", "Ugh!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/reaver/hurt_4", "reaver", "Rrgh, still standing.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/reaver/hurt_5", "reaver", "Hah, a scratch.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/reaver/low_life_1", "reaver", "Not... yet.", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/reaver/low_life_2", "reaver", "I have bled worse.", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/reaver/low_life_3", "reaver", "Hold, damn you. Hold!", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/reaver/death_1", "reaver", "No... not... here...", "dying, weak and gasping, the voice fading out"),
    ("voice/reaver/death_2", "reaver", "Rraagh... ugh...", "dying, weak and gasping, the voice fading out"),
    ("voice/reaver/death_3", "reaver", "Tell them... I fought.", "dying, weak and gasping, the voice fading out"),
    ("voice/reaver/victory_1", "reaver", "Next.", "just won a fight, satisfied, catching breath"),
    ("voice/reaver/victory_2", "reaver", "Weak.", "just won a fight, satisfied, catching breath"),
    ("voice/reaver/victory_3", "reaver", "That was nothing.", "just won a fight, satisfied, catching breath"),
    ("voice/reaver/victory_4", "reaver", "Who else?", "just won a fight, satisfied, catching breath"),
    ("voice/reaver/level_up_1", "reaver", "Stronger.", "feeling stronger, proud and energized"),
    ("voice/reaver/level_up_2", "reaver", "I feel it in the blood.", "feeling stronger, proud and energized"),
    ("voice/reaver/level_up_3", "reaver", "More!", "feeling stronger, proud and energized"),
    ("voice/reaver/crowned_1", "reaver", "The throne is mine. Let them come.", "just crowned king, triumphant and grand"),
    ("voice/reaver/crowned_2", "reaver", "Kneel. All of you.", "just crowned king, triumphant and grand"),
    ("voice/reaver/run_start_1", "reaver", "The moors stink of death. Good.", "setting out on a dangerous journey, determined and steady"),
    ("voice/reaver/run_start_2", "reaver", "Let us begin the slaughter.", "setting out on a dangerous journey, determined and steady"),
    ("voice/reaver/run_start_3", "reaver", "Three stones. Enough.", "setting out on a dangerous journey, determined and steady"),

    # --- huntress ---
    ("voice/huntress/attack_1", "huntress", "Loose.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/huntress/attack_2", "huntress", "Got you.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/huntress/attack_3", "huntress", "Steady.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/huntress/attack_4", "huntress", "There.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/huntress/attack_5", "huntress", "Hold still.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/huntress/hurt_1", "huntress", "Ah!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/huntress/hurt_2", "huntress", "Tch.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/huntress/hurt_3", "huntress", "Hnn!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/huntress/hurt_4", "huntress", "Too close.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/huntress/hurt_5", "huntress", "Careful, now.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/huntress/low_life_1", "huntress", "Keep your distance...", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/huntress/low_life_2", "huntress", "One more shot. Just one.", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/huntress/low_life_3", "huntress", "Breathe. Aim.", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/huntress/death_1", "huntress", "The hunt... is over...", "dying, weak and gasping, the voice fading out"),
    ("voice/huntress/death_2", "huntress", "Ah... missed...", "dying, weak and gasping, the voice fading out"),
    ("voice/huntress/death_3", "huntress", "No...", "dying, weak and gasping, the voice fading out"),
    ("voice/huntress/victory_1", "huntress", "Clean kill.", "just won a fight, satisfied, catching breath"),
    ("voice/huntress/victory_2", "huntress", "Easy prey.", "just won a fight, satisfied, catching breath"),
    ("voice/huntress/victory_3", "huntress", "Moving on.", "just won a fight, satisfied, catching breath"),
    ("voice/huntress/victory_4", "huntress", "Not even close.", "just won a fight, satisfied, catching breath"),
    ("voice/huntress/level_up_1", "huntress", "Sharper.", "feeling stronger, proud and energized"),
    ("voice/huntress/level_up_2", "huntress", "My aim grows truer.", "feeling stronger, proud and energized"),
    ("voice/huntress/level_up_3", "huntress", "Good.", "feeling stronger, proud and energized"),
    ("voice/huntress/crowned_1", "huntress", "A crown for the hunter. Let them stalk me now.", "just crowned king, triumphant and grand"),
    ("voice/huntress/crowned_2", "huntress", "I have taken bigger game.", "just crowned king, triumphant and grand"),
    ("voice/huntress/run_start_1", "huntress", "Fresh tracks. Let's go.", "setting out on a dangerous journey, determined and steady"),
    ("voice/huntress/run_start_2", "huntress", "Quiet. Something's out there.", "setting out on a dangerous journey, determined and steady"),
    ("voice/huntress/run_start_3", "huntress", "The hunt begins.", "setting out on a dangerous journey, determined and steady"),

    # --- pyromancer ---
    ("voice/pyromancer/attack_1", "pyromancer", "Burn!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/pyromancer/attack_2", "pyromancer", "Ignis!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/pyromancer/attack_3", "pyromancer", "Feel the heat!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/pyromancer/attack_4", "pyromancer", "Ashes!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/pyromancer/attack_5", "pyromancer", "Flame, take them!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/pyromancer/hurt_1", "pyromancer", "Ah!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/pyromancer/hurt_2", "pyromancer", "How dare you!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/pyromancer/hurt_3", "pyromancer", "Hss!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/pyromancer/hurt_4", "pyromancer", "You'll pay for that.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/pyromancer/hurt_5", "pyromancer", "Ngh!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/pyromancer/low_life_1", "pyromancer", "The fire... is fading...", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/pyromancer/low_life_2", "pyromancer", "Not like this!", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/pyromancer/low_life_3", "pyromancer", "Burn brighter. Burn!", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/pyromancer/death_1", "pyromancer", "The flame... goes out...", "dying, weak and gasping, the voice fading out"),
    ("voice/pyromancer/death_2", "pyromancer", "No... no...", "dying, weak and gasping, the voice fading out"),
    ("voice/pyromancer/death_3", "pyromancer", "Ahh... embers...", "dying, weak and gasping, the voice fading out"),
    ("voice/pyromancer/victory_1", "pyromancer", "Only ash remains.", "just won a fight, satisfied, catching breath"),
    ("voice/pyromancer/victory_2", "pyromancer", "Was that warm enough?", "just won a fight, satisfied, catching breath"),
    ("voice/pyromancer/victory_3", "pyromancer", "Crisp.", "just won a fight, satisfied, catching breath"),
    ("voice/pyromancer/victory_4", "pyromancer", "Beautiful.", "just won a fight, satisfied, catching breath"),
    ("voice/pyromancer/level_up_1", "pyromancer", "The fire grows!", "feeling stronger, proud and energized"),
    ("voice/pyromancer/level_up_2", "pyromancer", "Yes... more power.", "feeling stronger, proud and energized"),
    ("voice/pyromancer/level_up_3", "pyromancer", "Hotter. Brighter.", "feeling stronger, proud and energized"),
    ("voice/pyromancer/crowned_1", "pyromancer", "Let the throne burn with my name on it.", "just crowned king, triumphant and grand"),
    ("voice/pyromancer/crowned_2", "pyromancer", "A queen of cinders. Fitting.", "just crowned king, triumphant and grand"),
    ("voice/pyromancer/run_start_1", "pyromancer", "Something here needs burning.", "setting out on a dangerous journey, determined and steady"),
    ("voice/pyromancer/run_start_2", "pyromancer", "Let's light up the dark.", "setting out on a dangerous journey, determined and steady"),
    ("voice/pyromancer/run_start_3", "pyromancer", "My hands are already warm.", "setting out on a dangerous journey, determined and steady"),

    # --- gravecaller ---
    ("voice/gravecaller/attack_1", "gravecaller", "Wither.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/gravecaller/attack_2", "gravecaller", "Rot.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/gravecaller/attack_3", "gravecaller", "Your bones are mine.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/gravecaller/attack_4", "gravecaller", "Decay.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/gravecaller/attack_5", "gravecaller", "Rise... and fall.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/gravecaller/hurt_1", "gravecaller", "Hmm.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/gravecaller/hurt_2", "gravecaller", "Pain is... instructive.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/gravecaller/hurt_3", "gravecaller", "Ah.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/gravecaller/hurt_4", "gravecaller", "Mere flesh.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/gravecaller/hurt_5", "gravecaller", "Tsk.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/gravecaller/low_life_1", "gravecaller", "The grave... calls me too...", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/gravecaller/low_life_2", "gravecaller", "Not yet, old friends. Not yet.", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/gravecaller/low_life_3", "gravecaller", "Death... is patient.", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/gravecaller/death_1", "gravecaller", "At last... the quiet...", "dying, weak and gasping, the voice fading out"),
    ("voice/gravecaller/death_2", "gravecaller", "I go... to my servants...", "dying, weak and gasping, the voice fading out"),
    ("voice/gravecaller/death_3", "gravecaller", "Ahh...", "dying, weak and gasping, the voice fading out"),
    ("voice/gravecaller/victory_1", "gravecaller", "Another for the pit.", "just won a fight, satisfied, catching breath"),
    ("voice/gravecaller/victory_2", "gravecaller", "Rest now.", "just won a fight, satisfied, catching breath"),
    ("voice/gravecaller/victory_3", "gravecaller", "You will serve me yet.", "just won a fight, satisfied, catching breath"),
    ("voice/gravecaller/victory_4", "gravecaller", "Silence.", "just won a fight, satisfied, catching breath"),
    ("voice/gravecaller/level_up_1", "gravecaller", "The veil thins.", "feeling stronger, proud and energized"),
    ("voice/gravecaller/level_up_2", "gravecaller", "I hear them clearer now.", "feeling stronger, proud and energized"),
    ("voice/gravecaller/level_up_3", "gravecaller", "Deeper.", "feeling stronger, proud and energized"),
    ("voice/gravecaller/crowned_1", "gravecaller", "A throne of bones. How appropriate.", "just crowned king, triumphant and grand"),
    ("voice/gravecaller/crowned_2", "gravecaller", "Even kings end in my care.", "just crowned king, triumphant and grand"),
    ("voice/gravecaller/run_start_1", "gravecaller", "So many dead here. So many voices.", "setting out on a dangerous journey, determined and steady"),
    ("voice/gravecaller/run_start_2", "gravecaller", "The grave is open. Let us walk.", "setting out on a dangerous journey, determined and steady"),
    ("voice/gravecaller/run_start_3", "gravecaller", "Come, my patient ones.", "setting out on a dangerous journey, determined and steady"),

    # --- templar ---
    ("voice/templar/attack_1", "templar", "For the Light!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/templar/attack_2", "templar", "Be judged!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/templar/attack_3", "templar", "Repent!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/templar/attack_4", "templar", "Fall!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/templar/attack_5", "templar", "By faith!", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/templar/hurt_1", "templar", "Ugh!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/templar/hurt_2", "templar", "Light, shield me.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/templar/hurt_3", "templar", "Hngh!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/templar/hurt_4", "templar", "I endure.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/templar/hurt_5", "templar", "My faith holds.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/templar/low_life_1", "templar", "Light... do not forsake me...", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/templar/low_life_2", "templar", "I will not yield!", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/templar/low_life_3", "templar", "Grant me strength...", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/templar/death_1", "templar", "Forgive me... I have failed...", "dying, weak and gasping, the voice fading out"),
    ("voice/templar/death_2", "templar", "Into the Light... I go...", "dying, weak and gasping, the voice fading out"),
    ("voice/templar/death_3", "templar", "Ahh...", "dying, weak and gasping, the voice fading out"),
    ("voice/templar/victory_1", "templar", "Judgement is done.", "just won a fight, satisfied, catching breath"),
    ("voice/templar/victory_2", "templar", "Rest in the Light.", "just won a fight, satisfied, catching breath"),
    ("voice/templar/victory_3", "templar", "Another evil purged.", "just won a fight, satisfied, catching breath"),
    ("voice/templar/victory_4", "templar", "Amen.", "just won a fight, satisfied, catching breath"),
    ("voice/templar/level_up_1", "templar", "I am made stronger.", "feeling stronger, proud and energized"),
    ("voice/templar/level_up_2", "templar", "The Light blesses me.", "feeling stronger, proud and energized"),
    ("voice/templar/level_up_3", "templar", "My oath deepens.", "feeling stronger, proud and energized"),
    ("voice/templar/crowned_1", "templar", "I take this throne in His name.", "just crowned king, triumphant and grand"),
    ("voice/templar/crowned_2", "templar", "Let the unworthy try to take it.", "just crowned king, triumphant and grand"),
    ("voice/templar/run_start_1", "templar", "Darkness ahead. I am ready.", "setting out on a dangerous journey, determined and steady"),
    ("voice/templar/run_start_2", "templar", "Light, guide my hand.", "setting out on a dangerous journey, determined and steady"),
    ("voice/templar/run_start_3", "templar", "The road to the throne begins.", "setting out on a dangerous journey, determined and steady"),

    # --- shadowblade ---
    ("voice/shadowblade/attack_1", "shadowblade", "Too slow.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/shadowblade/attack_2", "shadowblade", "Here.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/shadowblade/attack_3", "shadowblade", "Behind you.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/shadowblade/attack_4", "shadowblade", "Snick.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/shadowblade/attack_5", "shadowblade", "Sleep.", "shouting a short battle cry mid-swing, forceful and aggressive"),
    ("voice/shadowblade/hurt_1", "shadowblade", "Ah!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/shadowblade/hurt_2", "shadowblade", "Lucky.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/shadowblade/hurt_3", "shadowblade", "Tch!", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/shadowblade/hurt_4", "shadowblade", "Hmph.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/shadowblade/hurt_5", "shadowblade", "Sloppy of me.", "just got hit, a sharp pained grunt or remark, short"),
    ("voice/shadowblade/low_life_1", "shadowblade", "Getting... interesting...", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/shadowblade/low_life_2", "shadowblade", "Into the shadows. Now.", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/shadowblade/low_life_3", "shadowblade", "Don't... slip...", "badly wounded, breathless and strained, desperate but defiant"),
    ("voice/shadowblade/death_1", "shadowblade", "Heh... caught me...", "dying, weak and gasping, the voice fading out"),
    ("voice/shadowblade/death_2", "shadowblade", "The shadows... close...", "dying, weak and gasping, the voice fading out"),
    ("voice/shadowblade/death_3", "shadowblade", "Ah...", "dying, weak and gasping, the voice fading out"),
    ("voice/shadowblade/victory_1", "shadowblade", "Never saw it coming.", "just won a fight, satisfied, catching breath"),
    ("voice/shadowblade/victory_2", "shadowblade", "Messy.", "just won a fight, satisfied, catching breath"),
    ("voice/shadowblade/victory_3", "shadowblade", "Next contract.", "just won a fight, satisfied, catching breath"),
    ("voice/shadowblade/victory_4", "shadowblade", "Quiet again.", "just won a fight, satisfied, catching breath"),
    ("voice/shadowblade/level_up_1", "shadowblade", "Quicker.", "feeling stronger, proud and energized"),
    ("voice/shadowblade/level_up_2", "shadowblade", "Sharper edges.", "feeling stronger, proud and energized"),
    ("voice/shadowblade/level_up_3", "shadowblade", "Nice.", "feeling stronger, proud and energized"),
    ("voice/shadowblade/crowned_1", "shadowblade", "A crown? I usually just take the purse.", "just crowned king, triumphant and grand"),
    ("voice/shadowblade/crowned_2", "shadowblade", "Let them come for me. In the dark.", "just crowned king, triumphant and grand"),
    ("voice/shadowblade/run_start_1", "shadowblade", "Let's get this done. Quietly.", "setting out on a dangerous journey, determined and steady"),
    ("voice/shadowblade/run_start_2", "shadowblade", "Plenty of shadows here.", "setting out on a dangerous journey, determined and steady"),
    ("voice/shadowblade/run_start_3", "shadowblade", "Time to work.", "setting out on a dangerous journey, determined and steady"),

    # --- the_bonelord ---
    ("voice/boss/the_bonelord/intro_1", "the_bonelord", "Your bones will join my court.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/the_bonelord/intro_2", "the_bonelord", "Kneel before the Bonelord.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/the_bonelord/phase_1", "the_bonelord", "Rise, my guards! Rise!", "furious and commanding, raising the voice"),
    ("voice/boss/the_bonelord/phase_2", "the_bonelord", "Bones... to me!", "furious and commanding, raising the voice"),
    ("voice/boss/the_bonelord/death_1", "the_bonelord", "My court... crumbles...", "dying, agonized, the voice breaking and fading"),
    ("voice/boss/the_bonelord/death_2", "the_bonelord", "Dust... again...", "dying, agonized, the voice breaking and fading"),

    # --- rotmother ---
    ("voice/boss/rotmother/intro_1", "rotmother", "Come to Mother, little one.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/rotmother/intro_2", "rotmother", "Such sweet, soft flesh...", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/rotmother/phase_1", "rotmother", "My children! Feed!", "furious and commanding, raising the voice"),
    ("voice/boss/rotmother/phase_2", "rotmother", "Mother is hungry!", "furious and commanding, raising the voice"),
    ("voice/boss/rotmother/death_1", "rotmother", "My... children...", "dying, agonized, the voice breaking and fading"),
    ("voice/boss/rotmother/death_2", "rotmother", "Mother... rots...", "dying, agonized, the voice breaking and fading"),

    # --- tide_witch ---
    ("voice/boss/tide_witch/intro_1", "tide_witch", "The tide takes all.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/tide_witch/intro_2", "tide_witch", "Drown with the rest of them.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/tide_witch/phase_1", "tide_witch", "Rise from the deep, my drowned!", "furious and commanding, raising the voice"),
    ("voice/boss/tide_witch/phase_2", "tide_witch", "The storm answers me!", "furious and commanding, raising the voice"),
    ("voice/boss/tide_witch/death_1", "tide_witch", "The tide... recedes...", "dying, agonized, the voice breaking and fading"),
    ("voice/boss/tide_witch/death_2", "tide_witch", "Back... to the deep...", "dying, agonized, the voice breaking and fading"),

    # --- rat_king ---
    ("voice/boss/rat_king/intro_1", "rat_king", "Mine! All mine! Hehehe!", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/rat_king/intro_2", "rat_king", "The swarm is hungry, morsel.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/rat_king/phase_1", "rat_king", "More teeth! More!", "furious and commanding, raising the voice"),
    ("voice/boss/rat_king/phase_2", "rat_king", "Frenzy, my lovelies, frenzy!", "furious and commanding, raising the voice"),
    ("voice/boss/rat_king/death_1", "rat_king", "No... my crown... my rats...", "dying, agonized, the voice breaking and fading"),
    ("voice/boss/rat_king/death_2", "rat_king", "Squeee... eee...", "dying, agonized, the voice breaking and fading"),

    # --- old_gullet ---
    ("voice/boss/old_gullet/intro_1", "old_gullet", "Hungry... always... hungry...", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/old_gullet/intro_2", "old_gullet", "Old Gullet... eats... you...", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/old_gullet/phase_1", "old_gullet", "Rise... drowned ones...", "furious and commanding, raising the voice; a huge brine-spewing retch"),
    ("voice/boss/old_gullet/phase_2", "old_gullet", "More... more... MORE!", "furious and commanding, raising the voice"),
    ("voice/boss/old_gullet/death_1", "old_gullet", "Full... at last...", "dying, agonized, the voice breaking and fading"),

    # --- gravewarden ---
    ("voice/boss/gravewarden/intro_1", "gravewarden", "None leave the catacombs.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/gravewarden/intro_2", "gravewarden", "You are trespassing in the house of the dead.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/gravewarden/phase_1", "gravewarden", "Guards! To your warden!", "furious and commanding, raising the voice"),
    ("voice/boss/gravewarden/phase_2", "gravewarden", "The sentence is death.", "furious and commanding, raising the voice"),
    ("voice/boss/gravewarden/death_1", "gravewarden", "The gates... open...", "dying, agonized, the voice breaking and fading"),
    ("voice/boss/gravewarden/death_2", "gravewarden", "My watch... ends...", "dying, agonized, the voice breaking and fading"),

    # --- burning_abbot ---
    ("voice/boss/burning_abbot/intro_1", "burning_abbot", "Kneel and be purified!", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/burning_abbot/intro_2", "burning_abbot", "The fire will cleanse your sins!", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/burning_abbot/phase_1", "burning_abbot", "Brothers! Bring the flame!", "furious and commanding, raising the voice"),
    ("voice/boss/burning_abbot/phase_2", "burning_abbot", "Ash, shield your servant!", "furious and commanding, raising the voice"),
    ("voice/boss/burning_abbot/death_1", "burning_abbot", "The flame... abandons me...", "dying, agonized, the voice breaking and fading"),
    ("voice/boss/burning_abbot/death_2", "burning_abbot", "Ashes... to ashes...", "dying, agonized, the voice breaking and fading"),

    # --- bone_mother ---
    ("voice/boss/bone_mother/intro_1", "bone_mother", "Another little bone for my necklace.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/bone_mother/intro_2", "bone_mother", "Mother knows what lies beneath your skin.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/bone_mother/phase_1", "bone_mother", "Come, my hounds! Come to Mother!", "furious and commanding, raising the voice"),
    ("voice/boss/bone_mother/phase_2", "bone_mother", "Mother mends, child. Mother always mends.", "furious and commanding, raising the voice"),
    ("voice/boss/bone_mother/death_1", "bone_mother", "My bones... my beautiful bones...", "dying, agonized, the voice breaking and fading"),
    ("voice/boss/bone_mother/death_2", "bone_mother", "Mother... breaks...", "dying, agonized, the voice breaking and fading"),

    # --- pale_regent ---
    ("voice/boss/pale_regent/intro_1", "pale_regent", "You approach the throne uninvited.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/pale_regent/intro_2", "pale_regent", "Kneel, peasant, and freeze where you kneel.", "a menacing threat to an intruder, slow and imposing"),
    ("voice/boss/pale_regent/phase_1", "pale_regent", "My guard! Defend your regent!", "furious and commanding, raising the voice"),
    ("voice/boss/pale_regent/phase_2", "pale_regent", "Winter does not end. Neither do I.", "furious and commanding, raising the voice"),
    ("voice/boss/pale_regent/death_1", "pale_regent", "The throne... was never... mine...", "dying, agonized, the voice breaking and fading"),
    ("voice/boss/pale_regent/death_2", "pale_regent", "Cold... so cold...", "dying, agonized, the voice breaking and fading"),

    # --- herald ---
    ("voice/throne/pretender_1", "herald", "A pretender blocks your path.", "a royal herald's loud, formal proclamation echoing through a throne hall"),
    ("voice/throne/pretender_2", "herald", "One who would be king stands before you.", "a royal herald's loud, formal proclamation echoing through a throne hall"),
    ("voice/throne/challenger_1", "herald", "A challenger rises to meet you.", "a royal herald's loud, formal proclamation echoing through a throne hall"),
    ("voice/throne/challenger_2", "herald", "Another claims the right to the throne.", "a royal herald's loud, formal proclamation echoing through a throne hall"),
    ("voice/throne/king_1", "herald", "The King awaits. Kneel, or take the crown.", "a royal herald's loud, grand proclamation echoing through a throne hall"),
    ("voice/throne/king_2", "herald", "Before you sits the King of the Throne.", "a royal herald's loud, grand proclamation echoing through a throne hall"),
    ("voice/throne/defeated_1", "herald", "The King has fallen!", "a royal herald shouting in astonishment"),
    ("voice/throne/defeated_2", "herald", "The throne is empty. Claim it.", "a royal herald shouting in astonishment"),

    # --- merchant ---
    ("voice/merchant/greet_1", "merchant", "Ah, a customer! Still breathing, too!", "a cheerful shopkeeper greeting a customer"),
    ("voice/merchant/greet_2", "merchant", "Gold for steel, steel for gold.", "a cheerful shopkeeper greeting a customer"),
    ("voice/merchant/greet_3", "merchant", "Look, but don't bleed on the goods.", "a cheerful shopkeeper greeting a customer"),
    ("voice/merchant/buy_1", "merchant", "A fine choice!", "pleased and friendly"),
    ("voice/merchant/buy_2", "merchant", "Pleasure doing business.", "pleased and friendly"),
    ("voice/merchant/buy_3", "merchant", "That'll keep you alive. Probably.", "pleased and friendly"),
    ("voice/merchant/sell_1", "merchant", "I'll take that off your hands.", "appraising, a little sly"),
    ("voice/merchant/sell_2", "merchant", "Hmm, it's worth something.", "appraising, a little sly"),
    ("voice/merchant/sell_3", "merchant", "Found that on a corpse, did you?", "appraising, a little sly"),
    ("voice/merchant/poor_1", "merchant", "Come back with more gold, friend.", "amused, mildly mocking"),
    ("voice/merchant/poor_2", "merchant", "Credit? In this place? Ha!", "amused, mildly mocking"),

    # --- gambler ---
    ("voice/gambler/greet_1", "gambler", "Feeling lucky?", "sly and greedy, a gruff low chuckle"),
    ("voice/gambler/greet_2", "gambler", "What's inside? Only one way to know.", "sly and greedy, a gruff low chuckle"),
    ("voice/gambler/greet_3", "gambler", "Every box a mystery, friend.", "sly and greedy, a gruff low chuckle"),
    ("voice/gambler/win_1", "gambler", "Oh, the dice love you today.", "a low, gruff growl of satisfaction"),
    ("voice/gambler/win_2", "gambler", "Now that is a prize.", "a low, gruff growl of satisfaction"),
    ("voice/gambler/lose_1", "gambler", "Fortune is fickle, friend.", "mock sympathy, teasing"),
    ("voice/gambler/lose_2", "gambler", "Better luck next time.", "mock sympathy, teasing"),

    # --- seer ---
    ("voice/seer/greet_1", "seer", "Bring me what you do not understand.", "mysterious, soft and otherworldly"),
    ("voice/seer/greet_2", "seer", "I see what hides in iron and stone.", "mysterious, soft and otherworldly"),
    ("voice/seer/identify_1", "seer", "Ah. Now I see it.", "a quiet revelation"),
    ("voice/seer/identify_2", "seer", "Its secrets are yours.", "a quiet revelation"),
    ("voice/seer/absorb_1", "seer", "One gives, the other grows.", "solemn, like a ritual"),
    ("voice/seer/absorb_2", "seer", "Sacrifice brings strength.", "solemn, like a ritual"),

    # --- narrator ---
    ("voice/narrator/run_start_1", "narrator", "Three soul stones. One road. And at its end, a throne.", "slow and grave, a storyteller opening a dark tale"),
    ("voice/narrator/run_start_2", "narrator", "Another soul walks the road to the throne.", "slow and grave, a storyteller opening a dark tale"),
    ("voice/narrator/zone/blighted_moors_1", "narrator", "The Blighted Moors. Where the dead do not stay buried.", "slow, ominous storyteller describing a grim place"),
    ("voice/narrator/zone/sunken_catacombs_1", "narrator", "The Sunken Catacombs. Cold water, colder graves.", "slow, ominous storyteller describing a grim place"),
    ("voice/narrator/zone/rotwood_1", "narrator", "The Rotwood. Every tree here is hungry.", "slow, ominous storyteller describing a grim place"),
    ("voice/narrator/zone/drowned_village_1", "narrator", "The Drowned Village. The tide never left.", "slow, ominous storyteller describing a grim place"),
    ("voice/narrator/zone/ashen_monastery_1", "narrator", "The Ashen Monastery. Their prayers still burn.", "slow, ominous storyteller describing a grim place"),
    ("voice/narrator/zone/bone_pits_1", "narrator", "The Bone Pits. All roads end here.", "slow, ominous storyteller describing a grim place"),
    ("voice/narrator/boss_1", "narrator", "A great evil stirs ahead.", "low, foreboding warning"),
    ("voice/narrator/boss_2", "narrator", "Something old and terrible is waiting.", "low, foreboding warning"),
    ("voice/narrator/throne_1", "narrator", "The road climbs to the throne.", "grand and ominous"),
    ("voice/narrator/throne_2", "narrator", "The throne is near. Its keepers are not kind.", "grand and ominous"),
    ("voice/narrator/crowned_1", "narrator", "A new King takes the throne. Let all who follow beware.", "awed and grand"),
    ("voice/narrator/crowned_2", "narrator", "The crown is won. For now.", "awed and grand"),
    ("voice/narrator/run_over_1", "narrator", "The last soul stone shatters. The road claims another.", "somber and final"),
    ("voice/narrator/run_over_2", "narrator", "And so the tale ends, as they all do, in the dark.", "somber and final"),
    ("voice/narrator/daily_1", "narrator", "Today's road is the same for every soul. Walk it well.", "intrigued and measured"),
]

# Lines that are only a sound, not words, are made by audio_gen\gen_08_grimfang.py:
# Grimfang's six lines and Old Gullet's last sigh.

if not torch.cuda.is_available():
    raise SystemExit(
        f"\nNo graphics card found (PyTorch {torch.__version__}, CUDA {torch.version.cuda}).\n"
        "This would run on the CPU, which is far too slow, so it's stopping.\n"
        "If CUDA above says None, PyTorch was installed without GPU support; otherwise\n"
        "update the NVIDIA driver (nvidia.com/drivers) and restart the PC."
    )
gpu = torch.cuda.get_device_properties(0)
print(f"Using GPU: {gpu.name}, {gpu.total_memory / 1e9:.1f} GB")
device = "cuda:0"
# bfloat16 needs an RTX 30-series or newer; older cards (like the RTX 20-series) use float16.
# If lines come out silent or broken, set use_fp32 = True (slower, needs more memory).
if use_fp32:
    dtype = torch.float32
elif torch.cuda.get_device_capability(0)[0] >= 8:
    dtype = torch.bfloat16
else:
    dtype = torch.float16
print(f"Number format: {str(dtype).replace('torch.', '')}")
can_ogg = "OGG" in sf.available_formats()


def frames_in(path):
    try:
        return sf.info(path).frames
    except Exception:
        return 0


def already_made(base):
    """A file counts as made only if it has sound in it (an empty one is remade)."""
    return any(frames_in(base + e) > 0 for e in (".ogg", ".wav"))


def save(base, audio, sr):
    """Write base.ogg in small pieces and check it; fall back to base.wav if the .ogg is empty."""
    os.makedirs(os.path.dirname(base), exist_ok=True)
    if can_ogg:
        path = base + ".ogg"
        with sf.SoundFile(path, "w", sr, 1, format="OGG", subtype="VORBIS") as f:
            for start in range(0, len(audio), 16384):
                f.write(audio[start:start + 16384])
        if frames_in(path) >= len(audio) * 0.98:
            return path
        print("  The .ogg came out empty on this PC, saving a .wav instead")
        os.remove(path)
    path = base + ".wav"
    sf.write(path, audio, sr, subtype="PCM_16")
    return path


def load(name):
    return Qwen3TTSModel.from_pretrained(name, device_map=device, dtype=dtype, attn_implementation="sdpa")


def seed_for(who=None):
    """The same seed for the same voice (clone mode), or a fresh one each call (who=None)."""
    s = sum(ord(c) * (i + 1) for i, c in enumerate(who)) % (2**31) if who else int.from_bytes(os.urandom(4), "little") % (2**31)
    torch.manual_seed(s)
    random.seed(s)
    np.random.seed(s)


# Deep voices: a take whose typical pitch is above this (Hz) is tried again.
MAX_PITCH = {"gambler": 190}


def pitch_of(wav, sr):
    """Typical pitch of a voice line (median of autocorrelation estimates over its loud parts)."""
    x = np.asarray(wav, dtype=np.float32).squeeze()
    if x.ndim > 1:
        x = x.mean(axis=0) if x.shape[0] < x.shape[-1] else x.mean(axis=1)
    n = 2048
    if len(x) < n:
        return 0.0
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::512]
    loud = frames[np.sqrt((frames ** 2).mean(1)) > 0.2 * np.sqrt((frames ** 2).mean(1)).max()]
    found = []
    lo, hi = int(sr / 400), int(sr / 60)
    for w in loud:
        w = w - w.mean()
        ac = np.correlate(w, w, "full")[n - 1:]
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.3 * ac[0]:
            found.append(sr / k)
    return float(np.median(found)) if found else 0.0


def tidy(wav, sr):
    """Trim silence at both ends, fade the end, peak at -1 dB."""
    x = np.asarray(wav, dtype=np.float32).squeeze()
    if x.ndim > 1:
        x = x.mean(axis=0) if x.shape[0] < x.shape[-1] else x.mean(axis=1)
    level = np.abs(x)
    peak = level.max()
    if peak <= 0:
        return x
    loud = np.where(level > peak * 10 ** (-40 / 20))[0]
    x = x[max(0, loud[0] - int(0.03 * sr)): loud[-1] + int(0.12 * sr)].copy()
    f = min(len(x), int(0.05 * sr))
    x[-f:] *= np.linspace(1, 0, f)
    return (0.89 * x / np.abs(x).max()).astype(np.float32)


FORCE = "--force" in sys.argv
ONLY = ONLY + [w.lower() for w in sys.argv[1:] if not w.startswith("--")]
unknown = [w for w in ONLY if w not in voices]
if unknown:
    raise SystemExit(f"Unknown voice(s): {', '.join(unknown)}. Choose from: {', '.join(voices)}")
todo = [l for l in lines
        if (not ONLY or l[1] in ONLY)
        and not (skip_existing and not FORCE and already_made(os.path.join(output_dir, *l[0].split("/"))))]
print(f"{len(todo)} lines to make")

design = load("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign") if todo else None
clone = None
prompts = {}

for i, (name, who, text, how) in enumerate(todo, 1):
    base = os.path.join(output_dir, *name.split("/"))
    print(f"\n[{i}/{len(todo)}] {name}  {who}: {text}")
    if MODE == "clone":
        seed_for(who)  # the same designed voice each run
    started = time.time()

    if MODE == "clone":
        if clone is None:
            clone = load("Qwen/Qwen3-TTS-12Hz-1.7B-Base")
        if who not in prompts:
            ref_text = "Listen well, for I will say this only once. The road ahead is long and dark."
            ref, sr = design.generate_voice_design(text=ref_text, language="English", instruct=voices[who])
            prompts[who] = clone.create_voice_clone_prompt(ref_audio=(ref[0], sr), ref_text=ref_text)
        wavs, sr = clone.generate_voice_clone(text=text, language="English", voice_clone_prompt=prompts[who])
    else:
        # a fresh seed each try, so a remake isn't the same take again; up to 3 tries if a line runs far too long
        instruct = f"{voices[who]} Delivery: {how}."
        limit = 1.5 + 2.2 * (len(text) / 12 + text.count("...") * 0.6)
        for attempt in range(3):
            seed_for()
            wavs, sr = design.generate_voice_design(text=text, language="English", instruct=instruct)
            secs = len(np.asarray(wavs[0]).squeeze()) / sr
            pitch = pitch_of(wavs[0], sr)
            if secs > limit:
                print(f"  take ran {secs:.1f}s (expected under {limit:.1f}s), trying again")
            elif who in MAX_PITCH and pitch > MAX_PITCH[who]:
                print(f"  take came out too high ({pitch:.0f} Hz, this voice stays under {MAX_PITCH[who]} Hz), trying again")
            else:
                break

    raw = np.asarray(wavs[0], dtype=np.float32)
    if raw.size == 0 or not np.isfinite(raw).all() or np.abs(raw).max() < 1e-4:
        print("  !! The model returned no usable audio for this line. Skipping; run again to retry.")
        continue
    audio = np.ascontiguousarray(tidy(raw, sr), dtype=np.float32)
    filepath = save(base, audio, sr)
    print(f"Saved: {filepath} ({frames_in(filepath) / sr:.2f}s, made in {time.time() - started:.0f}s)")

print("\nDone: Grimfall voice lines")
