#!/usr/bin/env python3
"""Rough subtitle alignment: inside each pause-delimited phrase, spread the chunks over the
voiced frames in proportion to their character count (pauses inside the phrase don't count).

Usage: python3 align.py <voice.wav> <out.json>
Writes [[start, end, ka, en], ...] in voiceover time. Hand-adjust anchors in ANCHORS if needed.
"""
import json
import subprocess
import sys

import numpy as np

from vo_script import PHRASES

SR = 16000
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-f", "f32le", "-ac", "1",
                      "-ar", str(SR), "-"], capture_output=True, check=True).stdout
a = np.frombuffer(raw, dtype=np.float32)
hop = SR // 100  # 10 ms
env = np.array([np.sqrt(np.mean(a[i:i + hop] ** 2)) for i in range(0, len(a) - hop, hop)])
env_db = 20 * np.log10(env + 1e-9)

# chunk-start overrides in voiceover seconds, keyed by the Georgian chunk text
ANCHORS = {   # measured from a chunked speech-recognition pass
    "ქირურგიით და სტომატოლოგიით": 19.75,
    "სხვადასხვა ქირურგიული": 27.47,
    "ყოველთვის განსაკუთრებულია": 39.63,
}

out = []
for (p0, p1), chunks in PHRASES:
    i0, i1 = int(p0 * 100), int(p1 * 100)
    seg = env_db[i0:i1]
    voiced = (seg > np.max(seg) - 32).astype(float)
    cum = np.concatenate([[0], np.cumsum(voiced)])
    weights = [len(ka.replace(" ", "")) + 1 for ka, _ in chunks]
    tot = sum(weights)
    acc = 0
    starts = []
    for w in weights:
        target = cum[-1] * acc / tot
        k = int(np.searchsorted(cum, target))
        starts.append(p0 + k / 100)
        acc += w
    for j, (ka, en) in enumerate(chunks):
        s = ANCHORS.get(ka, starts[j])
        e = (ANCHORS.get(chunks[j + 1][0], starts[j + 1]) if j + 1 < len(chunks) else p1)
        out.append([round(s, 2), round(e, 2), ka, en])

json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
for s, e, ka, en in out:
    print(f"{s:6.2f}-{e:6.2f}  {ka}  |  {en}")
