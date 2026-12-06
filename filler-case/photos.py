#!/usr/bin/env python3
"""Lift the three clinical pictures out of the reference screen recording.

Usage: python3 photos.py <reference.mp4> <out_dir>

The pictures are the figures of Davidova P. et al., Am J Ophthalmol Case Rep
2022;26:101407 (CC BY-NC-ND 4.0). The recording holds each card perfectly still,
so one frame per card is enough. Instagram's heart / like count and the
reference's own label pills are painted out, then each picture is upscaled 2x.
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

REF, OUT = sys.argv[1:3]
os.makedirs(OUT, exist_ok=True)

# name: (time in reference, crop box in the 576x1248 frame, boxes to paint out
#        in crop coordinates)
PICS = {
    # Fig. 2: left eye, anterior segment ischaemia, one week after
    "eye": (6.0, (16, 322, 564, 676), [(488, 266, 552, 360), (0, 296, 150, 354)]),
    # Fig. 3: MRI, 9 days after (arrow = collapsed left globe)
    "mri": (9.6, (12, 322, 568, 652), [(488, 272, 556, 334)]),
    # Fig. 1: upper face two days after
    "day2": (11.8, (0, 306, 576, 700), [(0, 0, 96, 50), (502, 286, 576, 376)]),
}


def frame(t):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(t), "-i", REF, "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True).stdout
    return Image.frombytes("RGB", (576, 1248), raw)


def inpaint(img, boxes, iters=400):
    """Fill boxes by repeated diffusion from their borders (normalised blur)."""
    a = np.asarray(img).astype(np.float32)
    known = np.ones(a.shape[:2], np.float32)
    for x0, y0, x1, y1 in boxes:
        known[y0:y1, x0:x1] = 0
    fill = a * known[..., None]
    w = known.copy()
    k = np.array([1, 4, 6, 4, 1], np.float32)
    k /= k.sum()

    def blur(z):
        for ax in (0, 1):
            z = sum(np.roll(z, s - 2, axis=ax) * k[s] for s in range(5))
        return z

    cur = a.copy()
    h, wd = known.shape
    for x0, y0, x1, y1 in boxes:  # start each hole from the colour around it
        ring = a[max(0, y0 - 6):min(h, y1 + 6), max(0, x0 - 6):min(wd, x1 + 6)]
        rk = known[max(0, y0 - 6):min(h, y1 + 6), max(0, x0 - 6):min(wd, x1 + 6)]
        cur[y0:y1, x0:x1] = (ring * rk[..., None]).sum((0, 1)) / max(1, rk.sum())
    for _ in range(iters):
        num = blur(cur * 1.0)
        cur = np.where(known[..., None] > 0, a, num)
    # a touch of grain so the patch doesn't look plastic
    rng = np.random.default_rng(0)
    noise = rng.normal(0, 2.0, a.shape).astype(np.float32)
    cur = np.where(known[..., None] > 0, a, cur + noise)
    return Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8))


for name, (t, box, paint) in PICS.items():
    im = frame(t).crop(box)
    im = inpaint(im, paint)
    im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(radius=2.2, percent=70, threshold=2))
    im.save(os.path.join(OUT, f"{name}.png"))
    print(name, im.size)
