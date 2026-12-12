#!/usr/bin/env python3
"""Turn phrase boundaries into timing.json for build.py.

Usage: python3 align.py <audio.wav> <spans.json> <timing.json>

<spans.json>: {"hook": [[start, end], ...], ...} one span per script phrase, in
source seconds (found from the pauses and checked by transcribing each block).

For every phrase this finds the speech blocks inside it (ffmpeg silencedetect),
keeps pauses up to MAX_PAUSE and cuts longer ones, and spreads the script's
words over the remaining speech by length, so captions never sit on a pause.
"""
import json
import re
import subprocess
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from content import LINES  # noqa: E402

AUDIO, SPANS, OUT = sys.argv[1:4]
MAX_PAUSE = 0.6

log = subprocess.run(["ffmpeg", "-i", AUDIO, "-af", "silencedetect=noise=-32dB:d=0.3", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
silences = list(zip(starts, ends))

spans = json.load(open(SPANS))
timing, words = {}, {}
for key, lst in spans.items():
    timing[key], words[key] = [], []
    for (s, e), (ka, _) in zip(lst, LINES[key]):
        # speech blocks inside the phrase
        blocks, cur = [], s
        for a, b in silences:
            if a > cur and b < e:
                blocks.append([cur, a])
                cur = b
        blocks.append([cur, e])
        # merge across short pauses, cut long ones
        merged = [blocks[0]]
        for a, b in blocks[1:]:
            if a - merged[-1][1] <= MAX_PAUSE:
                merged[-1][1] = b
            else:
                merged.append([a, b])
        timing[key].append([[round(a, 3), round(b, 3)] for a, b in merged])
        # words over speech time (inside merged pieces), weighted by length
        speech = [(a, b) for a, b in blocks]
        total = sum(b - a for a, b in speech)
        ws = ka.split()
        weights = [len(w) + 2 for w in ws]
        wsum = sum(weights)
        out, acc = [], 0.0
        for w, wt in zip(ws, weights):
            t, left = None, acc
            for a, b in speech:  # map speech-time offset -> source time
                if left <= b - a:
                    t = a + left
                    break
                left -= b - a
            out.append([w, round(t if t is not None else e, 3)])
            acc += total * wt / wsum
        words[key].append(out)

timing["words"] = words
json.dump(timing, open(OUT, "w"), ensure_ascii=False, indent=1)
for k, v in timing.items():
    if k != "words":
        print(k, v)
