# Sounds

Drop sound files here, named after their cue in `data/audio.json`, and the game plays them:

- cue `hit.fire` → `hit/fire.ogg`, or several takes `hit/fire_1.ogg`, `hit/fire_2.ogg`, … (one picked at random, never the same twice running)
- voice cue `voice.reaver.attack` → `voice/reaver/attack_1.ogg` … one file per line, numbered in the order of the lines in `data/voice.json`

Formats: `.ogg` (best), `.mp3`, `.wav` or `.m4a`. A cue with no file stays silent. Keep effects short and trimmed, music loops seamless, and levels even (around -16 LUFS for voices and music, peaks under -1 dB).

## Making them with Stable Audio Open

`tools/audio/make_sfx.py` has a prompt for every effect, sting, music loop and monster cry (402 files, two to four takes each) and writes them here, trimmed, faded and named, as it goes. Run it in a Python with torch, diffusers and soundfile: `python tools/audio/make_sfx.py` (`--list` to see what's missing, `--only hit swing` for some, `--force` to remake). It only makes what's missing, so delete a bad take and run it again. Untrimmed takes and the seeds go to `art/audio_raw/` (not in git). Voice lines with words aren't in it; Grimfang's howls are.
