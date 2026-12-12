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

log = subprocess.run(["ffmpeg", "-i", AUDIO, "-af", "silencedetect=noise=-42dB:d=0.3", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
silences = list(zip(starts, ends))

# --whisper: refine word times with faster-whisper (large-v3) run per phrase,
# prompted with the script text, matched to the script words by spelling.
MODEL = None
if "--whisper" in sys.argv:
    import difflib
    import wave

    import numpy as np
    from faster_whisper import WhisperModel
    with wave.open(AUDIO) as w:
        PCM = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    MODEL = WhisperModel("large-v3", device="cpu", compute_type="int8")

    def norm(x):
        return "".join(c for c in x.lower() if c.isalnum())

    def refine(est, s, e, ka):
        a0 = max(0.0, s - 0.15)
        segs, _ = MODEL.transcribe(PCM[int(a0 * 16000):int((e + 0.15) * 16000)], language="ka",
                                   beam_size=8, word_timestamps=True, initial_prompt=ka,
                                   condition_on_previous_text=False)
        rec = [(norm(w.word), a0 + w.start) for sg in segs for w in sg.words if norm(w.word)]
        sw = [norm(w) for w, _ in est]
        n, m = len(sw), len(rec)
        # monotonic alignment maximising spelling similarity (skips allowed)
        sim = [[difflib.SequenceMatcher(None, sw[i], rec[j][0]).ratio() for j in range(m)] for i in range(n)]
        best = [[0.0] * (m + 1) for _ in range(n + 1)]
        for i in range(n - 1, -1, -1):
            for j in range(m - 1, -1, -1):
                take = sim[i][j] + best[i + 1][j + 1] if sim[i][j] >= 0.55 else -1
                best[i][j] = max(take, best[i + 1][j], best[i][j + 1])
        anchors, i, j = {}, 0, 0
        while i < n and j < m:
            if sim[i][j] >= 0.55 and best[i][j] == sim[i][j] + best[i + 1][j + 1]:
                anchors[i] = rec[j][1]
                i, j = i + 1, j + 1
            elif best[i][j] == best[i + 1][j]:
                i += 1
            else:
                j += 1
        # keep anchors strictly increasing, then interpolate the rest by the estimate
        last, clean = -1.0, {}
        for k in sorted(anchors):
            if anchors[k] > last + 0.05:
                clean[k] = anchors[k]
                last = anchors[k]
        pts = [(-1, s, s)] + [(k, est[k][1], clean[k]) for k in sorted(clean)] + [(n, e, e)]
        out = []
        for k, (w, t) in enumerate(est):
            if k in clean:
                out.append([w, round(clean[k], 3)])
                continue
            lo = max(p for p in pts if p[0] < k)
            hi = min(p for p in pts if p[0] > k)
            f = (t - lo[1]) / max(1e-6, hi[1] - lo[1])
            out.append([w, round(lo[2] + f * (hi[2] - lo[2]), 3)])
        print(f"  {len(clean)}/{n} words anchored: {ka[:40]}…", flush=True)
        return out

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
        merged = [list(blocks[0])]
        for a, b in blocks[1:]:
            if a - merged[-1][1] <= MAX_PAUSE:
                merged[-1][1] = b
            else:
                merged.append([a, b])  # new list, blocks stay untouched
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
        if MODEL is not None:
            out = refine(out, s, e, ka)
        words[key].append(out)

timing["words"] = words
json.dump(timing, open(OUT, "w"), ensure_ascii=False, indent=1)
for k, v in timing.items():
    if k != "words":
        print(k, v)
