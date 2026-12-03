# Banana Nana Dance — assembly

`build.py` does Step 5 of the production pack: it cuts the eight clips to the
Suno track and adds the lyric captions. It replaces the CapCut edit.

## Workflow

1. Make the song in Suno (Step 1). Save it as `assets/song.mp3`.
2. Listen through and write the second each lyric line starts into
   `song.json` → `scenes[n].start`. Set `end` to just after the last line.
3. Check the timing before spending any credits: render with test cards and your real song:

   ```bash
   python3 build.py song.json assets out/preview.mp4 --placeholders
   ```

4. Make the stills and clips (Steps 2–4). Save them as `assets/scene1.mp4` … `scene8.mp4`.
5. Render the episode:

   ```bash
   python3 build.py song.json assets out/banana_nana_dance.mp4
   ```

## What it does

- Uses each clip from its first frame and trims the end.
- Cuts snap to the 120 BPM beat grid. The hard cut into scene 6 ("Freeze") is not snapped.
- Half-second dissolves everywhere else; edit `hard_cuts` to change which scenes cut hard.
- A clip shorter than its scene is slowed by up to 20%, then holds its last frame.
- Captions: one half-line at a time, bottom third, Fredoka Bold (SIL OFL, `fonts/`).
  To time a half-line by hand, add `"lyric_times": [start1, start2]` to a scene.
- Output: 1920×1080, 30 fps, H.264 + AAC 192k, `+faststart`.

Needs `ffmpeg` and Python 3 with Pillow.
