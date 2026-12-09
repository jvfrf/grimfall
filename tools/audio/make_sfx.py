"""
Grimfall: make every sound effect and music track with Stable Audio Open.

Run from anywhere, in the Python that has torch + diffusers + soundfile:

    python tools/audio/make_sfx.py                 # everything still missing
    python tools/audio/make_sfx.py --only hit swing  # just cues starting with these
    python tools/audio/make_sfx.py --list          # show what would be made
    python tools/audio/make_sfx.py --force --only ui.click   # remake one

Each take is trimmed, faded and written straight into the game as
packages/client/src/audio/<cue path>_<n>.ogg (cue "hit.fire" -> hit/fire_1.ogg),
which the game picks up by itself. The untrimmed .wav of every take is kept in
art/audio_raw/, and art/audio_raw/log.csv records each prompt and seed.

Don't like a take? Delete its .ogg and run the script again: it only makes
what is missing. Voice lines with words aren't here (Stable Audio can't speak);
only Grimfang's lines, which are howls and snarls.
"""
import argparse
import csv
import json
import random
import time
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "packages" / "client" / "src" / "audio"
RAW = ROOT / "art" / "audio_raw"

# Added to every effect prompt / music prompt.
SFX_TAIL = ", sound effect, isolated, close mic, dry, clean, high quality"
MUSIC_TAIL = ", instrumental, high quality, stereo, mastered"
SFX_NEGATIVE = "music, melody, speech, talking, words, low quality, distorted, noise, hiss, clipping"
MUSIC_NEGATIVE = "vocals, lyrics, singing words, low quality, distorted, noise, clipping, abrupt ending"

# (cue, seconds, takes, prompt). Seconds is the length asked for; effects are
# then trimmed to the sound itself.
MUSIC = [
    ("music.title", 47, 2, "Dark fantasy ambient orchestral loop, slow 60 BPM, lone mournful low cello melody over a deep drone, distant male choir, minor key, gothic, haunting, Diablo-like"),
    ("music.camp", 47, 2, "Melancholic dark fantasy campfire music, solo medieval lute and nylon guitar fingerpicking, slow 70 BPM, warm and intimate, minor key, folk"),
    ("music.fight", 47, 2, "Dark fantasy battle music loop, driving war drums and low staccato strings, 120 BPM, tense, minor key, gritty, steady rhythm"),
    ("music.boss", 47, 2, "Epic dark fantasy boss battle music, huge taiko drums, heavy brass stabs, ominous choir, low string ostinato, 130 BPM, minor key, intense"),
    ("music.throne", 47, 2, "Sinister royal coronation music, slow regal brass fanfare, pipe organ, dark choir and timpani, 90 BPM, minor key, ominous dark fantasy"),
]
AMBIENCE = [
    ("ambience.camp", 47, 1, "Campfire crackling at night, soft wood pops and embers, gentle distant wind, an occasional far-off crow caw, field recording, no music"),
]
STINGERS = [
    ("stinger.victory", 4, 2, "Short triumphant orchestral victory sting, brass fanfare and a timpani hit, dark fantasy"),
    ("stinger.defeat", 4, 2, "Short grim orchestral defeat sting, low descending strings and one deep drum hit, dark fantasy"),
    ("stinger.crown", 7, 2, "Majestic coronation sting, cathedral bells ringing and a swelling choir chord, dark fantasy orchestral"),
    ("stinger.run_over", 6, 2, "A single deep church bell toll with a long reverberant decay, solemn"),
    ("stinger.level_up", 3, 2, "Bright magical level up shimmer, rising chimes and a harp glissando, fantasy game"),
]
UI = [
    ("ui.click", 1, 3, "Soft wooden button click, light leather tap, very short"),
    ("ui.open", 1.5, 3, "Old parchment page turning, short"),
    ("ui.close", 1, 3, "Soft leather book closing, gentle thud, short"),
    ("ui.error", 1, 3, "Single dull wooden knock, short thud"),
    ("ui.pickup", 1, 3, "Picking up chainmail and cloth, short rustle with a light metal jingle"),
    ("ui.drop", 1, 3, "Setting down a leather bag with metal inside, soft short thud"),
    ("ui.equip.armor", 1.5, 3, "Putting on chainmail armor, metal rings rattling and leather straps buckling"),
    ("ui.equip.weapon", 1.5, 3, "Sword drawn from a scabbard, metallic ring"),
    ("ui.equip.jewel", 1, 3, "Small gold ring and jewelry clinking, delicate"),
    ("ui.discard", 1, 3, "Heavy object dropped into dirt, dull thud"),
]
LOOT = [
    ("chest.open.0", 2, 2, "Old wooden chest lid creaking open"),
    ("chest.open.1", 2.5, 2, "Wooden chest creaking open followed by a faint small sparkle chime"),
    ("chest.open.2", 3, 2, "Wooden treasure chest opening with a soft magical chime"),
    ("chest.open.3", 3.5, 2, "Heavy iron-bound treasure chest opening, rising magical chimes"),
    ("chest.open.4", 4.5, 2, "Heavy treasure chest bursting open, bright magical whoosh, shimmering chimes and a heavenly choir note"),
    ("chest.reroll", 2.5, 2, "Wooden crates shuffled and dragged across a stone floor"),
    ("loot.common", 1, 3, "Small leather item dropped on a wooden table, soft thud"),
    ("loot.magic", 2, 3, "Light magical ring, soft sparkling chime, fantasy item"),
    ("loot.rare", 2, 3, "Bright golden chime, crisp magical sparkle, fantasy loot"),
    ("loot.set", 2.5, 3, "Mystical ethereal swell, shimmering pad and a soft chime, fantasy"),
    ("loot.unique", 3, 3, "Rich heavy golden bell chime with deep resonance, legendary item drop, fantasy game"),
    ("loot.corrupted", 2.5, 3, "Dark corrupted magic, distorted reversed hiss and a low demonic growl, unsettling"),
    ("gold.gain", 2, 3, "Handful of gold coins pouring into a leather pouch"),
    ("merchant.buy", 2, 3, "Gold coins counted onto a wooden counter, clinking"),
    ("merchant.sell", 1.5, 3, "A few coins dropped into a hand, clinking"),
    ("gamble.roll", 2.5, 2, "Wooden box shaken with objects rattling inside, then a latch clicks open"),
    ("identify", 2.5, 2, "Whispered magical shimmer, soft airy sparkle with faint ghostly whispers"),
    ("altar.absorb", 3, 2, "Deep magical energy drawn in, low whooshing suction followed by one heavy pulse"),
    ("scroll.use", 2.5, 2, "Parchment scroll unrolled followed by a bright magical flare whoosh"),
    ("socket.rune", 1, 3, "Stone rune clicking firmly into a metal socket"),
    ("runeword.forged", 3.5, 2, "Ancient runes resonating, bright magical chord swelling, crystalline shimmer, fantasy"),
    ("skill.learn", 2.5, 2, "Soft magical rise, gentle shimmer and a warm swell, glowing tome"),
]
SWINGS = [
    ("swing.axe", 1, 4, "Axe swung hard through the air, heavy whoosh, fight foley"),
    ("swing.great_axe", 1.5, 4, "Very heavy two-handed battle axe swing, deep slow whoosh"),
    ("swing.sword", 1, 4, "Sword slash whooshing through the air, sharp"),
    ("swing.mace", 1, 4, "Heavy mace swung, blunt deep whoosh"),
    ("swing.maul", 1.5, 4, "Huge war hammer swung, very heavy slow deep whoosh"),
    ("swing.dagger", 0.8, 4, "Quick dagger stab, short fast swish"),
    ("swing.katar", 0.8, 4, "Fast punch blade thrust, quick sharp swish"),
    ("swing.bow", 1.5, 4, "Bowstring released with a twang and an arrow whistling through the air"),
    ("swing.javelin", 1.5, 4, "Spear thrown, fast whoosh flying through the air"),
    ("swing.staff", 1.5, 4, "Fireball spell cast, whooshing burst of flame"),
    ("swing.wand", 1.5, 4, "Dark magic bolt cast, eerie whoosh with a low hum"),
    ("swing.rod", 1.5, 4, "Lightning bolt spell cast, crackling electric zap"),
    ("swing.scepter", 1.5, 4, "Holy mace swung with a bright angelic hum, whoosh"),
    ("swing.unarmed", 0.8, 4, "Fast punch swing, short air whoosh"),
    ("swing.claw", 1, 4, "Monster claws slashing through the air, fast swipe"),
    ("swing.bite", 1, 4, "Large animal jaws snapping shut, teeth clack"),
]
HITS = [
    ("hit.physical", 1, 4, "Sword hitting flesh and armor, meaty impact with a metal clang, fight foley"),
    ("hit.fire", 1.5, 4, "Fire burst impact, flame whoosh and sizzle"),
    ("hit.cold", 1.5, 4, "Ice shattering impact, frosty crack"),
    ("hit.lightning", 1.5, 4, "Electric shock impact, sharp lightning crack and zap"),
    ("hit.poison", 1.5, 4, "Wet acidic splash impact with a bubbling hiss"),
    ("hit.holy", 1.5, 4, "Bright holy magic impact, shimmering bell-like ring"),
    ("hit.crit", 1, 4, "Heavy brutal critical hit, deep meaty punch impact with a bone crunch"),
    ("dot.burn", 1, 3, "Flesh sizzling briefly, quiet burn"),
    ("dot.poison", 1, 3, "Sickly bubbling liquid, short and quiet"),
    ("dot.bleed", 1, 3, "Blood dripping, small wet squelch, quiet"),
    ("status.stun", 2, 2, "Dazed ringing tone after a blow to the head, short metallic whine"),
    ("status.chill", 2, 2, "Frost spreading over glass, icy crackle"),
    ("dodge", 0.8, 4, "Quick cloth whoosh, fast body dodge"),
    ("block", 1, 4, "Sword striking a wooden shield with a steel rim, solid clang"),
    ("barrier", 2, 2, "Magical shield forming, humming energy swell"),
    ("absorb", 1, 3, "Magical shield absorbing a hit, glassy thrum"),
    ("curse", 2.5, 2, "Dark curse, ominous whispering voices swelling"),
    ("heal", 2, 3, "Healing spell, warm rising chime and soft shimmer"),
    ("immune", 1, 3, "Dull deflected ping, an attack bouncing off"),
    ("relic", 2, 2, "Short ancient bronze gong hit, resonant"),
    ("cancel", 1, 3, "Sharp magical snap, a spell interrupted"),
    ("summon", 2.5, 2, "Ground bursting open, bones rattling and rising, dark magic"),
    ("sudden_death", 5, 2, "Deep war horn blast, long and ominous"),
    ("death.hero", 2, 3, "Armored body falling to the ground, metal armor clatter and a heavy thud"),
    ("death.monster", 2, 3, "Body collapsing to the ground, heavy thud"),
    ("monster.attack", 1, 3, "Monster growl, aggressive creature grunt"),
    ("monster.hurt", 1, 3, "Monster pained snarl, short creature yelp"),
]
# Monster cries: their voice, not their weapon. (attack, hurt, death)
CRIES = {
    "fallen_runt": ("Small goblin shrieking a battle cry, high pitched", "Small goblin squealing in pain", "Small goblin dying screech"),
    "fallen_ghoul": ("Ghoul hissing snarl, raspy creature", "Ghoul pained hiss", "Ghoul dying gurgle"),
    "bone_archer": ("Skeleton bones rattling with a dry hiss", "Skeleton bones clattering from a hit", "Skeleton collapsing into a pile of bones"),
    "plague_rat": ("Giant rat hissing and squeaking aggressively", "Rat squealing in pain", "Rat dying squeak"),
    "rotwood_wolf": ("Wolf snarling and growling aggressively", "Wolf yelping in pain", "Wolf dying whimper"),
    "fungal_shambler": ("Wet squelching fungus creature groan", "Squishy wet creature gurgling in pain", "Fungus creature collapsing with a wet squelch and a puff of spores"),
    "drowned_thrall": ("Drowned zombie gurgling moan with water bubbling", "Drowned zombie gurgling grunt", "Drowned zombie collapsing with a watery splash and gurgle"),
    "drowned_harpooner": ("Drowned sailor zombie gurgling roar", "Waterlogged zombie grunt of pain", "Drowned zombie falling with a splash and a last gurgle"),
    "skeleton_guard": ("Armored skeleton rattle, bones and metal clanking", "Skeleton bones cracking and armor clanking", "Armored skeleton collapsing, bones and armor clattering"),
    "blighted_brute": ("Huge brute roaring, deep guttural", "Big brute grunting in pain", "Huge brute dying groan and a heavy fall"),
    "ash_monk": ("Raspy hoarse grunt of effort, dry and dusty", "Raspy hoarse grunt of pain", "Raspy dying gasp fading into dust"),
    "flame_zealot": ("Fanatic war cry with roaring flames", "Pained grunt with sizzling fire", "Dying scream fading under crackling fire"),
    "grave_hound": ("Demonic hound snarling and barking", "Hound yelping in pain", "Hound dying whine"),
    "corpse_hulk": ("Massive undead hulk bellowing, deep wet roar", "Deep wet groan of pain", "Huge corpse collapsing with a wet heavy thud"),
    "the_bonelord": ("Ancient skeleton lord, deep echoing bone rattle and hiss", "Bones cracking with an echoing groan", "Huge skeleton crumbling to dust, bones clattering"),
    "gravewarden": ("Armored undead knight, heavy metal clank and a deep growl", "Armored undead grunt with a metal clank", "Armored knight falling, heavy plate armor crash"),
    "rotmother": ("Bloated monster wet gurgling hiss", "Wet squelching shriek", "Huge bloated creature bursting, wet splatter and gurgle"),
    "tide_witch": ("Witch hissing over crashing water, eerie", "Witch shriek with a water splash", "Witch dying wail fading into ocean waves"),
    "rat_king": ("Swarm of rats squeaking and chittering", "Rat swarm squealing angrily", "Rat swarm scattering with dying squeals"),
    "grimfang": ("Huge wolf aggressive snarl and bark", "Big wolf yelp and growl", "Huge wolf dying whine and last growl"),
    "old_gullet": ("Huge monster deep wet belch and gurgle", "Deep bubbling groan with water gurgling", "Huge creature collapsing into water, massive splash and gurgle"),
    "burning_abbot": ("Roaring fire with an angry deep shout", "Fire whoosh and a pained grunt", "Fire dying out with a long sizzle and a groan"),
    "bone_mother": ("Creepy old witch cackle with rattling bones", "Old witch shrieking in pain", "Witch scream and bones crumbling"),
    "pale_regent": ("Icy wind howl with a cold ghostly hiss", "Ghostly cold shriek with ice cracking", "Ghost fading wail and ice shattering"),
}
MONSTERS = []
for mid, (atk, hurt, death) in CRIES.items():
    MONSTERS += [(f"monster.{mid}.attack", 1.5, 2, atk),
                 (f"monster.{mid}.hurt", 1, 2, hurt),
                 (f"monster.{mid}.death", 2.5, 2, death)]

# Grimfang's boss lines are sounds, not words: one file per line, named as the
# voice cues are (voice/boss/grimfang/intro_1.ogg = its first intro line).
GRIMFANG_LINES = [
    ("voice/boss/grimfang/intro_1", 5, "A single huge wolf giving a long chilling howl at night, reverb"),
    ("voice/boss/grimfang/intro_2", 3, "Huge wolf deep rising snarl, menacing"),
    ("voice/boss/grimfang/phase_1", 5, "Wolf howling to call its pack, several wolves answering in the distance"),
    ("voice/boss/grimfang/phase_2", 3, "Furious wolf barking and snapping its jaws"),
    ("voice/boss/grimfang/death_1", 3, "Wounded wolf whining"),
    ("voice/boss/grimfang/death_2", 3, "Huge wolf's last rattling growl fading out"),
]

LOOPS = {c for c, *_ in MUSIC + AMBIENCE}
ALL = MUSIC + AMBIENCE + STINGERS + UI + LOOT + SWINGS + HITS + MONSTERS


def jobs():
    """Every file to make: (cue, out path without extension, seconds, prompt, kind)."""
    for cue, secs, takes, prompt in ALL:
        kind = "loop" if cue in LOOPS else ("music" if cue.startswith("stinger.") else "sfx")
        for n in range(1, takes + 1):
            yield cue, cue.replace(".", "/") + f"_{n}", secs, prompt, kind
    for path, secs, prompt in GRIMFANG_LINES:
        yield path.replace("/", "."), path, secs, prompt, "sfx"


def fade(n, sr, ms):
    return min(n, int(sr * ms / 1000))


def trim(x, sr):
    """Cut the silence before and after the sound, fade the end."""
    level = np.abs(x).max(axis=1)
    peak = level.max()
    if peak <= 0:
        return x
    loud = np.where(level > peak * 10 ** (-36 / 20))[0]
    tail = np.where(level > peak * 10 ** (-50 / 20))[0]
    start = max(0, loud[0] - int(0.004 * sr))
    end = min(len(x), tail[-1] + int(0.06 * sr))
    x = x[start:end].copy()
    f = fade(len(x), sr, 60)
    x[-f:] *= np.linspace(1, 0, f)[:, None] ** 2
    f = fade(len(x), sr, 3)
    x[:f] *= np.linspace(0, 1, f)[:, None]
    return x


def make_loop(x, sr, xfade=2.5):
    """Drop the last second (the model often fades out), then crossfade the end into the start."""
    x = x[: len(x) - sr]
    n = int(sr * xfade)
    t = np.linspace(0, np.pi / 2, n)[:, None]
    out = x[: len(x) - n].copy()
    out[:n] = x[:n] * np.sin(t) + x[len(x) - n:] * np.cos(t)
    return out


def finish(x, sr, kind):
    x = make_loop(x, sr) if kind == "loop" else trim(x, sr)
    if kind == "music":  # stings: keep their own tail, just fade the very end
        f = fade(len(x), sr, 300)
        x[-f:] *= np.linspace(1, 0, f)[:, None]
    peak = np.abs(x).max()
    if peak > 0:
        x = x * (0.89 / peak)  # peaks at -1 dB
    return x.astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="cue prefixes, e.g. hit swing music.boss")
    ap.add_argument("--force", action="store_true", help="remake files that already exist")
    ap.add_argument("--steps", type=int, default=100, help="diffusion steps (more = slower, a bit cleaner)")
    ap.add_argument("--list", action="store_true", help="just list what would be made")
    args = ap.parse_args()

    ogg = "OGG" in sf.available_formats()
    ext = ".ogg" if ogg else ".wav"
    todo = []
    for cue, rel, secs, prompt, kind in jobs():
        if args.only and not any(cue == p or cue.startswith(p + ".") or cue.startswith(p) for p in args.only):
            continue
        out = GAME / (rel + ext)
        if out.exists() and not args.force:
            continue
        todo.append((cue, rel, secs, prompt, kind, out))

    known = json.loads((ROOT / "data" / "audio.json").read_text(encoding="utf-8"))["cues"]
    covered = {c for c, *_ in ALL}
    missing = [c for c in known if not c.startswith("voice.") and c not in covered]
    if missing:
        print("No prompt yet for:", ", ".join(missing))

    print(f"{len(todo)} files to make" + ("" if ogg else " (this soundfile can't write .ogg, writing .wav)"))
    if args.list:
        for cue, rel, secs, prompt, kind, out in todo:
            print(f"  {rel}{ext}  {secs}s  {prompt}")
        return
    if not todo:
        return

    import torch
    from diffusers import StableAudioPipeline

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using {device}")
    pipe = StableAudioPipeline.from_pretrained(
        "stabilityai/stable-audio-open-1.0",
        torch_dtype=torch.float16 if device == "cuda" else torch.float32,
    ).to(device)
    sr = pipe.vae.sampling_rate

    RAW.mkdir(parents=True, exist_ok=True)
    log_path = RAW / "log.csv"
    new_log = not log_path.exists()
    with open(log_path, "a", newline="", encoding="utf-8") as logf:
        log = csv.writer(logf)
        if new_log:
            log.writerow(["file", "seconds", "seed", "steps", "prompt"])
        t0 = time.time()
        for i, (cue, rel, secs, prompt, kind, out) in enumerate(todo, 1):
            music = kind in ("loop", "music")
            full = prompt + (MUSIC_TAIL if music else SFX_TAIL)
            seed = random.randrange(2**31)
            ask = min(47.0, secs if music else secs + 0.75)
            print(f"[{i}/{len(todo)}] {rel}{ext}  ({ask:.1f}s)  {prompt}")
            audio = pipe(
                full,
                negative_prompt=MUSIC_NEGATIVE if music else SFX_NEGATIVE,
                num_inference_steps=args.steps,
                audio_end_in_s=ask,
                generator=torch.Generator(device).manual_seed(seed),
            ).audios[0]
            x = np.squeeze(audio.detach().float().cpu().numpy())
            x = x[:, None] if x.ndim == 1 else x.T  # -> (samples, channels)

            raw = RAW / (rel + ".wav")
            raw.parent.mkdir(parents=True, exist_ok=True)
            sf.write(raw, x.astype(np.float32), sr)

            y = finish(x, sr, kind)
            out.parent.mkdir(parents=True, exist_ok=True)
            if ogg:
                sf.write(out, y, sr, format="OGG", subtype="VORBIS")
            else:
                sf.write(out, y, sr)
            log.writerow([rel + ext, f"{ask:.2f}", seed, args.steps, full])
            logf.flush()
            left = (time.time() - t0) / i * (len(todo) - i)
            print(f"    saved, {len(y) / sr:.2f}s long. About {left / 60:.0f} min left.")

    print("\nDone. Start the game (npm run dev) and the new sounds play.")


if __name__ == "__main__":
    main()
