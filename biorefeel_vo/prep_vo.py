#!/usr/bin/env python3
"""Edit the voiceover (drop false starts, cut stumbles, set pauses) and map corrected words to times.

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

# Edit list for the recording. Each piece takes audio from one Whisper chunk:
#   (chunk index, cut_start or None, cut_end or None, corrected text, gap_after, uniform)
# A None cut keeps the chunk edge plus a small pad; a number is an exact cut (no pad),
# used to remove a stumble or split a chunk to add a pause. Chunks not listed are dropped
# (false starts). "uniform" spreads word timing evenly instead of following Whisper,
# for pieces where Whisper's word times are unreliable around a cut.
# "say" spellings below are phonetic, used only to spread timing; never displayed.
PIECES = [
    (0, None, None, "ახალი სიტყვა ესთეტიკურ მედიცინაში —", 0.25, False),
    (1, None, None, "BioReFeel, CMed Aesthetics-ისგან. ეს კანის ხარისხზე ზრუნვის ახალი მიდგომაა. "
                    "მისი მიზანი კანის ღრმა დატენიანება, სტრუქტურის გაუმჯობესება და მისი ბუნებრივი "
                    "სილამაზის გამოვლენაა, ზედმეტი მოცულობის გარეშე.", 0.35, False),
    (2, None, None, "მის ფორმულაში სამი მთავარი კომპონენტია.", 0.25, False),
    (3, None, None, "80 მილიგრამი ჰიალურონის მჟავა, სამი განსხვავებული მოლეკულური წონით, "
                    "ინტენსიური დატენიანებისთვის, როგორც ზედა, ასევე ღრმა შრეებისთვის.", 0.25, False),
    (4, None, None, "ამინომჟავები, კანის სტრუქტურისა და სიმკვრივის გასაუმჯობესებლად.", 0.25, False),
    (5, None, None, "ქარვის მჟავა, კანის ბუნებრივი აღდგენითი პროცესების ხელშესაწყობად და ბზინვარებისთვის.", 0.35, False),
    (6, None, None, "შედეგი?", 0.40, False),
    (7, None, None, "მკვრივი, დატენიანებული, ბზინვარე და სიცოცხლით სავსე კანი.", 0.30, False),
    (8, None, None, "პროცედურის დასაგეგმად მომწერეთ პირად შეტყობინებაში და ერთად შევარჩიოთ "
                    "თქვენს კანზე მორგებული პროცედურა.", 0.0, False),
]
SAY = {"BioReFeel": "ბიორეფილ", "BioReFeel,": "ბიორეფილ", "Aesthetics-ისგან.": "ესთეტიქსისგან", "—": "", "…": "", "CMed": "სიმედ", "Aesthetics-ის": "ესთეტიქსის",
       "80": "ოთხმოცი"}

# Softer voice polish for a deep voice recorded close to a phone: trim sub-bass and boom
# without losing depth, ease the 3-5 kHz edge, de-ess, gentle compression.
VOICE_CHAIN = ("highpass=f=70:p=2,highpass=f=70:p=2,lowshelf=f=140:g=-3,"
               "equalizer=f=300:t=q:w=1.2:g=-1.5,equalizer=f=3200:t=q:w=1.4:g=-2.5,"
               "equalizer=f=5500:t=q:w=1.5:g=-1,deesser=i=0.4:m=0.5:f=0.5,"
               "highshelf=f=11000:g=1,lowpass=f=15000,"
               "acompressor=threshold=-22dB:ratio=2:attack=20:release=250:knee=8:makeup=2,"
               "loudnorm=I=-15:TP=-1.5:LRA=7")

PUNCT = ".,?!—:;"


def clean(w):
    return "".join(ch for ch in w if ch not in PUNCT)


def main():
    chunks = json.load(open(CHUNKS))
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, dtype=np.float32)

    pieces, words, phrases = [], [], []
    t_new = LEAD
    pieces.append(np.zeros(int(LEAD * SR), np.float32))
    for pi, (ci, ca, cb, text, gap, uniform) in enumerate(PIECES):
        ch = chunks[ci]
        a0 = ch["a"] - PRE if ca is None else ca
        b0 = ch["b"] + POST if cb is None else cb
        seg = audio[int(a0 * SR):int(b0 * SR)].copy()
        f = int(0.015 * SR)
        seg[:f] *= np.linspace(0, 1, f)
        seg[-f:] *= np.linspace(1, 0, f)
        pieces.append(seg)
        shift = t_new - a0

        # piecewise-linear char -> time map from whisper's (misspelled) words
        ww = [dict(w) for w in ch["words"] if clean(w["w"]) and a0 <= (w["s"] + w["e"]) / 2 < b0]
        if uniform or not ww:
            s0 = a0 + (0.0 if ca is not None else PRE)
            e0 = b0 - (0.0 if cb is not None else POST)
            xs, ts = np.array([0.0, 1.0]), np.array([s0, e0])
        else:
            if ca is not None:
                ww[0]["s"] = max(ww[0]["s"], a0)
            if cb is not None:
                ww[-1]["e"] = b0
            xs, ts, pos = [0.0], [max(ww[0]["s"], a0)], 0
            for w in ww:
                pos += len(clean(w["w"]))
                xs.append(pos)
                ts.append(min(max(w["e"], a0), b0))
            xs = np.array(xs) / pos
            ts = np.maximum.accumulate(np.array(ts))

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
            cw.append({"w": w, "s": round(s + shift, 3), "e": round(e + shift, 3), "chunk": pi})
        words += cw
        phrases.append({"chunk": pi, "s": cw[0]["s"], "e": cw[-1]["e"], "text": text})
        t_new += len(seg) / SR
        if gap:
            pieces.append(np.zeros(int(gap * SR), np.float32))
            t_new += gap

    vo = np.concatenate(pieces)
    raw = os.path.join(OUT, "vo_raw.f32")
    vo.astype(np.float32).tofile(raw)
    # voice polish (see VOICE_CHAIN), then Instagram loudness
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", raw,
                    "-af", VOICE_CHAIN,
                    "-ar", str(SR), os.path.join(OUT, "vo.wav")], check=True)
    os.remove(raw)
    json.dump({"duration": round(len(vo) / SR, 3), "words": words, "phrases": phrases},
              open(os.path.join(OUT, "timeline.json"), "w"), ensure_ascii=False, indent=1)
    print("voice duration", round(len(vo) / SR, 2))
    for p in phrases:
        print(f"{p['s']:6.2f}-{p['e']:6.2f}  {p['text']}")


if __name__ == "__main__":
    main()
