# OR cinema reels

Four silent, full-screen 9:16 (1080×1920) Instagram reels built from OR footage and photos:

| file | grade | opening |
|---|---|---|
| `reel1_action_teal.mp4` | teal | the glove goes on, zoom-through, pull back and tilt up to his face |
| `reel2_action_bw.mp4` | black & white | slow push into a front portrait |
| `reel3_action_teal.mp4` | teal | the surgical lamp flickers on |
| `reel4_mix_cool.mp4` | cool | video clips only, no photos: the lamp switches on in slow motion |

No text and no music: the song is added in Instagram. Cuts sit on a 0.5 s grid, so a 120 BPM track started at 0 lands on them.

## Pipeline (`cine.py`)

1. **Decode:** ffmpeg crops and scales only the region a shot needs (BT.709, 16-bit). Decoded frames go to a disk-backed array, not RAM.
2. **Retiming:** RIFE v4.9 frame interpolation (ONNX) for slow motion and smooth speed ramps (fast, then slow). 60 fps clips are slowed natively.
3. **Camera:** a keyframed path (monotone cubic) for position and zoom, plus roll, decaying impact shake, handheld drift and optional stabilisation.
4. **Photos:** a Depth Anything V2 depth map drives a 2.5D parallax move that follows the push or the pull-back.
5. **Privacy:** graphic areas (incisions, open field), a wall monitor and small screens are blurred, using keyframed ellipses in `reels.py`.
6. **Grade:** per-shot white balance and exposure to a common key, then one look per reel. Exposure keyframes create the lamp switching on and off.
   - Teal: lifted slate-teal blacks, soft highlight ceiling, low saturation, blues pulled to teal, warm muted skin.
   - Black & white: a channel mix that lifts skin against blue scrubs.
   - Cool: darker, with deep blue-black shadows and muted skin. Lamps that clip in the source stay bright white while the rest is exposed down, and thin blue anamorphic streaks run off them. Streaks are turned off, or kept faint, in close-ups where they would cross his face.
7. **Transitions:**
   - zoom-through: radial blur, then the next shot grows in from mirrored edges
   - whip pan: motion blur
   - light flash: overexposure to white
   - dip to black

   Each half of a transition is rendered inside its own shot, so shots render independently.
8. **Finish:** halation, bloom, anamorphic streaks (cool look), vignette and luminance-shaped film grain, then H.264 High with BT.709 tags, CRF 18 `-tune grain`.
9. **Assembly:** shots render in parallel worker processes, one H.264 segment each. The segments are joined without re-encoding and a silent AAC track is added. Unchanged segments are reused on the next run.

## Run

Models (Hugging Face):
- `FuryTMP/RIFE_v4.9`: `rife_v4.9.onnx`
- `onnx-community/depth-anything-v2-base`: `onnx/model.onnx`, saved as `depth_v2_base.onnx`

```
python3 -I render.py --footage FOOTAGE_DIR --models MODELS_DIR --cache CACHE_DIR --out OUT_DIR --preview   # contact sheets
python3 -I render.py --footage FOOTAGE_DIR --models MODELS_DIR --cache CACHE_DIR --out OUT_DIR --reels 1,2,3,4
python3 -I render.py ... --reels 1 --only 1,2      # render just some shots
python3 -I qa.py OUT_DIR/*.mp4
```

A reel takes roughly 10–15 minutes on 4 CPU cores, mostly for frame interpolation.

The footage and renders are not in git, for patient privacy. File names are listed in `reels.py`.
