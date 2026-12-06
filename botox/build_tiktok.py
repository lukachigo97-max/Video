#!/usr/bin/env python3
"""Botox reel, bold TikTok style (1080x1920, silent, cut on a 120 BPM grid).

Word-by-word EN captions with the active word popping in yellow, KA line under it,
zoom punches, shake, RGB-split glitches and white flashes on the beat.

Usage: python3 build_tiktok.py <upload_dir> <work_dir> <output.mp4> [--rebase]
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

SRC, WORK, OUT = sys.argv[1:4]
os.makedirs(WORK, exist_ok=True)
W, H, FPS = 1080, 1920, 30
BEAT = 0.5  # 120 BPM

YEL = (255, 225, 60)
BLK = (0, 0, 0)
WHITE = (255, 255, 255)

F_EN = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
F_EN_B = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
F_KA = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

CLIPS = {
    "squint": "f26c397d", "brow": "8ce1c483", "frown": "b777e38f", "chin": "9c8e9d13",
    "relax": "d3c1fefe", "recline": "b897c558", "inject_back": "50b8f371",
    "lamp": "cb4c4aff", "close": "d69430fc", "profile": "913836e5", "smile": "ed45d44b",
    "consult": "63e2df39", "wide": "2e056650",
}
LANDSCAPE = {"squint", "brow", "frown", "chin", "relax"}


def src(name):
    return os.path.join(SRC, next(f for f in os.listdir(SRC) if f.startswith(CLIPS[name])))


# ---------------------------------------------------------------- shots
# (clip, source start, beats, fx)   fx: s=shake  g=rgb glitch  f=white flash
SHOTS = [
    # HOOK — wrinkle close-ups on every beat
    ("squint", 0.3, 1, "s"),
    ("brow", 0.8, 1, "sg"),
    ("frown", 1.0, 1, "s"),
    ("squint", 2.6, 1, "sg"),
    ("brow", 2.4, 1, "s"),
    ("frown", 3.0, 1, "sg"),
    # PROCESS
    ("consult", 2.4, 3, "f"),
    ("lamp", 3.0, 3, "s"),
    ("close", 0.2, 2, "g"),
    ("inject_back", 1.2, 2, "s"),
    ("wide", 3.6, 2, "g"),
    ("recline", 1.4, 2, "s"),
    # AREAS
    ("brow", 1.6, 2, "f"),
    ("frown", 2.2, 2, "sg"),
    ("squint", 1.8, 2, "sg"),
    ("chin", 1.8, 2, "sg"),
    # RESULT
    ("relax", 3.0, 4, "f"),
    ("profile", 0.0, 3, "g"),
    ("lamp", 5.5, 3, "s"),
    # CTA
    ("smile", 0.0, 9, "f"),
]


def start(i):
    return sum(b for _, _, b, _ in SHOTS[:i]) * BEAT


TOTAL = start(len(SHOTS))
NFR = round(TOTAL * FPS)


def render_shots():
    parts = []
    for i, (clip, ss, beats, fx) in enumerate(SHOTS):
        d = beats * BEAT
        n = round(d * FPS)
        out = os.path.join(WORK, f"tt{i:02d}.mp4")
        # zoom punch 1.18 -> 1.0 in 0.2 s, then slow push +6%
        z = f"(1.06+0.18*max(0,1-t/0.2)+0.06*t/{d})"
        sh = "1" if "s" in fx else "0"
        jx = f"({sh}*28*sin(t*70)*max(0,1-t/0.25))"
        jy = f"({sh}*22*cos(t*55)*max(0,1-t/0.25))"
        if clip in LANDSCAPE:
            # square face frame on a blurred, darkened full-bleed copy
            vf = (
                "split[bg][fg];"
                "[bg]scale=-2:1920,crop=1080:1920,gblur=sigma=45,eq=brightness=-0.15:saturation=0.7[b];"
                f"[fg]scale=w='trunc(1920*{z}/2)*2':h=-2:eval=frame:flags=bicubic,"
                f"crop=1080:1080:x='(iw-1080)/2+{jx}':y='(ih-1080)/2+{jy}',unsharp=5:5:0.7[f];"
                "[b][f]overlay=0:330"
            )
        else:
            vf = (
                f"scale=w='trunc(1080*{z}/2)*2':h=-2:eval=frame:flags=bicubic,"
                f"crop=1080:1920:x='(iw-1080)/2+{jx}':y='(ih-1920)/2+{jy}'"
            )
        vf += ",eq=contrast=1.10:saturation=1.18:gamma=0.98"
        if "g" in fx:
            vf += ",rgbashift=rh=-18:bh=18:enable='lt(t,0.1)'"
        if "f" in fx:
            vf += ",fade=t=in:st=0:d=0.18:color=white"
        vf += ",format=yuv420p"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", str(d + 0.2), "-i", src(clip),
             "-an", "-filter_complex", vf, "-r", str(FPS), "-frames:v", str(n),
             "-c:v", "libx264", "-crf", "15", "-preset", "fast", out], check=True)
        parts.append(out)
    lst = os.path.join(WORK, "tt_list.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    base = os.path.join(WORK, "tt_base.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", base], check=True)
    return base


# ---------------------------------------------------------------- captions
# (start_shot, end_shot, english words, georgian line, style)
CAPS = [
    (0, 6, "WRINKLES MAKING YOU LOOK TIRED?", "ნაოჭები დაღლილ იერს გაძლევთ?", "hook"),
    (6, 7, "FIRST: A REAL CONSULTATION", "ჯერ — ინდივიდუალური კონსულტაცია", "cap"),
    (7, 8, "WE MAP EVERY MUSCLE", "ვგეგმავთ თითოეულ კუნთს", "cap"),
    (8, 10, "TINY PRECISE INJECTIONS", "მცირე, ზუსტი ინექციები", "cap"),
    (10, 12, "15 MINUTES. DONE.", "15 წუთი. მზადაა.", "cap"),
    (12, 13, "FOREHEAD", "შუბლი", "area"),
    (13, 14, "FROWN LINES", "წარბშორისი ნაოჭები", "area"),
    (14, 15, "CROW'S FEET", "„ყვავის ფეხები“", "area"),
    (15, 16, "CHIN", "ნიკაპი", "area"),
    (16, 17, "SMOOTH. NATURAL. STILL YOU.", "გლუვი. ბუნებრივი. ისევ თქვენ.", "cap"),
    (17, 18, "RESULTS IN 3–14 DAYS", "შედეგი 3–14 დღეში", "cap"),
    (18, 19, "LASTS 3–4 MONTHS", "ეფექტი 3–4 თვე გრძელდება", "cap"),
]
CTA_START = start(19)

_fonts = {}


def font(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]


def wrap(d, words, f, maxw):
    lines, cur = [], []
    for w in words:
        t = " ".join(cur + [w])
        if cur and d.textlength(t, font=f) > maxw:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    lines.append(cur)
    return lines


def ease_pop(age):
    """scale for a word that appeared `age` seconds ago: overshoot then settle."""
    if age >= 0.15:
        return 1.0
    x = age / 0.15
    return 1.0 + 0.45 * (1 - x) ** 2


def draw_word(im, cx, cy, word, size, fill, stroke):
    f = font(F_EN, size)
    d = ImageDraw.Draw(im)
    d.text((cx, cy), word, font=f, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=BLK)


def draw_caption(im, t, cap):
    i0, i1, en, ka, style = cap
    s, e = start(i0), start(i1)
    if not (s <= t < e):
        return
    words = en.split()
    dur = e - s
    size = {"hook": 112, "cap": 96, "area": 150}[style]
    cy0 = {"hook": 1180, "cap": 1200, "area": 1330}[style]
    d = ImageDraw.Draw(im)
    f = font(F_EN, size)
    lines = wrap(d, words, f, 940)
    # reveal one word per ~0.22 s (hook: one per beat)
    step = BEAT if style == "hook" else min(0.22, dur * 0.5 / max(1, len(words)))
    lh = int(size * 1.12)
    top = cy0 - lh * (len(lines) - 1) / 2
    k = 0
    space = d.textlength(" ", font=f)
    for li, line in enumerate(lines):
        widths = [d.textlength(w, font=f) for w in line]
        x = W / 2 - (sum(widths) + space * (len(line) - 1)) / 2
        y = top + li * lh
        for w, wd in zip(line, widths):
            appear = s + k * step
            if t >= appear:
                age = t - appear
                active = style == "area" or (k == len(words) - 1 or t < s + (k + 1) * step)
                sc = ease_pop(age)
                draw_word(im, x + wd / 2, y, w, int(size * sc),
                          YEL if active else WHITE, max(6, int(size * 0.09 * sc)))
            x += wd + space
            k += 1
    # Georgian line: black text on a yellow block, appears with the first word
    fk = font(F_KA, 50 if style != "area" else 60)
    tw = d.textlength(ka, font=fk)
    y = top + lh * (len(lines) - 1) + size * 0.62 + 26
    pad = 26
    age = t - s
    sc = min(1.0, age / 0.12)
    if sc > 0:
        bw = (tw + 2 * pad) * sc
        d.rectangle((W / 2 - bw / 2, y, W / 2 + bw / 2, y + 86), fill=YEL)
        if sc >= 1:
            d.text((W / 2, y + 43), ka, font=fk, fill=BLK, anchor="mm")
    if style == "area":
        n = i0 - 11
        tag = f"ZONE {n}/4"
        d.text((W / 2, 260), tag, font=font(F_EN, 56), fill=WHITE, anchor="mm",
               stroke_width=6, stroke_fill=BLK)


def draw_cta(im, t):
    if t < CTA_START:
        return
    a = t - CTA_START
    d = ImageDraw.Draw(im)
    # darken progressively for legibility
    dim = int(min(150, a / 0.4 * 150))
    im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, dim)))
    d = ImageDraw.Draw(im)
    rows = [  # (appear_at, text, font, size, fill, y)
        (0.0, "WANT THIS", F_EN, 120, WHITE, 760),
        (0.5, "LOOK?", F_EN, 190, YEL, 910),
        (1.0, "DM US", F_EN, 120, WHITE, 1120),
        (1.5, "“BOTOX”", F_EN, 150, YEL, 1260),
    ]
    for at, txt, fp, sz, col, y in rows:
        if a >= at:
            sc = ease_pop(a - at)
            d.text((W / 2, y), txt, font=font(fp, int(sz * sc)), fill=col, anchor="mm",
                   stroke_width=int(sz * 0.08 * sc), stroke_fill=BLK)
    if a >= 2.0:
        fk = font(F_KA, 48)
        ka = "მოგვწერეთ „BOTOX“ · ბმული ბიოში"
        tw = d.textlength(ka, font=fk)
        d.rectangle((W / 2 - tw / 2 - 26, 1370, W / 2 + tw / 2 + 26, 1452), fill=YEL)
        d.text((W / 2, 1411), ka, font=fk, fill=BLK, anchor="mm")
    if a >= 2.5:
        # pulsing LINK IN BIO button
        import math
        p = 1 + 0.05 * math.sin((a - 2.5) * 2 * math.pi / BEAT)
        bw, bh = 520 * p, 110 * p
        d.rounded_rectangle((W / 2 - bw / 2, 1530 - bh / 2, W / 2 + bw / 2, 1530 + bh / 2),
                            int(bh / 2), fill=WHITE)
        d.text((W / 2, 1530), "LINK IN BIO", font=font(F_EN, int(56 * p)), fill=BLK, anchor="mm")
    if a >= 3.0:
        d.text((W / 2, 1660), "Dr. Luka Chigogidze  ·  ექიმი ლუკა ჩიგოგიძე",
               font=font(F_KA, 34), fill=WHITE, anchor="mm", stroke_width=3, stroke_fill=BLK)
        d.text((W / 2, 1720), "Individual results may vary · შედეგი ინდივიდუალურია",
               font=font(F_KA, 24), fill=(220, 220, 220), anchor="mm", stroke_width=2,
               stroke_fill=BLK)


def overlay_frame(n):
    t = n / FPS
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # TikTok-style progress bar
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, int(W * t / TOTAL), 12), fill=YEL)
    for c in CAPS:
        draw_caption(im, t, c)
    draw_cta(im, t)
    return im


def compose(base):
    p = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-i", base,
         "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[o]",
         "-map", "[o]", "-frames:v", str(NFR), "-r", str(FPS),
         "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-profile:v", "high",
         "-movflags", "+faststart", "-an", OUT], stdin=subprocess.PIPE)
    for n in range(NFR):
        p.stdin.write(overlay_frame(n).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed")


if __name__ == "__main__":
    print("total", TOTAL, "frames", NFR)
    base = os.path.join(WORK, "tt_base.mp4")
    if not os.path.exists(base) or "--rebase" in sys.argv:
        base = render_shots()
    compose(base)
    print("done", OUT)
