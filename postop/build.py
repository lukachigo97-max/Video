#!/usr/bin/env python3
"""Post-surgery Do's & Don'ts reel, editorial "magazine" style.

Style (from the reference the client liked):
  * giant cream condensed caps + small slanted serif words, one phrase at a time
  * the big word sits BEHIND the speaker's head (person segmentation)
  * hand-drawn arrows pointing at b-roll, strike-through on the "don'ts"
  * warm, low-key film grade with grain and a darkened top
  * silence-trimmed jump cuts that alternate wide / punched-in framing

Usage: python3 build.py <proxy_dir> <work_dir> <out.mp4> [--seg-model path.tflite]
<proxy_dir> holds the clips scaled to 1080x1920 @ 30 fps (see README.md).
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "fonts")
PROXY, WORK, OUT = sys.argv[1:4]
SEG_MODEL = sys.argv[sys.argv.index("--seg-model") + 1] if "--seg-model" in sys.argv else None
os.makedirs(WORK, exist_ok=True)

W, H, FPS = 1080, 1920, 30
SPEED = 1.08          # gentle pace-up, pitch preserved
SR = 48000
CREAM = (244, 236, 206)
SFX_POPS = False      # caption "pop" sounds; off for a cleaner, more professional mix
RED = (226, 38, 32)
ZOOMS = (1.0, 1.13)   # alternate framing on every jump cut

# ------------------------------------------------------------------ edit
# Each section: clip, kept source ranges, captions and b-roll, all in SOURCE seconds.
# Caption lines: ("s", small slanted serif) ("b", big caps) ("n", big number)
#                ("s2", small serif under the big word, right aligned)
# opts: behind=True puts the big word behind the speaker, strike=True crosses it out,
#       arrow=(x0, y0, x1, y1, bend) draws a hand-drawn arrow in frame pixels.
CLIP = {
    "hook": "IMG_7546",
    "do1": "fa610992-233e-4b59-9d15-c05cd8afe2bd",
    "do2": "IMG_7559",
    "do3": "VIDEO-2026-11-30-13-35-12",
    "turn": "IMG_7568",
    "dont1": "IMG_7571",
    "dont2": "8f2c3392-dab2-4a05-ae9b-33e48901f6f6",
    "dont3": "4efe93a6-d585-465f-b8d7-fa4615cdd8f1",
    "bonus": "119f8d96-8b06-44d5-b249-cdfc63d0f962",
}
B = True
SECTIONS = [
    dict(clip=CLIP["hook"], ranges=[(2.25, 9.62)], captions=[
        (2.38, 4.46, [("s", "თუ გაიკეთეთ"), ("b", "ᲞᲚᲐᲡᲢᲘᲙᲣᲠᲘ"), ("s2", "ოპერაცია")], dict(behind=B)),
        (4.46, 6.16, [("s", "რამოდენიმე"), ("b", "ᲠᲩᲔᲕᲐ")], dict(behind=B)),
        (6.16, 7.44, [("s", "როგორ"), ("b", "ᲣᲜᲓᲐ"), ("s2", "მოიქცეთ")], dict(behind=B)),
        (7.44, 8.50, [("s", "და როგორ"), ("b", "ᲐᲠ ᲣᲜᲓᲐ")], dict(behind=B)),
        (8.50, 9.62, [("s", "ოპერაციის"), ("b", "ᲨᲔᲛᲓᲔᲒ")], dict(behind=B)),
    ], broll=[]),
    dict(clip=CLIP["do1"], ranges=[(1.25, 10.85)], captions=[
        (1.33, 2.55, [("s", "პირველი"), ("n", "01")], dict(behind=B, whoosh=True)),
        (2.63, 4.50, [("s", "იყავით მსუბუქად"), ("b", "ᲐᲥᲢᲘᲣᲠᲘ")], dict(behind=B)),
        (4.55, 6.35, [("s", "მოკლე"), ("b", "ᲡᲔᲘᲠᲜᲝᲑᲐ")], dict(arrow=(330, 800, 500, 1080, -0.35))),
        (6.35, 9.10, [("s", "ეხმარება"), ("b", "ᲠᲔᲐᲑᲘᲚᲘᲢᲐᲪᲘᲐᲡ")], dict(behind=B)),
        (9.17, 10.85, [("s", "არაფერი"), ("b", "ᲘᲜᲢᲔᲜᲡᲘᲣᲠᲘ")], dict(behind=B, strike=True)),
    ], broll=[(4.50, 8.19, "IMG_0981", 2.35)]),
    dict(clip=CLIP["do2"], ranges=[(1.05, 9.15)], captions=[
        (1.14, 2.40, [("s", "მეორე"), ("n", "02")], dict(behind=B, whoosh=True)),
        (2.42, 4.05, [("s", "მოუარეთ"), ("b", "ᲭᲠᲘᲚᲝᲑᲐᲡ")], dict(behind=B)),
        (4.10, 6.60, [("s", "აკონტროლეთ და"), ("b", "ᲓᲐᲐᲛᲣᲨᲐᲕᲔᲗ")], dict(arrow=(780, 760, 640, 1080, 0.35))),
        (6.80, 9.15, [("s", "როგორც თქვენი"), ("b", "ᲥᲘᲠᲣᲠᲒᲘ"), ("s2", "გირჩევთ")], dict(behind=B)),
    ], broll=[(4.10, 6.60, "IMG_7592", 3.0)]),
    dict(clip=CLIP["do3"], ranges=[(1.45, 19.80)], captions=[
        (1.52, 2.90, [("s", "მესამე"), ("n", "03")], dict(behind=B, whoosh=True)),
        (2.94, 4.22, [("s", "ჩემი"), ("b", "ᲠᲔᲙᲝᲛᲔᲜᲓᲐᲪᲘᲐ")], dict(behind=B)),
        (6.12, 9.04, [("s", "აუცილებელია"), ("b", "ᲛᲐᲡᲐᲟᲘ")], dict(behind=B)),
        (9.04, 10.42, [("s", "ეს იქნება"), ("b", "ᲚᲘᲛᲤᲝᲛᲐᲡᲐᲟᲘ")], dict(behind=B)),
        (10.42, 11.80, [("s", "როგორც"), ("b", "ᲐᲞᲐᲠᲐᲢᲣᲠᲣᲚᲘ")], dict(behind=B)),
        (11.80, 12.80, [("s", "ასევე"), ("b", "ᲮᲔᲚᲘᲗ")], dict(arrow=(300, 820, 470, 1120, -0.35))),
        (12.88, 16.90, [("s", "ნაკლები"), ("b", "ᲨᲔᲨᲣᲞᲔᲑᲐ")], dict(behind=B)),
        (17.30, 19.80, [("s", "საბოლოო"), ("b", "ᲨᲔᲓᲔᲒᲘ"), ("s2", "უფრო სწრაფად")], dict(behind=B)),
    ], broll=[(11.80, 12.80, "IMG_7585", 2.2)]),
    dict(color=RED, clip=CLIP["turn"], ranges=[(3.35, 7.30)], captions=[
        (3.42, 5.24, [("s", "ახლა კი"), ("b", "ᲠᲩᲔᲕᲔᲑᲘ")], dict(behind=B, whoosh=True)),
        (5.24, 6.24, [("s", "როგორ"), ("b", "ᲐᲠ ᲣᲜᲓᲐ")], dict(behind=B)),
        (6.24, 7.30, [("s", "მოიქცეთ"), ("b", "ᲝᲞᲔᲠᲐᲪᲘᲘᲡ"), ("s2", "შემდეგ")], dict(behind=B)),
    ], broll=[]),
    dict(color=RED, clip=CLIP["dont1"], ranges=[(0.25, 10.20)], captions=[
        (0.34, 1.30, [("s", "პირველი"), ("n", "01")], dict(behind=B, whoosh=True)),
        (1.34, 3.30, [("s", "თავი"), ("b", "ᲨᲔᲘᲙᲐᲕᲔᲗ")], dict(behind=B)),
        (3.32, 4.10, [("b", "ᲜᲘᲙᲝᲢᲘᲜᲘ")], dict(strike=True, arrow=(250, 760, 420, 1040, -0.3))),
        (4.10, 5.80, [("s", "და"), ("b", "ᲐᲚᲙᲝᲰᲝᲚᲘ")], dict(strike=True)),
        (5.84, 8.42, [("s", "ანელებს"), ("b", "ᲨᲔᲮᲝᲠᲪᲔᲑᲐᲡ")], dict(behind=B)),
        (8.76, 10.20, [("s", "და საბოლოოდ"), ("b", "ᲭᲠᲘᲚᲝᲑᲐᲡ")], dict(behind=B)),
    ], broll=[(3.32, 5.40, "IMG_7604", 0.1)]),
    dict(color=RED, clip=CLIP["dont2"], ranges=[(0.10, 13.10)], captions=[
        (0.18, 1.30, [("s", "მეორე"), ("n", "02")], dict(behind=B, whoosh=True)),
        (1.38, 5.20, [("s", "ინტენსიური"), ("b", "ᲓᲐᲢᲕᲘᲠᲗᲕᲐ")], dict(behind=B, strike=True)),
        (5.30, 7.06, [("s", "როგორც"), ("b", "ᲕᲐᲠᲯᲘᲨᲘ")], dict(behind=B, strike=True)),
        (7.06, 9.30, [("s", "ასევე"), ("b", "ᲛᲫᲘᲛᲔ"), ("s2", "ნივთების აწევა")], dict(arrow=(800, 830, 660, 1180, 0.35))),
        (11.90, 13.10, [("b", "ᲜᲐᲬᲘᲑᲣᲠᲔᲑᲘ")], dict(behind=B)),
    ], broll=[(7.06, 10.60, "IMG_7599", 0.0)]),
    dict(color=RED, clip=CLIP["dont3"], ranges=[(0.95, 5.62), (15.40, 23.30)], captions=[
        (1.30, 2.50, [("s", "მესამე"), ("n", "03")], dict(behind=B, whoosh=True)),
        (2.56, 4.34, [("s", "მოარიდეთ"), ("b", "ᲜᲐᲬᲘᲑᲣᲠᲔᲑᲘ")], dict(behind=B)),
        (4.34, 5.62, [("s", "მზის"), ("b", "ᲡᲮᲘᲕᲔᲑᲡ")], dict(behind=B, strike=True)),
        (15.45, 18.62, [("s", "არ შეაფასოთ"), ("b", "ᲨᲔᲓᲔᲒᲘ"), ("s2", "ნაადრევად")], dict(behind=B)),
        (18.89, 20.55, [("s", "შეშუპებას"), ("b", "ᲓᲠᲝ"), ("s2", "სჭირდება")], dict(behind=B)),
        (20.55, 23.30, [("s", "საბოლოო"), ("b", "ᲨᲔᲓᲔᲒᲘ")], dict(behind=B)),
    ], broll=[]),
    dict(clip=CLIP["bonus"], ranges=[(0.60, 12.10)], captions=[
        (0.69, 2.10, [("s", "და ბოლოს"), ("b", "ᲑᲝᲜᲣᲡᲘ"), ("s2", "რჩევა")], dict(behind=B, whoosh=True)),
        (2.23, 6.45, [("s", "კარგი"), ("b", "ᲤᲡᲘᲥᲝᲚᲝᲒᲘᲣᲠᲘ"), ("s2", "მდგომარეობა")], dict(behind=B)),
        (6.49, 9.11, [("s", "ეხმარება"), ("b", "ᲝᲠᲒᲐᲜᲘᲖᲛᲡ")], dict(behind=B)),
        (9.11, 12.10, [("s", "სწორ და მარტივ"), ("b", "ᲠᲔᲐᲑᲘᲚᲘᲢᲐᲪᲘᲐᲨᲘ")], dict(behind=B)),
    ], broll=[]),
]
# end card: hold on the last frame with a call to action (output seconds)
END_HOLD = 2.4
END_CAPTION = [("s", "კითხვები? მომწერეთ"), ("b", "ᲞᲘᲠᲐᲓᲨᲘ"), ("s2", "@dr.lukachigo")]


# ------------------------------------------------------------------ helpers
def run(args):
    subprocess.run(args, check=True)


def src(clip):
    return os.path.join(PROXY, clip + ".mp4")


def load_audio(clip):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", src(clip), "-ac", "1", "-ar", "16000",
                        "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(p, np.int16).astype(np.float32) / 32768


def trim_silence(clip, ranges, min_gap=0.24, keep=0.07):
    """Split ranges at pauses longer than min_gap (keeping `keep` s of air each side)."""
    a = load_audio(clip)
    hop = 160  # 10 ms
    n = len(a) // hop
    rms = np.sqrt(np.mean(a[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-10)
    db = 20 * np.log10(rms)
    thr = np.percentile(db, 95) - 18
    out = []
    for r0, r1 in ranges:
        i0, i1 = int(r0 * 100), min(n, int(r1 * 100))
        quiet = db[i0:i1] < thr
        cur = r0
        j = 0
        while j < len(quiet):
            if quiet[j]:
                k = j
                while k < len(quiet) and quiet[k]:
                    k += 1
                gs, ge = r0 + j / 100, r0 + k / 100
                if ge - gs >= min_gap and gs > r0 + 0.05 and ge < r1 - 0.05:
                    out.append((cur, gs + keep))
                    cur = ge - keep
                j = k
            else:
                j += 1
        out.append((cur, r1))
    return [(x, y) for x, y in out if y - x > 0.12]


# ------------------------------------------------------------------ timeline
def build_timeline():
    """Return pieces (talking-head video+audio) and broll + captions in output frames."""
    pieces, brolls, caps = [], [], []
    F = 0  # output frame cursor
    z = 0
    for si, sec in enumerate(SECTIONS):
        sub = trim_silence(sec["clip"], sec["ranges"])
        sec_map = []  # (src_a, src_b, F0, F1)
        for a, b in sub:
            n = max(1, round((b - a) / SPEED * FPS))
            pieces.append(dict(clip=sec["clip"], a=a, b=b, F0=F, F1=F + n, zoom=ZOOMS[z % 2], sec=si))
            sec_map.append((a, b, F, F + n))
            F += n
            z += 1

        def to_f(t, sec_map=sec_map):
            for a, b, f0, f1 in sec_map:
                if t <= b:
                    return f0 if t < a else round(f0 + (t - a) / SPEED * FPS)
            return sec_map[-1][3]
        for t0, t1, clipname, bstart in sec["broll"]:
            brolls.append(dict(clip=clipname, start=bstart, F0=to_f(t0), F1=to_f(t1)))
        for t0, t1, lines, opts in sec["captions"]:
            f0, f1 = to_f(t0), to_f(t1)
            if f1 - f0 >= 6:
                caps.append(dict(lines=lines, opts=opts, F0=f0, F1=f1, color=sec.get("color", CREAM)))
    last = pieces[-1]
    end_n = round(END_HOLD * FPS)
    caps.append(dict(lines=END_CAPTION, opts=dict(behind=True, end=True), F0=F, F1=F + end_n, color=CREAM))
    return pieces, brolls, caps, F, F + end_n


# ------------------------------------------------------------------ video base
SHADE = None


def shade_png():
    """Darken the top of frame (where the type lives) + soft vignette."""
    p = os.path.join(WORK, "shade.png")
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(-1, 1, W)[None, :]
    top = 1 - 0.14 * np.clip((0.45 - y) / 0.45, 0, 1) ** 1.4
    r = np.sqrt((x * 0.9) ** 2 + ((y - 0.55) * 1.6) ** 2)
    vig = 1 - 0.15 * np.clip(r - 0.45, 0, 1) ** 1.5
    a = (np.clip(top * vig, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(np.dstack([a, a, a])).save(p)
    return p


TO_RGB = "scale=in_color_matrix=bt709:in_range=tv,format=gbrp"
TO_YUV = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
# ------------------------------------------------------------------ colour matching
# The footage mixes iPhone HDR originals with SDR copies exported through WhatsApp, shot in
# two rooms. Skin, scrubs, contrast and walls all rendered differently, so every clip gets
# its own 3D LUT that matches its full colour response to ONE reference look (the SDR
# white-room takes, do #1 and do #3):
#   * segmentation splits each sampled frame into skin, scrubs, white T-shirt, hair, wall;
#   * each region is cut into luminance quantiles, and the k-th quantile colour of the clip
#     is paired with the k-th quantile colour of the reference (matches tone AND colour);
#   * a smooth cubic colour polynomial, regularised towards identity, is fitted to the
#     pairs and baked into a 33^3 .cube LUT.
# The wall is matched against a reference wall from the same room (neutralised).
HDR_PREFIX = "IMG_"          # iPhone originals (HDR); the other clips are SDR exports
LUMA = np.array([0.2126, 0.7152, 0.0722])
LOCATION = {CLIP[k]: ("white" if k in ("hook", "do1", "do2", "do3") else "or") for k in CLIP}
REF_PERSON = [CLIP["do1"], CLIP["do3"]]
REF_BG = {"white": [CLIP["do1"], CLIP["do3"]], "or": [CLIP["dont2"], CLIP["dont3"], CLIP["bonus"]]}
REGIONS = dict(skin=4.0, scrub=3.0, shirt=1.5, hair=1.0, bg=3.5)   # region -> weight
LUTS = {}


def clip_samples():
    out = {}
    for sec in SECTIONS:
        ts = [a + (b - a) * k / 7 for a, b in sec["ranges"] for k in range(1, 7)]
        out.setdefault(sec["clip"], []).extend(ts)
        for t0, t1, c, bs in sec["broll"]:
            out.setdefault(c, []).extend([bs + (t1 - t0) * k / 4 for k in range(4)])
    return out


def grab(clip, t, w=432, h=768):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", src(clip), "-frames:v", "1",
                        "-vf", f"scale={w}:{h}:in_color_matrix=bt709:in_range=tv,format=rgb24",
                        "-f", "rawvideo", "-"], capture_output=True)
    if len(r.stdout) != w * h * 3:
        return None
    return np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3)


def region_pixels(seg, clip, times):
    out = {k: [] for k in REGIONS}
    for t in times:
        fr = grab(clip, t)
        if fr is None:
            continue
        small, cls = seg.classes(fr)
        a = small.reshape(-1, 3).astype(np.float64) / 255
        c = cls.reshape(-1)
        mx, mn = a.max(1), a.min(1)
        y = a @ LUMA
        out["skin"].append(a[((c == 3) | (c == 2)) & (a[:, 0] > a[:, 2])])
        out["scrub"].append(a[(c == 4) & (a[:, 2] > a[:, 0] + 0.08)])
        out["shirt"].append(a[(c == 4) & (mx - mn < 0.10) & (y > 0.55)])
        out["hair"].append(a[c == 1])
        out["bg"].append(a[c == 0])
    return {k: (np.concatenate(v) if v else np.zeros((0, 3))) for k, v in out.items()}


def neutralise(px):
    sel = px[(px @ LUMA > 0.5) & (px.max(1) - px.min(1) < 0.12)]
    if len(sel) < 300:
        return px
    m = sel.mean(0)
    return np.clip(px * (m.mean() / m), 0, 1)


def quantile_colors(px, n=10):
    if len(px) < 600:
        return None
    order = np.argsort(px @ LUMA)
    return np.array([ch.mean(0) for ch in np.array_split(px[order], n)])


def feats(x):
    r, g, b = x[:, 0], x[:, 1], x[:, 2]
    return np.stack([np.ones_like(r), r, g, b, r * r, g * g, b * b, r * g, r * b, g * b,
                     r ** 3, g ** 3, b ** 3], 1)


def fit_poly(src_c, dst_c, w, lam=0.002):
    X, Wd = feats(src_c), w[:, None]
    B0 = np.zeros((13, 3))
    B0[1, 0] = B0[2, 1] = B0[3, 2] = 1
    return np.linalg.solve(X.T @ (X * Wd) + lam * np.eye(13), X.T @ (dst_c * Wd) + lam * B0)


def write_cube(path, B, n=33):
    v = np.linspace(0, 1, n)
    bb, gg, rr = np.meshgrid(v, v, v, indexing="ij")          # red varies fastest
    grid = np.stack([rr.ravel(), gg.ravel(), bb.ravel()], 1)
    out = np.clip(feats(grid) @ B, 0, 1)
    with open(path, "w") as f:
        f.write(f"LUT_3D_SIZE {n}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n")
        f.writelines(f"{r:.6f} {g:.6f} {b:.6f}\n" for r, g, b in out)


def compute_luts():
    done = os.path.join(WORK, "luts.json")
    if os.path.exists(done):
        LUTS.update(json.load(open(done)))
        return
    seg = Segmenter(SEG_MODEL)
    samples = clip_samples()
    px = {c: region_pixels(seg, c, ts) for c, ts in samples.items()}
    pool = lambda clips, k: np.concatenate([px[c][k] for c in clips])
    ref = {k: quantile_colors(pool(REF_PERSON, k)) for k in REGIONS if k != "bg"}
    ref_bg = {loc: quantile_colors(neutralise(pool(cl, "bg"))) for loc, cl in REF_BG.items()}
    hdr_pairs = []
    coefs = {}
    for c in samples:
        S_, D_, Wt = [np.zeros((1, 3))], [np.zeros((1, 3))], [0.5]      # black stays black
        S_.append(np.ones((1, 3))); D_.append(np.ones((1, 3))); Wt.append(0.5)   # white stays white
        errs = {}
        for k, wk in REGIONS.items():
            q = quantile_colors(px[c][k])
            r = ref_bg.get(LOCATION.get(c)) if k == "bg" else ref[k]
            if q is None or r is None:
                continue
            S_.append(q); D_.append(r); Wt += [wk / len(q)] * len(q)
            if c.startswith(HDR_PREFIX) and k != "bg":
                hdr_pairs.append((q, r, wk))
            errs[k] = q
        if c not in CLIP.values() or len(S_) <= 3:
            continue          # b-roll: handled below with a gentle generic transform
        S_, D_, Wt = np.concatenate(S_), np.concatenate(D_), np.array(Wt)
        B = fit_poly(S_, D_, Wt)
        coefs[c] = B
        before = np.abs(S_[2:] - D_[2:]).mean() * 255
        after = np.abs(feats(S_[2:]) @ B - D_[2:]).mean() * 255
        print(f"lut {c[:14]:14s} regions {','.join(errs):28s} mean error {before:5.1f} -> {after:4.1f}")
    # b-roll without a person / wall: generic HDR->reference transform from the HDR talking clips
    if hdr_pairs:
        S_ = np.concatenate([q for q, _, _ in hdr_pairs] + [np.zeros((1, 3)), np.ones((1, 3))])
        D_ = np.concatenate([r for _, r, _ in hdr_pairs] + [np.zeros((1, 3)), np.ones((1, 3))])
        Wt = np.array([w / len(q) for q, _, w in hdr_pairs for _ in q] + [0.5, 0.5])
        generic = fit_poly(S_, D_, Wt)
        ident = np.zeros((13, 3))
        ident[1, 0] = ident[2, 1] = ident[3, 2] = 1
        generic = 0.4 * generic + 0.6 * ident   # b-roll scenes differ: only part of the shift
    for c in samples:
        if c not in coefs:
            coefs[c] = generic if (c.startswith(HDR_PREFIX) and hdr_pairs) else fit_poly(
                np.array([[0, 0, 0], [1, 1, 1.]]), np.array([[0, 0, 0], [1, 1, 1.]]), np.ones(2))
            print(f"lut {c[:14]:14s} generic {'HDR' if c.startswith(HDR_PREFIX) else 'identity'}")
    for c, B in coefs.items():
        ramp = feats(np.repeat(np.linspace(0, 1, 11)[:, None], 3, 1)) @ B
        if np.any(np.diff(ramp @ LUMA) <= 0):
            print("  warning: non-monotonic grey ramp for", c)
        path = os.path.join(WORK, f"lut_{c}.cube")
        write_cube(path, B)
        LUTS[c] = path
    json.dump(LUTS, open(done, "w"))


def render_segment(i, clip, ss, nframes, zoom0, zoom1, speed):
    out = os.path.join(WORK, f"seg{i:03d}.mp4")
    d = nframes / FPS
    zexpr = f"({zoom0}+({zoom1}-{zoom0})*t/{d:.3f})"
    lut = f"lut3d=file='{LUTS[clip]}':interp=tetrahedral," if clip in LUTS else ""
    vf = (f"[0:v]setpts=(PTS-STARTPTS)/{speed},fps={FPS},"
          f"scale=w='trunc({W}*{zexpr}/2)*2':h=-2:eval=frame:flags=bicubic,"
          f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2.6,"
          f"{TO_RGB},{lut}format=gbrp[g];"
          f"[1:v]format=gbrp[s];[g][s]blend=all_mode=multiply,{TO_YUV}")
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.3f}", "-i", src(clip), "-i", SHADE,
         "-filter_complex", vf, "-frames:v", str(nframes), "-an", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
         "-c:v", "libx264", "-crf", "12", "-preset", "ultrafast", "-threads", "2", out])
    return out


def render_base(pieces, brolls, total_frames):
    # split talking pieces around b-roll windows
    segs = []
    bset = sorted(brolls, key=lambda b: b["F0"])
    for p in pieces:
        cuts = [(p["F0"], p["F1"])]
        for b in bset:
            nxt = []
            for c0, c1 in cuts:
                if b["F1"] <= c0 or b["F0"] >= c1:
                    nxt.append((c0, c1))
                    continue
                if c0 < b["F0"]:
                    nxt.append((c0, b["F0"]))
                if b["F1"] < c1:
                    nxt.append((b["F1"], c1))
            cuts = nxt
        for c0, c1 in cuts:
            ss = p["a"] + (c0 - p["F0"]) / FPS * SPEED
            z0 = p["zoom"] + 0.03 * (c0 - p["F0"]) / max(1, p["F1"] - p["F0"])
            z1 = p["zoom"] + 0.03 * (c1 - p["F0"]) / max(1, p["F1"] - p["F0"])
            segs.append((c0, c1, p["clip"], ss, z0, z1, SPEED))
    for b in bset:
        segs.append((b["F0"], b["F1"], b["clip"], b["start"], 1.04, 1.12, 1.0))
    segs.sort()
    # end hold: freeze the last frame of the final piece
    last = pieces[-1]
    segs.append((last["F1"], total_frames, last["clip"], last["b"] - 0.05, last["zoom"] + 0.03,
                 last["zoom"] + 0.09, 0.02))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        parts = list(ex.map(lambda a: render_segment(a[0], a[1][2], a[1][3], a[1][1] - a[1][0], *a[1][4:]),
                            enumerate(segs)))
    lst = os.path.join(WORK, "list.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write(f"file '{p}'\n")
    base = os.path.join(WORK, "base.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", base])
    return base


# ------------------------------------------------------------------ audio
def render_audio(pieces, caps, brolls, total_frames):
    total = int(total_frames / FPS * SR)
    voice = np.zeros(total, np.float32)
    for p in pieces:
        n = int((p["F1"] - p["F0"]) / FPS * SR)
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", f"{p['a']:.3f}", "-t", f"{p['b'] - p['a'] + 0.2:.3f}",
             "-i", src(p["clip"]), "-af", f"atempo={SPEED}", "-ac", "1", "-ar", str(SR),
             "-f", "f32le", "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32)[:n].copy()
        if len(x) < n:
            x = np.pad(x, (0, n - len(x)))
        fl = int(0.012 * SR)
        ramp = np.linspace(0, 1, fl, dtype=np.float32)
        x[:fl] *= ramp
        x[-fl:] *= ramp[::-1]
        s = int(p["F0"] / FPS * SR)
        voice[s:s + n] += x[: max(0, min(n, total - s))]
    vpath = os.path.join(WORK, "voice.wav")
    write_wav(vpath, voice)
    # voice chain: rumble cut, light denoise, compression, loudness
    vproc = os.path.join(WORK, "voice_proc.wav")
    run(["ffmpeg", "-v", "error", "-y", "-i", vpath, "-af",
         "highpass=f=85,afftdn=nf=-28,acompressor=threshold=-20dB:ratio=3:attack=8:release=120,"
         "equalizer=f=3500:t=q:w=1.2:g=2,loudnorm=I=-13.5:TP=-1.2:LRA=9", "-ar", str(SR), vproc])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", vproc, "-f", "f32le", "-ac", "1", "-"],
                         capture_output=True, check=True).stdout
    mix = np.frombuffer(raw, np.float32)[:total].copy()
    if len(mix) < total:
        mix = np.pad(mix, (0, total - len(mix)))
    rng = np.random.default_rng(7)

    def add(sig, at, gain):
        s = int(at / FPS * SR)
        e = min(total, s + len(sig))
        if s < total:
            mix[s:e] += sig[: e - s] * gain

    pop = sfx_pop(rng)
    whoosh = sfx_whoosh(rng)
    for c in caps:
        if SFX_POPS:
            add(pop, c["F0"], 0.10)
        if c["opts"].get("whoosh") or c["opts"].get("end"):
            add(whoosh, max(0, c["F0"] - 8), 0.12)
    for b in brolls:
        add(whoosh, max(0, b["F0"] - 8), 0.09)
    mix = np.clip(mix, -0.99, 0.99)
    pre = os.path.join(WORK, "mix_pre.wav")
    write_wav(pre, mix)
    apath = os.path.join(WORK, "mix.wav")
    loudnorm_2pass(pre, apath)
    return apath


def loudnorm_2pass(src_wav, dst_wav, target=-14.0):
    lf = f"loudnorm=I={target}:TP=-1.0:LRA=11"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", src_wav, "-af", lf + ":print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    run(["ffmpeg", "-v", "error", "-y", "-i", src_wav, "-af",
         f"{lf}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
         f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true",
         "-ar", str(SR), dst_wav])


def write_wav(path, x):
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def sfx_pop(rng):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    f = 1400 * np.exp(-t * 30) + 380
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 55)
    s += rng.normal(0, 1, n) * np.exp(-t * 400) * 0.3
    return (s / np.max(np.abs(s))).astype(np.float32)


def sfx_whoosh(rng):
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n)
    # sweeping one-pole low-pass for an airy "fwoosh"
    cut = 300 + 5000 * np.sin(np.pi * t / t[-1]) ** 2
    a = np.exp(-2 * np.pi * cut / SR)
    y = np.zeros(n)
    acc = 0.0
    for i in range(n):
        acc = (1 - a[i]) * noise[i] + a[i] * acc
        y[i] = acc
    env = np.sin(np.pi * t / t[-1]) ** 1.5
    y *= env
    return (y / np.max(np.abs(y))).astype(np.float32)


# ------------------------------------------------------------------ typography
def gfont(name, size, axes=None):
    f = ImageFont.truetype(os.path.join(FONTS, name), size)
    if axes:
        f.set_variation_by_axes(axes)
    return f


def text_img(text, font, fill, squash=1.0, slant=0.0):
    bb = font.getbbox(text)
    pad = 30
    im = Image.new("RGBA", (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - bb[0], pad - bb[1]), text, font=font, fill=fill)
    if slant:
        w0, h0 = im.size
        extra = int(abs(slant) * h0)
        im = im.transform((w0 + extra, h0), Image.AFFINE, (1, slant, -extra if slant > 0 else 0, 0, 1, 0),
                          resample=Image.BICUBIC)
    if squash != 1.0:
        im = im.resize((max(1, int(im.width * squash)), im.height), Image.LANCZOS)
    bbox = im.getbbox()
    return im.crop(bbox) if bbox else im


def big_img(text, color, number=False, maxw=1000, maxh=300):
    if number:
        im, sq = text_img(text, gfont("Anton-Regular.ttf", 460), color), 1.0
    else:
        im, sq = text_img(text, gfont("NotoSansGeorgian[wdth,wght].ttf", 420, [900, 62]), color), 0.80
    s = min(maxw / (im.width * sq), maxh / im.height, 1.0)
    return im.resize((int(im.width * sq * s), int(im.height * s)), Image.LANCZOS)


def small_img(text, color, size=82):
    return text_img(text, gfont("NotoSerifGeorgian[wdth,wght].ttf", size, [420, 70]), color, slant=-0.22)


def caption_layer(lines, color=CREAM, number_h=360):
    """Compose one caption block. Returns (RGBA image, y offset of big word's centre)."""
    parts = []
    for kind, txt in lines:
        if kind == "b":
            parts.append((kind, big_img(txt, color)))
        elif kind == "n":
            parts.append((kind, big_img(txt, color, number=True, maxh=number_h)))
        else:
            parts.append((kind, small_img(txt, color)))
    bigs = [im for k, im in parts if k in ("b", "n")]
    big = bigs[0] if bigs else None
    bigw = big.width if big else 0
    s1 = [im for k, im in parts if k == "s"]
    s2 = [im for k, im in parts if k == "s2"]
    # All small words sit ABOVE the big word (never below it, where the face is).
    # "s" is left-aligned, "s2" right-aligned; they share one row when there is room.
    rows = []
    if s1 and s2 and s1[0].width + s2[0].width + 50 <= max(bigw, 1):
        rows.append([("l", s1[0]), ("r", s2[0])])
    else:
        rows += [[("l", im)] for im in s1] + [[("r", im)] for im in s2]
    blockw = max([bigw] + [im.width for row in rows for _, im in row])
    pad = 60
    ys, y = [], 0
    for row in rows:
        ys.append(y)
        y += max(im.height for _, im in row) + 6
    bigy = y - 22 if rows else 0          # small words tuck into the big word slightly
    height = bigy + (big.height if big else 0)
    size = (blockw + 2 * pad, height + 2 * pad)
    back = Image.new("RGBA", size, (0, 0, 0, 0))   # big word: may go behind the speaker
    front = Image.new("RGBA", size, (0, 0, 0, 0))  # small words: always in front
    bx = pad + (blockw - bigw) // 2
    big_c = None
    if big:
        big_c = (bigy + pad + big.height // 2, bx, big.width, big.height)
        back.alpha_composite(big, (bx, bigy + pad))
    for row, yy in zip(rows, ys):
        rh = max(im.height for _, im in row)
        for side, im in row:
            x = bx + 6 if side == "l" else bx + max(bigw, im.width) - im.width - 6
            front.alpha_composite(im, (max(0, x), yy + pad + rh - im.height))

    def shadowed(c):
        # soft shadow for legibility on bright walls
        sh = Image.new("RGBA", c.size, (20, 12, 6, 0))
        sh.putalpha(c.split()[3].filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * 0.78)))
        return Image.alpha_composite(sh, c)
    return shadowed(back), shadowed(front), big_c


def arrow_frames(x0, y0, x1, y1, bend, color=CREAM, n=8, width=9):
    """Hand-drawn style curved arrow, progressively revealed over n frames."""
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    cx, cy = mx - dy * bend, my + dx * bend
    pts = []
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1
        y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1
        wob = math.sin(t * 9) * 2.5
        pts.append((x + wob, y))
    frames = []
    for k in range(1, n + 1):
        m = max(2, int(len(pts) * k / n))
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.line(pts[:m], fill=color + (255,), width=width, joint="curve")
        if k == n:
            ex, ey = pts[-1]
            px, py = pts[-5]
            ang = math.atan2(ey - py, ex - px)
            for s in (-1, 1):
                a2 = ang + math.pi + s * 0.55
                d.line([(ex, ey), (ex + 46 * math.cos(a2), ey + 46 * math.sin(a2))],
                       fill=color + (255,), width=width)
        frames.append(np.asarray(im))
    return frames


# ------------------------------------------------------------------ compositor
class Segmenter:
    def __init__(self, model):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        self.mp = mp
        o = vision.ImageSegmenterOptions(base_options=BaseOptions(model_asset_path=model),
                                         output_confidence_masks=True)
        self.seg = vision.ImageSegmenter.create_from_options(o)
        self.prev = None

    def classes(self, frame):
        """Per-pixel class map at 432x768: 0 bg, 1 hair, 2 body skin, 3 face skin, 4 clothes, 5 other."""
        small = np.ascontiguousarray(np.asarray(Image.fromarray(frame).resize((432, 768))))
        r = self.seg.segment(self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=small))
        conf = np.stack([np.squeeze(m.numpy_view()) for m in r.confidence_masks])
        return small, conf.argmax(0)

    def person(self, frame):
        small = np.ascontiguousarray(np.asarray(Image.fromarray(frame).resize((432, 768))))
        r = self.seg.segment(self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=small))
        # person = hair + body skin + face skin + clothes (class 5 "others" catches lamps etc.)
        p = sum(np.squeeze(r.confidence_masks[c].numpy_view()) for c in (1, 2, 3, 4)).astype(np.float32)
        p = np.clip((p - 0.3) / 0.4, 0, 1)
        p = keep_main_blob(p)
        # refine the coarse model mask so its edge follows the real head outline
        g = np.asarray(Image.fromarray(frame).convert("L").resize((540, 960)), np.float32) / 255
        p = np.asarray(Image.fromarray(p).resize((540, 960), Image.BILINEAR), np.float32)
        q = guided_filter(g, p, 6, 1e-3)
        q = np.clip((q - 0.5) * 3.5 + 0.5, 0, 1)
        im = Image.fromarray((q * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
        return np.asarray(im, np.float32) / 255


def keep_main_blob(p):
    """Drop detections not connected to the biggest person blob (lamps, door frames)."""
    from scipy import ndimage
    lab, n = ndimage.label(p > 0.5)
    if n <= 1:
        return p
    sizes = ndimage.sum(np.ones_like(p), lab, range(1, n + 1))
    keep = lab == (1 + int(np.argmax(sizes)))
    keep = ndimage.binary_dilation(keep, iterations=6)
    return p * keep


def box(x, r):
    c = np.cumsum(np.cumsum(np.pad(x, ((r + 1, r), (r + 1, r)), mode="edge"), 0), 1)
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def guided_filter(I, p, r, eps):
    mI, mp = box(I, r), box(p, r)
    a = (box(I * p, r) - mI * mp) / (box(I * I, r) - mI * mI + eps)
    b = mp - a * mI
    return box(a, r) * I + box(b, r)


def head_top(mask):
    cols = mask[:, 260:820]
    rows = np.where((cols > 0.5).sum(axis=1) > 50)[0]
    return int(rows[0]) if len(rows) else 600


def ease(x):
    return 1 - (1 - min(max(x, 0), 1)) ** 3


def composite(base, caps, total_frames, audio):
    seg = Segmenter(SEG_MODEL) if SEG_MODEL else None
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", base, "-vf",
                            "scale=in_color_matrix=bt709:in_range=tv,format=rgb24", "-f", "rawvideo", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", audio, "-map", "0:v", "-map", "1:a",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", 
         "-c:v", "libx264", "-crf", "21", "-preset", "slow", "-profile:v", "high",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", OUT],
        stdin=subprocess.PIPE)
    layers = {}
    by_frame = {}
    for ci, c in enumerate(caps):
        for f in range(c["F0"], c["F1"]):
            by_frame[f] = ci
    fsize = W * H * 3
    for f in range(total_frames):
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3).astype(np.float32)
        ci = by_frame.get(f)
        if ci is not None:
            c = caps[ci]
            o = c["opts"]
            k = f - c["F0"]
            need_mask = seg is not None and o.get("behind")
            mask = seg.person(frame.astype(np.uint8)) if need_mask else None
            if ci not in layers:
                back, front, bigc = caption_layer(c["lines"], c["color"])
                if o.get("end"):
                    ytop = 330
                elif mask is not None:
                    # head covers roughly the bottom third of the big word
                    ytop = head_top(mask) - int(0.15 * bigc[3]) - bigc[0]
                else:
                    ytop = 250
                ytop = int(min(max(ytop, 150), 760))
                layers[ci] = dict(back=back, front=front, bigc=bigc, y=ytop,
                                  arrow=arrow_frames(*o["arrow"], color=c["color"]) if o.get("arrow") else None)
            L = layers[ci]
            e = ease((k + 1) / 5)
            sc = 1.10 - 0.10 * e
            if o.get("end"):
                frame *= 1 - 0.35 * min(1, k / 10)
            for which in ("back", "front"):
                img = L[which]
                if sc != 1.0:
                    img = img.resize((int(img.width * sc), int(img.height * sc)), Image.BICUBIC)
                x = (W - img.width) // 2
                y = L["y"] - (img.height - L[which].height) // 2
                arr = np.asarray(img, np.float32)
                a = arr[..., 3:4] / 255 * e
                if which == "back" and o.get("strike") and L["bigc"] and k >= 3:
                    cy, bx, bw, bh = L["bigc"]
                    prog = ease((k - 2) / 6)
                    s_img = Image.new("RGBA", img.size, (0, 0, 0, 0))
                    yy = int(cy * sc)
                    sx = int(bx * sc) - 20
                    ImageDraw.Draw(s_img).line([(sx, yy + 6), (sx + (bw * sc + 40) * prog, yy - 6)],
                                               fill=(255, 255, 255, 255) if c["color"] == RED else RED + (255,),
                                               width=max(10, int(bh * 0.07)))
                    sarr = np.asarray(s_img, np.float32)
                    sa = sarr[..., 3:4] / 255
                    arr = arr.copy()
                    arr[..., :3] = arr[..., :3] * (1 - sa) + sarr[..., :3] * sa
                    a = np.maximum(a, sa * e)
                # clip block into frame
                x0, y0 = max(0, x), max(0, y)
                x1, y1 = min(W, x + img.width), min(H, y + img.height)
                sub = arr[y0 - y:y1 - y, x0 - x:x1 - x, :3]
                sa = a[y0 - y:y1 - y, x0 - x:x1 - x]
                if which == "back" and mask is not None:
                    sa = sa * (1 - mask[y0:y1, x0:x1, None])
                region = frame[y0:y1, x0:x1]
                frame[y0:y1, x0:x1] = region * (1 - sa) + sub * sa
            if L["arrow"] is not None:
                ar = L["arrow"][min(len(L["arrow"]) - 1, max(0, k - 3))]
                aa = ar[..., 3:4].astype(np.float32) / 255
                frame = frame * (1 - aa) + ar[..., :3] * aa
        enc.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())
    enc.stdin.close()
    enc.wait()
    dec.wait()


# ------------------------------------------------------------------ main
if __name__ == "__main__":
    pieces, brolls, caps, talk_frames, total = build_timeline()
    print(f"pieces {len(pieces)}  broll {len(brolls)}  captions {len(caps)}  "
          f"length {total / FPS:.1f}s")
    with open(os.path.join(WORK, "timeline.json"), "w") as f:
        json.dump(dict(pieces=pieces, brolls=brolls, caps=[{**c, "lines": c["lines"]} for c in caps]),
                  f, ensure_ascii=False, indent=1)
    SHADE = shade_png()
    base = os.path.join(WORK, "base.mp4")
    if "--keep-base" not in sys.argv or not os.path.exists(base):
        compute_luts()
        base = render_base(pieces, brolls, total)
    audio = render_audio(pieces, caps, brolls, total)
    composite(base, caps, total, audio)
    print("done", OUT)
