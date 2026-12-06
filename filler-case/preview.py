#!/usr/bin/env python3
"""Make a silent layout preview before the real recording exists.

Usage: python3 preview.py <work_dir> <output.mp4>

The on-camera parts are a plain placeholder plate ("you speak here"); no old
footage is used. Phrase lengths are estimated from the script (~2.3 Georgian
words a second), so timings are approximate.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw

import gfx
from content import LINES, SEGMENTS

WORK, OUT = sys.argv[1:3]
os.makedirs(WORK, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
GAP = 0.35  # pause between phrases (cut out again by build.py)

timing, t = {}, 0.0
for _, key in SEGMENTS:
    timing[key] = []
    for ka, _ in LINES[key]:
        d = 0.35 + len(ka.split()) / 2.3
        timing[key].append([round(t, 3), round(t + d, 3)])
        t += d + GAP
need = t + 1.0
tpath = os.path.join(WORK, "timing_estimated.json")
json.dump(timing, open(tpath, "w"), ensure_ascii=False, indent=1)

# placeholder plate: grey gradient, head-and-shoulders outline, label
W, H = gfx.W, gfx.H
plate = Image.new("RGB", (W, H))
d = ImageDraw.Draw(plate)
for y in range(H):
    v = int(70 - 34 * y / H)
    d.line((0, y, W, y), fill=(v, v + 2, v + 6))
d.ellipse((W // 2 - 190, 620, W // 2 + 190, 1100), outline=(120, 124, 132), width=6)
d.rounded_rectangle((W // 2 - 400, 1130, W // 2 + 400, 1900), 260, outline=(120, 124, 132), width=6)
fk = gfx.font(gfx.F_KA_XB, 52)
fe = gfx.font(gfx.F_EN_SB, 34)
d.text((W // 2, 860), "აქ შენ ლაპარაკობ", font=fk, fill=(200, 204, 212), anchor="mm")
d.text((W // 2, 925), "YOU ON CAMERA", font=fe, fill=(150, 156, 168), anchor="mm")
ppath = os.path.join(WORK, "placeholder.png")
plate.save(ppath)

base = os.path.join(WORK, "placeholder.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", ppath,
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{need:.2f}",
                "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", base], check=True)
subprocess.run([sys.executable, os.path.join(HERE, "build.py"), base, tpath, WORK, OUT, "--silent"],
               check=True)
