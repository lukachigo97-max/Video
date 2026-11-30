#!/usr/bin/env python3
"""Frame-by-frame colour consistency check for a rendered reel.

Usage: python3 colorcheck.py <video.mp4> <selfie_multiclass.tflite>
Prints skin tone (face pixels, g/r and b/r) and wall neutrality (b/r) per 4 s block
and overall spread. Consistent footage: skin g/r sd < 0.03, wall b/r close to 1.00.
"""
import os
import subprocess
import sys

import numpy as np

video, model = sys.argv[1], sys.argv[2]
sys.argv = ["x", ".", "/tmp/colorcheck_work", "/dev/null"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as B  # noqa: E402

seg = B.Segmenter(model)
w, h = 432, 768
p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-vf",
                      f"scale={w}:{h}:in_color_matrix=bt709:in_range=tv,format=rgb24", "-f", "rawvideo", "-"],
                     stdout=subprocess.PIPE)
rows, f = [], 0
low = np.zeros(h * w, bool)
low[(h // 3) * w:] = True  # captions live in the top third
while True:
    b = p.stdout.read(w * h * 3)
    if len(b) < w * h * 3:
        break
    if f % 2 == 0:
        small, cls = seg.classes(np.frombuffer(b, np.uint8).reshape(h, w, 3))
        a, c = small.reshape(-1, 3).astype(float), cls.reshape(-1)
        sk = a[(c == 3) & (a[:, 0] > a[:, 1]) & (a[:, 1] > a[:, 2])]
        wl = a[(c == 0) & low & (a.sum(1) > 420) & ((a.max(1) - a.min(1)) < 35)]
        rows.append([f, *(np.median(sk, 0) if len(sk) > 300 else [np.nan] * 3),
                     *(np.median(wl, 0) if len(wl) > 300 else [np.nan] * 3)])
    f += 1
r = np.array(rows, float)
t = r[:, 0] / 30
sgr, sbr, wbr = r[:, 2] / r[:, 1], r[:, 3] / r[:, 1], r[:, 6] / r[:, 4]
sy = r[:, 1:4] @ B.LUMA
for lo in range(0, int(t.max()) + 1, 4):
    m = (t >= lo) & (t < lo + 4)
    print(f"{lo:3d}-{lo + 4:3d}s  skin g/r {np.nanmean(sgr[m]):.3f} b/r {np.nanmean(sbr[m]):.3f} "
          f"luma {np.nanmean(sy[m]):5.1f}   wall b/r {np.nanmean(wbr[m]):.3f}")
print(f"skin g/r mean {np.nanmean(sgr):.3f} sd {np.nanstd(sgr):.3f} | skin b/r sd {np.nanstd(sbr):.3f} | "
      f"wall b/r mean {np.nanmean(wbr):.3f} sd {np.nanstd(wbr):.3f}")
