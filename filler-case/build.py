#!/usr/bin/env python3
"""Assemble the case reel from your talking-head recording.

Usage: python3 build.py <base.mov> <timing.json> <work_dir> <output.mp4> [--silent]

<base.mov>    your recording, already tone-mapped to SDR, 30 fps, stabilised
              (same prep as the danger-zones reel, see README.md)
<timing.json> where each script phrase sits in <base.mov>, made by align.py:
              {"hook": [[start, end], ...], "case": [...], ...}  (seconds)
              optional "words": {"hook": [[[word, t], ...], ...], ...}

Pauses between phrases are cut out. During "card" segments the full-screen
case card replaces the picture and your voice keeps running underneath.
"""
import json
import os
import subprocess
import sys

import gfx
from content import CARDS, CITATION, DANGER, HANDLE, LABELS, LINES, SEGMENTS
try:
    from content import END
except ImportError:
    END = None

BASE, TIMING, WORK, OUT = sys.argv[1:5]
SILENT = "--silent" in sys.argv
os.makedirs(WORK, exist_ok=True)
W, H, FPS = gfx.W, gfx.H, gfx.FPS
PAD_IN, PAD_OUT = 0.12, 0.18  # breathing room kept around each phrase

timing = json.load(open(TIMING))
words_in = timing.get("words", {})

# ------------------------------------------------------------- timeline
# blocks: one per segment -> {kind, key, pieces: [(src_s, src_e)], out_s, out_e,
#                             phrases: [(out_s, out_e, ka, en, words)]}
blocks, t = [], 0.0
for kind, key in SEGMENTS:
    spans = timing[key]
    assert len(spans) == len(LINES[key]), f"{key}: {len(spans)} spans for {len(LINES[key])} phrases"
    b = {"kind": kind, "key": key, "pieces": [], "phrases": [], "out_s": t}
    for i, (span, (ka, en)) in enumerate(zip(spans, LINES[key])):
        # a phrase is [s, e] or a list of [s, e] pieces (long pauses cut out)
        subs = span if isinstance(span[0], list) else [span]
        pmap = []  # (src_s, src_e, out_s) per padded piece
        for j, (s, e) in enumerate(subs):
            ps = max(0.0, s - (PAD_IN if j == 0 else 0.04))
            pe = e + (PAD_OUT if j == len(subs) - 1 else 0.06)
            pmap.append((ps, pe, t))
            b["pieces"].append((ps, pe))
            t += pe - ps

        def remap(x, pmap=pmap):
            for ps, pe, o in pmap:
                if x <= pe:
                    return o + max(0.0, x - ps)
            ps, pe, o = pmap[-1]
            return o + (pe - ps)

        ws = None
        if key in words_in and i < len(words_in[key]):
            ws = [(w, remap(wt)) for w, wt in words_in[key][i]]
        b["phrases"].append((remap(subs[0][0]), remap(subs[-1][1]), ka, en, ws))
    b["out_e"] = t
    blocks.append(b)
TOTAL = t


# ------------------------------------------------------------- captions (ASS)
def ass_time(x):
    x = max(0.0, x)
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def bgr(rgb):
    r, g, b = rgb
    return f"&H00{b:02X}{g:02X}{r:02X}&"


def even_words(ka, s, e):
    """No word timings: spread words over the phrase by their length."""
    ws = ka.split()
    tot = sum(len(w) + 2 for w in ws)
    out, acc = [], s
    for w in ws:
        out.append((w, acc))
        acc += (e - s) * (len(w) + 2) / tot
    return out


def chunks(words, max_chars=22):
    """Show 2-4 words at a time, like the danger-zones reel."""
    out, cur = [], []
    for w in words:
        if cur and (sum(len(x[0]) + 1 for x in cur) + len(w[0]) > max_chars):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def caption_ass(path):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KA,Noto Sans Georgian Black,74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,6,3,2,60,60,0,1
Style: EN,Inter SemiBold,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,3.5,2,8,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []

    def col(w, active):
        k = w.strip(".,?!:;—–-\"„“").lower()
        if any(k.startswith(d) for d in DANGER):
            return gfx.RED
        return gfx.YELLOW if active else gfx.WHITE

    for b in blocks:
        if b["kind"] != "talk":
            continue  # the cards carry their own text
        for s, e, ka, en, ws in b["phrases"]:
            ws = ws or even_words(ka, s, e)
            groups = chunks(ws)
            for gi, g in enumerate(groups):
                g_end = groups[gi + 1][0][1] if gi + 1 < len(groups) else e + PAD_OUT
                for i, (w, ws_t) in enumerate(g):
                    a = ws_t
                    z = g[i + 1][1] if i + 1 < len(g) else g_end
                    if z - a < 0.02:
                        continue
                    txt = " ".join("{\\c" + bgr(col(x, j == i)) + "}" + x for j, (x, _) in enumerate(g))
                    pop = "\\fscx86\\fscy86\\t(0,110,\\fscx100\\fscy100)" if i == 0 else ""
                    ev.append(f"Dialogue: 1,{ass_time(a)},{ass_time(z)},KA,,0,0,0,,"
                              "{\\pos(%d,1505)%s}%s" % (W // 2, pop, txt))
            ev.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e + PAD_OUT)},EN,,0,0,0,,"
                      "{\\an8\\pos(%d,1562)\\fad(80,80)}%s" % (W // 2, en))
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(ev) + "\n")


# ------------------------------------------------------------- graphics
def make_graphics():
    cards, labels = {}, []
    for b in blocks:
        if b["kind"] == "card":
            p = os.path.join(WORK, f"card_{b['key']}.mp4")
            dur = b["out_e"] - b["out_s"]
            print(f"card {b['key']}: {dur:.2f}s", flush=True)
            gfx.render_card(CARDS[b["key"]], dur, p, CITATION)
            cards[b["key"]] = p
        else:
            labs = LABELS.get(b["key"], [])
            for j, lab in enumerate(labs):
                p = os.path.join(WORK, f"lab_{b['key']}_{j}.png")
                gfx.label_png(p, lab, HANDLE)
                a = b["phrases"][lab["at"]][0] - 0.05
                z = b["phrases"][labs[j + 1]["at"]][0] - 0.05 if j + 1 < len(labs) else b["out_e"]
                # a build-up step of the same list replaces the previous one without a fade
                fade_in = not (j > 0 and labs[j - 1].get("title_ka") and
                               labs[j - 1].get("title_ka") == lab.get("title_ka"))
                fade_out = j == len(labs) - 1 and lab["kind"] != "end"
                labels.append((p, max(b["out_s"], a), z, fade_in, fade_out))
    return cards, labels


# ------------------------------------------------------------- render
def main():
    ass = os.path.join(WORK, "captions.ass")
    caption_ass(ass)
    cards, labels = make_graphics()

    # end screen: frozen, blurred last frame + "save & share" card (not spoken)
    global TOTAL
    end_clip, end_dur = None, 0.0
    if END:
        end_dur = END["dur"]
        last_src = blocks[-1]["pieces"][-1][1]
        png = os.path.join(WORK, "end_frame.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, last_src - 0.05):.3f}", "-i", BASE,
                        "-frames:v", "1", png], check=True)
        end_clip = os.path.join(WORK, "end.mp4")
        print(f"end screen: {end_dur:.1f}s", flush=True)
        gfx.render_end(png, HANDLE, end_dur, end_clip)
        TOTAL += end_dur

    inputs = ["-i", BASE]
    card_idx = {}
    for k, p in cards.items():
        card_idx[k] = len(inputs) // 2
        inputs += ["-i", p]
    end_idx = None
    if end_clip:
        end_idx = len(inputs) // 2
        inputs += ["-i", end_clip]
    lab0 = len(inputs) // 2
    for p, *_ in labels:
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{TOTAL:.3f}", "-i", p]

    fc, vparts, aparts = [], [], []
    n = 0
    for b in blocks:
        for s, e in b["pieces"]:
            d = e - s
            fc.append(f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,"
                      f"afade=t=in:d=0.012,afade=t=out:st={max(0, d - 0.015):.3f}:d=0.015,"
                      f"aformat=sample_rates=48000:channel_layouts=stereo[a{n}]")
            aparts.append(f"[a{n}]")
            if b["kind"] == "talk":
                fc.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS,fps={FPS},"
                          f"scale={W}:{H},setsar=1[v{n}]")
                vparts.append(f"[v{n}]")
            n += 1
        if b["kind"] == "card":
            d = b["out_e"] - b["out_s"]
            fc.append(f"[{card_idx[b['key']]}:v]trim=0:{d:.3f},setpts=PTS-STARTPTS,fps={FPS},setsar=1[c{n}]")
            vparts.append(f"[c{n}]")
    if end_clip:
        fc.append(f"[{end_idx}:v]trim=0:{end_dur:.3f},setpts=PTS-STARTPTS,fps={FPS},setsar=1[vend]")
        vparts.append("[vend]")
        fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{end_dur:.3f},asetpts=PTS-STARTPTS[aend]")
        aparts.append("[aend]")
    fc.append("".join(vparts) + f"concat=n={len(vparts)}:v=1:a=0[vc]")
    fc.append("".join(aparts) + f"concat=n={len(aparts)}:v=0:a=1[ac]")

    last = "vc"
    for k, (p, a, z, fi, fo) in enumerate(labels):
        chain = f"[{lab0 + k}:v]format=rgba"
        if fi:
            chain += f",fade=t=in:st={a:.3f}:d=0.18:alpha=1"
        if fo:
            chain += f",fade=t=out:st={max(a, z - 0.18):.3f}:d=0.18:alpha=1"
        fc.append(chain + f"[o{k}]")
        fc.append(f"[{last}][o{k}]overlay=0:0:enable='between(t,{a:.3f},{z:.3f})'[w{k}]")
        last = f"w{k}"
    fc.append(f"[{last}]ass={ass}:fontsdir={gfx.FONTS},format=yuv420p[vout]")
    if SILENT:
        fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{TOTAL:.3f}[aout]")
        fc.append("[ac]anullsink")
    else:
        fc.append("[ac]highpass=f=85,afftdn=nf=-50:nr=8,equalizer=f=3500:t=q:w=1.2:g=2,"
                  "acompressor=threshold=-22dB:ratio=3:attack=8:release=120:makeup=4,"
                  "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[aout]")

    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", os.environ.get("PRESET", "slow"),
        "-crf", os.environ.get("CRF", "19"), "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-r", str(FPS), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{TOTAL:.3f}", OUT]
    print("rendering...", flush=True)
    subprocess.run(cmd, check=True)
    print(f"done: {OUT}  ({TOTAL:.1f}s)")


if __name__ == "__main__":
    main()
