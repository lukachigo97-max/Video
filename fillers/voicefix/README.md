# Voice fix at 0:21 — "სიკვდილის კვდომა" → "ქსოვილის კვდომა"

The speaker said "სიკვდილის" instead of "ქსოვილის" (source 22.03–22.52 s).
The word is replaced in the speaker's own voice:

1. `tts.py` — Georgian TTS of the corrected phrase (Edge TTS, `ka-GE-GiorgiNeural`):
   `python3 tts.py "შეიძლება იყოს ქსოვილის კვდომა, ანუ ნეკროზი" ka-GE-GiorgiNeural "+10%" phrase.mp3`
2. `knnvc.py` — kNN-VC voice conversion (ONNX models from Hugging Face `voiceclonnx/knn-vc`),
   using the speaker's own 2 min of speech as the matching set (wrong word excluded):
   `python3 knnvc.py <model_dir> phrase16k.wav audio16k.wav phrase_conv.wav`
   Note: the vocoder output is 12.8 kHz (256 samples per 20 ms frame), not 16 kHz.
3. `patch.py` — splices it in: resample to 44.1 kHz, fit to the 0.49 s slot, rebuild the
   >6 kHz "s" hiss from the speaker's own "ს", match loudness, 12 ms crossfades at the
   joins, and transplant the speaker's real "ქს" (from "ქსელია", 8.99–9.15 s) onto the
   word onset:
   `python3 patch.py orig44.wav phrase_conv.wav patched44.wav preview.wav`
4. Re-mux `patched44.wav` into the stabilised base and run `../build.py`.

`before_after_0m20s.m4a` — original sentence, short gap, fixed sentence.
