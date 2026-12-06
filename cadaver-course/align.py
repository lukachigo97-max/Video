#!/usr/bin/env python3
"""Subtitle alignment for a voiceover take.

Fixed points are each phrase's start/end (pauses) and the measured chunk anchors for the take
(vo_script.TAKES). Between two fixed points, the chunks are spread over the voiced frames in
proportion to their character count.

Usage: python3 align.py <take name> <voice.wav> <out.json>
Writes [[start, end, ka, en], ...] in seconds of that recording.
"""
import json
import subprocess
import sys

import numpy as np

from vo_script import PHRASES, TAKES

TAKE, WAV, OUT = sys.argv[1:4]
times, anchors = TAKES[TAKE]["phrases"], TAKES[TAKE]["anchors"]

SR = 16000
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", WAV, "-f", "f32le", "-ac", "1",
                      "-ar", str(SR), "-"], capture_output=True, check=True).stdout
a = np.frombuffer(raw, dtype=np.float32)
hop = SR // 100  # 10 ms
env_db = 20 * np.log10(np.array([np.sqrt(np.mean(a[i:i + hop] ** 2))
                                 for i in range(0, len(a) - hop, hop)]) + 1e-9)


def spread(t0, t1, chunks, ref):
    """Start times for chunks laid out between t0 and t1 by character count over voiced time."""
    seg = env_db[int(t0 * 100):max(int(t1 * 100), int(t0 * 100) + 1)]
    voiced = (seg > ref - 32).astype(float)
    cum = np.concatenate([[0], np.cumsum(voiced)])
    w = [len(ka.replace(" ", "")) + 1 for ka, _ in chunks]
    starts, acc = [], 0
    for x in w:
        starts.append(t0 + int(np.searchsorted(cum, cum[-1] * acc / sum(w))) / 100)
        acc += x
    return starts


out = []
for (p0, p1), (_, chunks) in zip(times, PHRASES):
    ref = env_db[int(p0 * 100):int(p1 * 100)].max()
    fixed = [0] + [j for j, (ka, _) in enumerate(chunks) if ka in anchors and j > 0]
    starts = [None] * len(chunks)
    for n, j0 in enumerate(fixed):
        j1 = fixed[n + 1] if n + 1 < len(fixed) else len(chunks)
        t0 = p0 if j0 == 0 and chunks[0][0] not in anchors else anchors.get(chunks[j0][0], p0)
        t1 = anchors[chunks[j1][0]] if j1 < len(chunks) else p1
        starts[j0:j1] = spread(t0, t1, chunks[j0:j1], ref)
    for j, (ka, en) in enumerate(chunks):
        e = starts[j + 1] if j + 1 < len(chunks) else p1
        out.append([round(starts[j], 2), round(e, 2), ka, en])

json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
for s, e, ka, en in out:
    print(f"{s:6.2f}-{e:6.2f}  {ka}  |  {en}")
