#!/usr/bin/env python3
"""Make the before/after panel stills (1000x740) for build_results.py.

Each pair is a single frame at the peak of the same expression, before and after,
cropped so the face is about the same size in both panels. After frames get the
studio background from bgswap.py (background only; the face is not retouched).

Usage: python3 make_ba_stills.py <upload_dir> <modnet.onnx> <work_dir>
Writes botox/after/ba<n>_before.png and ba<n>_after.png.
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

import bgswap

UP, MODEL, WORK = sys.argv[1:4]
HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.join(HERE, "after")
PW, PH = 1000, 740
bgswap.load(MODEL)


def up(prefix):
    return os.path.join(UP, next(f for f in os.listdir(UP) if f.startswith(prefix)))


def frame(path, t):
    out = os.path.join(WORK, "f_%s_%.2f.png" % (os.path.basename(path)[:8], t))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", path, "-frames:v", "1", out],
                   check=True)
    return Image.open(out).convert("RGB")


def studio(im):
    rgb = np.asarray(im)
    return Image.fromarray(bgswap.composite(rgb, bgswap.keep_largest(bgswap.matte(rgb))))


def panel(im, cx, y0, cw):
    """crop a PW:PH window of width cw, centred on cx, top at y0, and scale to the panel"""
    ch = cw * PH / PW
    x0 = min(max(0, cx - cw / 2), im.width - cw)
    y0 = min(max(0, y0), im.height - ch)
    return im.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((PW, PH), Image.LANCZOS)


# (before clip, time, cx, y0, crop w) , (after source, time or None, cx, y0, crop w)
PAIRS = [
    # forehead: brows raised hard -> brows raised, forehead stays smooth
    (("8ce1c483", 2.0, 627, 0, 973), ("9337738b", 1.5, 416, 0, 610)),
    # frown: full frown -> trying to frown, smooth between the brows
    (("b777e38f", 2.25, 547, 0, 973), ("9337738b", 3.2, 410, 0, 610)),
    # crow's feet: hard squint (side) -> hard squint (side)
    (("f26c397d", 0.5, 650, 80, 820), ("e1f32547", 1.25, 360, 100, 520)),
    # chin: pucker -> pucker (after photo already on the studio background)
    (("9c8e9d13", 2.5, 640, 0, 973), ("photo_chin.png", None, 580, 290, 900)),
]

for n, (b, a) in enumerate(PAIRS):
    bi = frame(up(b[0]), b[1])
    panel(bi, *b[2:]).save(os.path.join(OUTD, f"ba{n}_before.png"))
    if a[1] is None:
        ai = Image.open(os.path.join(OUTD, a[0])).convert("RGB")
    else:
        ai = studio(frame(up(a[0]), a[1]))
    panel(ai, *a[2:]).save(os.path.join(OUTD, f"ba{n}_after.png"))
    print("pair", n, "done")
