# Grimfall: remake the game's music in the style of a reference track, as perfect loops.
# Run from audio_gen with the Stable Audio venv:
#
#     venv\Scripts\python make_music.py                 # all five tracks
#     venv\Scripts\python make_music.py fight boss      # just these
#     venv\Scripts\python make_music.py --candidates 6  # try more takes, keep the best
#
# For each track it makes several takes, measures how close each one sounds to the
# reference (how dark, how sparse, how much drum), finds the best point to loop it,
# keeps the two best, and replaces music\<track>_1.ogg and _2.ogg in the game.
# The old files are copied to music_backup\ first. Muffled takes (almost nothing above
# 800 Hz) are thrown out, and it keeps trying until it has two good ones.
#
# The reference is only these few measurements of the Diablo II "Rogue Encampment" track
# (energy by pitch range, drum share, notes per second): no part of the recording is used.
import argparse
import os
import random
import shutil
import time

import numpy as np
import soundfile as sf

output_dir = r"C:\Users\EZ\Desktop\MealzOnWheelz\Grimfall\packages\client\src\audio"
HERE = os.path.dirname(os.path.abspath(__file__))
steps = 120
use_fp16 = True

# The reference's sound: share of energy in 20-120, 120-300, 300-800, 800-2000, 2000-5000, 5000+ Hz;
# share that is drums/hits; notes (onsets) per second. Dark, low, almost no drums, about 1.4 notes a second.
REFERENCE = {"bands": [0.3429, 0.3769, 0.1884, 0.0575, 0.0311, 0.0031], "perc": 0.0984, "onsets": 1.4223}

STYLE = (", dark fantasy RPG soundtrack, late 1990s gothic, sparse and atmospheric, hall reverb, "
         "clear and detailed, crisp acoustic guitar strings, natural full frequency range, slow, instrumental, "
         "steady, continuous, no ending")
NEGATIVE = ("vocals, singing, lyrics, happy, major key, upbeat, fast, busy, cluttered, electronic, synth lead, "
            "muffled, muddy, underwater, low-pass, boomy, sub-bass rumble, "
            "EDM, dubstep, pop, rock, heroic trailer, orchestral hits, fade out, ending, silence, low quality, distorted, clipping")
NO_DRUMS = ", drums, percussion, drum kit"
SOFT_DRUMS = ", drum kit, snare, hi-hat, cymbals, fast drums, busy percussion"

# (track, prompt, how much drum it may have beyond the reference: 0 = as little as the reference)
TRACKS = [
    ("title", "Haunting dark fantasy title theme, slow reverb-soaked steel-string acoustic guitar picking a lonely "
              "melody over a deep low drone and a dark ambient pad, A minor, 68 BPM", 0.0),
    ("camp", "Melancholic dark fantasy encampment music, slow sparse fingerpicked steel-string acoustic guitar with "
             "heavy reverb, a distant low drone and soft deep strings underneath, A minor, 68 BPM, lonely and warm", 0.0),
    ("fight", "Tense dark fantasy dungeon battle music, low ominous drone, slow deep tribal drum hits spaced far apart, "
              "dissonant low cello, sparse eerie reverb guitar notes, A minor, 70 BPM, menacing and grim", 0.10),
    ("boss", "Dread-filled dark fantasy boss theme, deep droning low strings and brass, slow heavy distant war drums, "
             "dark choir pad, eerie reverb guitar, A minor, 70 BPM", 0.12),
    ("throne", "Sinister dark throne room music, slow low pipe organ drone, dark choir pad, a slow deep bell far away, "
               "sparse reverb guitar, A minor, 60 BPM, regal and ominous", 0.02),
]
KEEP = 2  # versions per track the game picks between

# ---------------------------------------------------------------- measuring

BANDS = [(20, 120), (120, 300), (300, 800), (800, 2000), (2000, 5000), (5000, 11025)]


def _mono22k(x, sr):
    m = x.mean(1) if x.ndim > 1 else x
    if sr != 22050:  # simple resample by interpolation (fine for measuring)
        t = np.arange(0, len(m) / sr, 1 / 22050)
        m = np.interp(t, np.arange(len(m)) / sr, m)
    return m.astype(np.float32), 22050


def _stft(m, n=2048, hop=512):
    if len(m) < n:
        m = np.pad(m, (0, n - len(m)))
    fr = np.lib.stride_tricks.sliding_window_view(m, n)[::hop] * np.hanning(n)
    return np.abs(np.fft.rfft(fr, axis=1)).T  # (bins, frames)


def _median(a, k, axis):
    pad = [(0, 0), (0, 0)]
    pad[axis] = (k // 2, k // 2)
    w = np.lib.stride_tricks.sliding_window_view(np.pad(a, pad, mode="edge"), k, axis=axis)
    return np.median(w, axis=-1)


def style(x, sr):
    """How a piece of music sounds, in numbers: energy by band, drum share, notes per second."""
    m, sr = _mono22k(x, sr)
    S = _stft(m)
    f = np.fft.rfftfreq(2048, 1 / sr)
    P2 = S ** 2
    tot = P2.sum() + 1e-12
    bands = [float(P2[(f >= lo) & (f < hi)].sum() / tot) for lo, hi in BANDS]
    H = _median(S, 17, 1)  # steady across time: tones
    P = _median(S, 17, 0)  # spread across frequency: hits
    perc = float(((P ** 2) / (H ** 2 + P ** 2 + 1e-12) * P2).sum() / tot)
    flux = np.maximum(np.diff(np.log1p(S), axis=1), 0).sum(0)
    flux = (flux - _median(flux[None, :], 9, 1)[0]).clip(0)
    th = flux.mean() + flux.std()
    peaks = (flux[1:-1] > th) & (flux[1:-1] >= flux[:-2]) & (flux[1:-1] >= flux[2:])
    onsets = float(peaks.sum() / (len(m) / sr))
    return {"bands": bands, "perc": perc, "onsets": onsets}


def distance(p, ref, drums_ok=0.0):
    lb = np.log(np.array(p["bands"]) + 1e-4)
    lr = np.log(np.array(ref["bands"]) + 1e-4)
    d = float(np.abs(lb - lr).mean())
    want = ref["perc"] + drums_ok
    d += 0.7 * abs(np.log((p["perc"] + 0.01) / (want + 0.01)))
    d += 0.5 * abs(np.log((p["onsets"] + 0.1) / (ref["onsets"] * (1 + drums_ok * 5) + 0.1)))
    return d

# ---------------------------------------------------------------- looping


def _feats(x, sr, hop_s=0.05, n=4096):
    """Per-step chroma (12), log band energy (6) and loudness, for matching two moments of a track."""
    m = x.mean(1) if x.ndim > 1 else x
    hop = int(sr * hop_s)
    if len(m) < n:
        m = np.pad(m, (0, n - len(m)))
    fr = np.lib.stride_tricks.sliding_window_view(m, n)[::hop] * np.hanning(n)
    S = np.abs(np.fft.rfft(fr, axis=1)) ** 2
    f = np.fft.rfftfreq(n, 1 / sr)
    ok = (f > 60) & (f < 5000)
    pc = np.round(12 * np.log2(f[ok] / 440.0)).astype(int) % 12
    chroma = np.zeros((len(S), 12))
    for k in range(12):
        chroma[:, k] = S[:, ok][:, pc == k].sum(1)
    chroma /= np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-12
    edges = [20, 120, 300, 800, 2000, 5000, sr / 2]
    bands = np.log(np.stack([S[:, (f >= a) & (f < b)].sum(1) for a, b in zip(edges, edges[1:])], 1) + 1e-9)
    loud = np.log(S.sum(1) + 1e-9)
    return chroma, bands, loud, hop


def find_loop(x, sr, blend=3.0, shortest=28.0, guard=1.0):
    """Where to cut so the track loops: the moment whose next few seconds sound most like the opening.
    Returns (cut sample, match 0..1)."""
    chroma, bands, loud, hop = _feats(x, sr)
    w = int(blend * sr / hop)
    a_c, a_b, a_l = chroma[:w], bands[:w], loud[:w]
    best, best_i = -1e9, None
    first = int(shortest * sr / hop)
    last = len(chroma) - w - int(guard * sr / hop)
    for i in range(first, max(first + 1, last)):
        c = (chroma[i:i + w] * a_c).sum(1).mean()
        b = np.abs(bands[i:i + w] - a_b).mean()
        l = abs(loud[i:i + w].mean() - a_l.mean())
        score = c - 0.15 * b - 0.3 * l
        if score > best:
            best, best_i = score, i
    cut = best_i * hop
    # line the waveforms up to the sample (within 25 ms) so the blend doesn't smear
    m = x.mean(1) if x.ndim > 1 else x
    n = int(0.05 * sr)
    ref = m[:n]
    lo = max(0, cut - int(0.025 * sr))
    seg = m[lo: cut + int(0.025 * sr) + n]
    corr = np.correlate(seg, ref, mode="valid")
    cut = lo + int(np.argmax(corr))
    return cut, float(max(0.0, min(1.0, best)))


def make_loop(x, sr, cut, blend=3.0):
    """x[:cut], with its opening blended into what follows the cut (equal power), so the end runs into the start."""
    n = int(blend * sr)
    out = x[:cut].copy()
    t = np.linspace(0, np.pi / 2, n)[:, None]
    out[:n] = x[:n] * np.sin(t) + x[cut:cut + n] * np.cos(t)
    return out

# ---------------------------------------------------------------- loudness (rumble cut, levelled as heard)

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


def level_music(x, sr):
    return level(x, sr, "music/x")[0]


def save(path_base, audio, sr):
    os.makedirs(os.path.dirname(path_base), exist_ok=True)
    audio = np.ascontiguousarray(audio, dtype=np.float32)
    if "OGG" in sf.available_formats():
        path = path_base + ".ogg"
        with sf.SoundFile(path, "w", sr, audio.shape[1], format="OGG", subtype="VORBIS") as f:
            for s in range(0, len(audio), 16384):
                f.write(audio[s:s + 16384])
        if sf.info(path).frames >= len(audio) * 0.98:
            if os.path.exists(path_base + ".wav"):
                os.remove(path_base + ".wav")
            return path
        os.remove(path)
    path = path_base + ".wav"
    sf.write(path, audio, sr, subtype="PCM_16")
    return path


# ---------------------------------------------------------------- run
ap = argparse.ArgumentParser()
ap.add_argument("tracks", nargs="*", help="title camp fight boss throne (default: all)")
ap.add_argument("--candidates", type=int, default=4, help="takes to try per track (more = better pick, slower); muffled takes don't count")
args = ap.parse_args()
names = [t[0] for t in TRACKS]
bad = [t for t in args.tracks if t not in names]
if bad:
    raise SystemExit(f"Unknown track(s): {', '.join(bad)}. Choose from: {', '.join(names)}")
todo = [t for t in TRACKS if not args.tracks or t[0] in args.tracks]

import torch  # noqa: E402
from diffusers import StableAudioPipeline  # noqa: E402

if not torch.cuda.is_available():
    raise SystemExit("No graphics card found by PyTorch: stopping rather than running on the CPU.")
gpu = torch.cuda.get_device_properties(0)
print(f"Using GPU: {gpu.name}, {gpu.total_memory / 1e9:.1f} GB")
pipe = StableAudioPipeline.from_pretrained(
    "stabilityai/stable-audio-open-1.0", torch_dtype=torch.float16 if use_fp16 else torch.float32
).to("cuda")
sr = pipe.vae.sampling_rate
backup = os.path.join(HERE, "music_backup", time.strftime("%Y-%m-%d_%H%M"))

for track, prompt, drums_ok in todo:
    print(f"\n=== {track}: {args.candidates} takes ===")
    takes = []
    c = 0
    while c < args.candidates * 3 and (c < args.candidates or len(takes) < KEEP):  # keep trying if muffled takes leave too few
        c += 1
        started = time.time()
        audio = pipe(
            prompt + STYLE,
            negative_prompt=NEGATIVE + (SOFT_DRUMS if drums_ok else NO_DRUMS),
            num_inference_steps=steps,
            audio_end_in_s=47.0,
            generator=torch.Generator("cuda").manual_seed(random.randrange(2**31)),
        ).audios[0]
        x = np.squeeze(audio.detach().float().cpu().numpy())
        x = x[:, None] if x.ndim == 1 else (x.T if x.shape[0] < x.shape[1] else x)
        x = np.ascontiguousarray(x)
        if not np.isfinite(x).all() or np.abs(x).max() < 1e-4:
            print(f"  take {c}: broken or silent, skipped (set use_fp16 = False if this keeps happening)")
            continue
        s = style(x, sr)
        treble = s["bands"][3] + s["bands"][4] + s["bands"][5]
        if treble < 0.02:
            print(f"  take {c}: muffled (only {100 * treble:.1f}% of its sound above 800 Hz; the reference has about 9%), skipped")
            continue
        dist = distance(s, REFERENCE, drums_ok)
        cut, match = find_loop(x, sr)
        score = dist + 1.5 * (1 - match)
        takes.append((score, c, x, cut))
        print(f"  take {c}: {time.time() - started:.0f}s to make. Style distance {dist:.2f} "
              f"(drums {100 * s['perc']:.0f}%, {s['onsets']:.1f} notes/s), loop match {match:.2f} at {cut / sr:.1f}s, score {score:.2f}")
    takes.sort(key=lambda t: t[0])
    if not takes:
        print("  no usable takes: old music kept")
        continue
    for v in range(1, KEEP + 1):  # back up the old files once
        for ext in (".ogg", ".wav"):
            old = os.path.join(output_dir, "music", f"{track}_{v}{ext}")
            if os.path.exists(old):
                os.makedirs(backup, exist_ok=True)
                shutil.copy2(old, backup)
    for v, (score, c, x, cut) in enumerate(takes[:KEEP], 1):
        y = level_music(make_loop(x, sr, cut), sr)
        path = save(os.path.join(output_dir, "music", f"{track}_{v}"), y, sr)
        print(f"  kept take {c} as {os.path.basename(path)} ({len(y) / sr:.1f}s loop, score {score:.2f})")

print("\nDone. Old tracks are in music_backup. Tell Claude to put the new music in the online game.")
