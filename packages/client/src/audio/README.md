# Sounds

Drop sound files here, named after their cue in `data/audio.json`, and the game plays them:

- cue `hit.fire` → `hit/fire.ogg`, or several takes `hit/fire_1.ogg`, `hit/fire_2.ogg`, … (one picked at random, never the same twice running)
- voice cue `voice.reaver.attack` → `voice/reaver/attack_1.ogg` … one file per line, numbered in the order of the lines in `data/voice.json`

Formats: `.ogg` (best), `.mp3`, `.wav` or `.m4a`. A cue with no file stays silent. Keep effects short and trimmed, music loops seamless, and levels even (around -16 LUFS for voices and music, peaks under -1 dB).
