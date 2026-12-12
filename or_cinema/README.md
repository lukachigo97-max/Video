# OR cinema reels

Three silent 1080×1920 Instagram reels built from OR footage and photos:

| file | layout | grade |
|---|---|---|
| `reel1_widescreen_teal.mp4` | 2:1 band, black above and below | teal |
| `reel2_widescreen_bw.mp4` | 2:1 band | black & white |
| `reel3_fullscreen_teal.mp4` | full 9:16 | teal |

No text and no music: the song is added in Instagram. Cuts fall on whole seconds, so any slow 60 or 120 BPM track sits on them.

## Pipeline (`cine.py`)

1. **Decode:** ffmpeg crops and scales only the region a shot needs (BT.709, 16-bit).
2. **Slow motion:** RIFE v4.9 frame interpolation (ONNX). 60 fps clips are slowed natively.
3. **Camera:** sub-pixel push-ins and drifts, plus optional stabilisation that smooths the handheld path.
4. **Photos:** a Depth Anything V2 depth map drives a 2.5D parallax move.
5. **Privacy:** graphic areas (incisions, open field) and a wall monitor are blurred, using keyframed ellipses in `reels.py`.
6. **Grade:** per-shot white balance and exposure to a common key, then one look per reel.
   - Teal: lifted slate-teal blacks, soft highlight ceiling, low saturation, blues pulled to teal, warm muted skin.
   - Black & white: a channel mix that lifts skin against blue scrubs.
7. **Finish:** halation, bloom, vignette and luminance-shaped film grain, then H.264 High with BT.709 tags, CRF 18 `-tune grain`, and a silent AAC track.

## Run

Models (Hugging Face):
- `FuryTMP/RIFE_v4.9`: `rife_v4.9.onnx`
- `onnx-community/depth-anything-v2-base`: `onnx/model.onnx`, saved as `depth_v2_base.onnx`

```
python3 -I render.py --footage FOOTAGE_DIR --models MODELS_DIR --cache CACHE_DIR --out OUT_DIR --preview   # contact sheets
python3 -I render.py --footage FOOTAGE_DIR --models MODELS_DIR --cache CACHE_DIR --out OUT_DIR --reels 1,2,3
python3 -I qa.py OUT_DIR/*.mp4
```

The footage and renders are not in git, for patient privacy. File names are listed in `reels.py`.
