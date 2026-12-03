# Car horn over the 0:21 slip

The speaker said "სიკვდილის" instead of "ქსოვილის" (source 21.98–22.53 s). The voice-converted
replacement (see `../voicefix/`) didn't sound natural, so the word is masked instead:

- `honk.py` synthesises a dual-tone car horn (412 + 517 Hz, buzzy saturated tone, short street
  reflections, softened highs), starts it at 21.90 s for
  0.60 s, and mutes the wrong word completely; the horn is faint (about a quarter of the voice level) and muffled, like a car further down the street. Audio from 22.52 s onward ("კვდომა…")
  is untouched.
- The caption still reads "ქსოვილის კვდომა".

Usage: `python3 honk.py orig44.wav honked44.wav preview.wav`, then re-mux `honked44.wav` into the
stabilised base and run `../build.py`.

`before_after_0m20s.m4a` — original sentence, short gap, version with the horn.
