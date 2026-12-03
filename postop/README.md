# Post-surgery Do's & Don'ts reel (editorial style)

The style follows the client's reference reel:

- Giant cream condensed caps (Georgian Mtavruli, squashed) with small slanted serif words tucked into them, one phrase at a time, timed to the speech.
- The big word sits **behind the speaker's head**. MediaPipe person segmentation runs on every frame.
- Hand-drawn arrows point at the b-roll. A strike-through crosses out the "don'ts" (nicotine, alcohol, heavy load, sun): white on red type, red on cream.
- Natural, consistent colour. HDR clips are tone-mapped to SDR, and every conversion uses BT.709. Each talking clip then gets its own 3D LUT that matches it to one reference look (the SDR white-room takes):
  1. segmentation splits frames into skin, scrubs, T-shirt, hair and wall;
  2. luminance quantiles of each region are paired with the reference, so tone and colour match together;
  3. a regularised cubic colour polynomial is fitted to the pairs and baked into a `.cube` LUT.

  B-roll gets a gentle generic version of the same correction. `colorcheck.py` verifies colour frame by frame.
- Small words always sit above the big word, never over the face. The don'ts section uses red type.
- Pauses are trimmed into jump cuts that alternate wide and punched-in framing. A slow push-in runs on every shot, and the whole video plays at 1.08× with pitch preserved.
- Clean sound design: soft synthesized whooshes only on section changes and b-roll cuts. Caption pops are off (`SFX_POPS`). The voice is cleaned up and normalized to about −14 LUFS.

## Build

```bash
# 1. proxies: 1080x1920 @ 30 fps, SDR BT.709, named after the original clip.
#    iPhone .mov clips are HDR (HLG / BT.2020). They MUST be tone-mapped, or the
#    picture turns flat and yellowish.
TM="zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,"
for f in raw/*.{mov,mp4}; do
  trc=$(ffprobe -v error -select_streams v:0 -show_entries stream=color_transfer -of csv=p=0 "$f")
  [ "$trc" = "arib-std-b67" ] && CV="$TM" || CV=""
  ffmpeg -i "$f" -map 0:v:0 -map 0:a:0? \
    -vf "${CV}scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p" \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
    -c:v libx264 -crf 14 -c:a aac -ar 48000 -ac 2 "proxy/$(basename "${f%.*}").mp4"
done

# 2. segmentation model (MediaPipe selfie multiclass)
curl -L -o selfie_multiclass.tflite \
  https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite

# 3. render  (needs: ffmpeg, numpy, pillow, mediapipe, libegl1)
python3 build.py proxy work out.mp4 --seg-model selfie_multiclass.tflite
```

## Editing captions

Everything lives in `SECTIONS` at the top of `build.py`. Times are in seconds of the **source clip**.

```python
(2.38, 4.46, [("s", "თუ გაიკეთეთ"), ("b", "ᲞᲚᲐᲡᲢᲘᲙᲣᲠᲘ"), ("s2", "ოპერაცია")], dict(behind=True))
```

- `s`: small serif line above the big word.
- `b`: big word (use Mtavruli capitals).
- `n`: big number.
- `s2`: second small line, right-aligned, also above the big word.
- `behind=True`: the big word goes behind the head.
- `strike=True`: red strike-through.
- `arrow=(x0, y0, x1, y1, bend)`: arrow drawn in frame pixels.

Fonts are in `../fonts`: Anton, Noto Sans/Serif Georgian and Playfair Display, all under the SIL OFL.
