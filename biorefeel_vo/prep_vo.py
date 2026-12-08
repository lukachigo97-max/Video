#!/usr/bin/env python3
"""Tighten the voiceover's pauses and map corrected (properly spelled) words to times.

Usage: python3 prep_vo.py <voice.m4a> <whisper_chunks.json> <out_dir>
Writes <out_dir>/vo.wav (48 kHz mono, processed) and <out_dir>/timeline.json.
"""
import json
import os
import subprocess
import sys

import numpy as np

SRC, CHUNKS, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)
SR = 48000
LEAD = 0.20        # voice starts this long after the video starts
PRE, POST = 0.12, 0.12

# Corrected words per pause-separated chunk. "say" is a phonetic spelling used only to
# spread timing across Latin brand names; it is never displayed.
# Gap = silence kept AFTER the chunk (seconds).
CHUNK_WORDS = [
    ("გსურთ ბზინვარე, დატენიანებული და გაჯანსაღებული კანი ახალი წლისთვის? მაშინ უყურეთ ამ ვიდეოს ბოლომდე!", 0.22),
    ("BioReFeel — ახალი, უნიკალური პროდუქტი CMed Aesthetics-ისგან.", 0.22),
    ("ასი მილიგრამი ჰიალურონის მჟავა, სამი სხვადასხვა მოლეკულური წონით, ატენიანებს კანს, როგორც ზედაპირულ, ისე ღრმა შრეებში.", 0.24),
    ("ამინომჟავები კი აუმჯობესებენ კანს სტრუქტურულად და ამკვრივებენ.", 0.26),
    ("ქარვის მჟავა", 0.26),
    ("უჯრედულ დონეზე აღადგენს ქსოვილებს და მათ ახალ სიცოცხლეს ანიჭებს.", 0.24),
    ("შედეგი?", 0.42),
    ("ღრმა დატენიანება, მკვრივი კანი და, რაც მთავარია, ბზინვარე, გაახალგაზრდავებული იერი", 0.20),
    ("ზედმეტი მოცულობის გარეშე.", 0.30),
    ("თუ გსურთ ამ პროდუქტით", 0.14),
    ("პროცედურის ჩატარება,", 0.22),
    ("მომწერეთ პირად შეტყობინებაში.", 0.22),
    ("ჩავატაროთ ონლაინ ან პირისპირ კონსულტაცია და ერთად დავგეგმოთ თქვენი პროცედურა.", 0.0),
]
SAY = {"BioReFeel": "ბიორეფილ", "—": "", "CMed": "სიმედ", "Aesthetics-ისგან.": "ესთეტიქსისგან"}

PUNCT = ".,?!—:;"


def clean(w):
    return "".join(ch for ch in w if ch not in PUNCT)


def main():
    chunks = json.load(open(CHUNKS))
    assert len(chunks) == len(CHUNK_WORDS)
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, dtype=np.float32)

    pieces, words, phrases = [], [], []
    t_new = LEAD
    pieces.append(np.zeros(int(LEAD * SR), np.float32))
    for ci, (ch, (text, gap)) in enumerate(zip(chunks, CHUNK_WORDS)):
        a0, b0 = ch["a"] - PRE, ch["b"] + POST
        seg = audio[int(a0 * SR):int(b0 * SR)].copy()
        f = int(0.015 * SR)
        seg[:f] *= np.linspace(0, 1, f)
        seg[-f:] *= np.linspace(1, 0, f)
        pieces.append(seg)
        shift = t_new - a0

        # piecewise-linear char -> time map from whisper's (misspelled) words
        ww = [w for w in ch["words"] if clean(w["w"])]
        xs, ts, pos = [0.0], [max(ww[0]["s"], a0)], 0
        for w in ww:
            n = len(clean(w["w"]))
            pos += n
            xs.append(pos)
            ts.append(min(w["e"], b0))
        xs = np.array(xs) / pos
        ts = np.array(ts)

        disp = text.split()
        lens = [len(clean(SAY.get(w, w))) for w in disp]
        tot = sum(lens)
        acc = 0
        cw = []
        for w, n in zip(disp, lens):
            if n == 0:
                continue
            s = float(np.interp(acc / tot, xs, ts))
            e = float(np.interp((acc + n) / tot, xs, ts))
            acc += n
            cw.append({"w": w, "s": round(s + shift, 3), "e": round(e + shift, 3), "chunk": ci})
        words += cw
        phrases.append({"chunk": ci, "s": cw[0]["s"], "e": cw[-1]["e"], "text": text})
        t_new += len(seg) / SR
        if gap:
            pieces.append(np.zeros(int(gap * SR), np.float32))
            t_new += gap

    vo = np.concatenate(pieces)
    raw = os.path.join(OUT, "vo_raw.f32")
    vo.astype(np.float32).tofile(raw)
    # voice polish: low cut, gentle presence lift, compression, Instagram loudness
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", raw,
                    "-af", "highpass=f=75,equalizer=f=3500:t=q:w=1.2:g=2,equalizer=f=250:t=q:w=1:g=-1.5,"
                    "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2,"
                    "loudnorm=I=-15:TP=-1.5:LRA=7",
                    "-ar", str(SR), os.path.join(OUT, "vo.wav")], check=True)
    os.remove(raw)
    json.dump({"duration": round(len(vo) / SR, 3), "words": words, "phrases": phrases},
              open(os.path.join(OUT, "timeline.json"), "w"), ensure_ascii=False, indent=1)
    print("voice duration", round(len(vo) / SR, 2))
    for p in phrases:
        print(f"{p['s']:6.2f}-{p['e']:6.2f}  {p['text']}")


if __name__ == "__main__":
    main()
