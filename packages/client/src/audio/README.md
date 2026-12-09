# Sounds

Drop sound files here, named after their cue in `data/audio.json`, and the game plays them:

- cue `hit.fire` → `hit/fire.ogg`, or several takes `hit/fire_1.ogg`, `hit/fire_2.ogg`, … (one picked at random, never the same twice running)
- voice cue `voice.reaver.attack` → `voice/reaver/attack_1.ogg` … one file per line, numbered in the order of the lines in `data/voice.json`

Formats: `.ogg` (best), `.mp3`, `.wav` or `.m4a`. A cue with no file stays silent. Keep effects short and trimmed, music loops seamless, and levels even (around -16 LUFS for voices and music, peaks under -1 dB).

## Making them with Stable Audio Open

`tools/audio/make_sfx.py` lists every effect, sting, music loop and monster cry, one line per file (402 lines): the file name in the game, its length and its prompt. It writes each one here, trimmed, faded and named, so the game plays it at once. Run it in a Python with torch, diffusers and soundfile: `python tools/audio/make_sfx.py`. It skips files that already exist, so delete a bad one and run it again; edit a line's prompt to change a sound. `output_dir` at the top points at this folder on the user's PC. Voice lines with words aren't in it; Grimfang's howls are.
