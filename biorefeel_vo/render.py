#!/usr/bin/env python3
"""BioReFeel reel v3: Georgian voiceover, word-by-word captions, animated graphics.

Usage: python3 render.py <proxy_dir> <vo.wav> <out.mp4> [--preview START END] [--stills t1,t2,..]
<proxy_dir> holds IMG_99xx.mp4 clips at 1080x1920 / 30 fps.
"""
import json
import math
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import sfx

HERE = os.path.dirname(os.path.abspath(__file__))
PROXY, VO, OUT = sys.argv[1:4]
W, H, FPS = 1080, 1920, 30
END = 47.42

TEAL = (0, 168, 184)
TEAL_LIGHT = (120, 228, 238)
DARK = (8, 34, 40)
WHITE = (255, 255, 255)

FD = os.path.join(HERE, "fonts")
GE = {w: os.path.join(FD, f"NotoSansGeorgian-{w}.ttf") for w in (500, 700, 800, 900)}
EN = {w: os.path.join(FD, f"Montserrat-{w}.ttf") for w in (500, 700, 800, 900)}
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
_fc = {}


def font(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]


# ===================================================================== easing / helpers
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out_cubic(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_out_back(x, s=1.9):
    x = clamp(x)
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


def is_ge(ch):
    return 0x10A0 <= ord(ch) <= 0x10FF or 0x1C90 <= ord(ch) <= 0x1CBF


def runs(text):
    out = []
    for ch in text:
        g = is_ge(ch) or (out and out[-1][0] and ch == " ")
        if out and out[-1][0] == g:
            out[-1][1] += ch
        else:
            out.append([g, ch])
    return out


def mixed_width(d, text, size, gw, ew):
    return sum(d.textlength(c, font=font(GE[gw] if g else EN[ew], size)) for g, c in runs(text))


def draw_mixed(d, x, y, text, size, gw, ew, fill, stroke=0, stroke_fill=None, anchor="ls"):
    for g, c in runs(text):
        f = font(GE[gw] if g else EN[ew], size)
        d.text((x, y), c, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)
        x += d.textlength(c, font=f)
    return x


def emoji_img(ch, height):
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10, 10), ch, font=font(EMOJI, 109), embedded_color=True)
    im = im.crop(im.getbbox())
    return im.resize((int(im.width * height / im.height), height), Image.LANCZOS)


def to_bgra(im):
    a = np.asarray(im.convert("RGBA"))
    return np.ascontiguousarray(a[..., [2, 1, 0, 3]])


def shadowed(im, radius=10, offset=(0, 6), alpha=150, pad=30):
    """Return a new RGBA image with a soft drop shadow behind `im`."""
    w, h = im.size
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = im.getchannel("A").point(lambda v: v * alpha // 255)
    sh.paste((0, 0, 0, 255), (pad + offset[0], pad + offset[1]), a)
    out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(radius)))
    out.alpha_composite(im, (pad, pad))
    return out


def glow(im, color, radius=22, strength=1.0, pad=50):
    w, h = im.size
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    g = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = im.getchannel("A").point(lambda v: int(min(255, v * strength)))
    g.paste(color + (255,), (pad, pad), a)
    g = g.filter(ImageFilter.GaussianBlur(radius))
    out = Image.alpha_composite(out, g)
    out = Image.alpha_composite(out, g)
    out.alpha_composite(im, (pad, pad))
    return out


class Patch:
    """A BGRA sprite placed by its centre."""

    def __init__(self, im):
        self.a = to_bgra(im) if isinstance(im, Image.Image) else im
        self.h, self.w = self.a.shape[:2]


def blend(frame, patch, cx, cy, opacity=1.0, scale=1.0):
    if opacity <= 0.003:
        return
    arr = patch.a
    if abs(scale - 1) > 0.004:
        nw, nh = max(1, int(patch.w * scale)), max(1, int(patch.h * scale))
        arr = cv2.resize(arr, (nw, nh), interpolation=cv2.INTER_LINEAR if scale > 1 else cv2.INTER_AREA)
    h, w = arr.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    fx0, fy0, fx1, fy1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    sub = arr[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    a = sub[..., 3:4].astype(np.float32) * (opacity / 255.0)
    reg = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    frame[fy0:fy1, fx0:fx1] = (reg + (sub[..., :3].astype(np.float32) - reg) * a).astype(np.uint8)


# ===================================================================== timeline data
TL = json.load(open(os.path.join(HERE, "timeline.json")))
WORDS = TL["words"]

# (clip, src_start, t0, t1, options)
SHOTS = [
    ("IMG_9948", 0.30, 0.00, 1.35, dict(punch=0.10, focus=(0.42, 0.36))),
    ("IMG_9961", 0.80, 1.35, 2.63, dict(punch=0.10)),
    ("IMG_9949", 0.00, 2.63, 3.58, dict(punch=0.10, focus=(0.55, 0.40))),
    ("IMG_9958", 0.50, 3.58, 4.83, dict(punch=0.10)),
    ("IMG_9954", 0.30, 4.83, 6.95, dict(punch=0.06)),
    ("IMG_9950", 0.40, 6.95, 9.30, dict(whip=True)),
    ("IMG_9921", 0.30, 9.30, 11.00, dict(punch=0.10)),
    ("IMG_9924", 4.30, 11.00, 12.84, dict(whip=True, freeze=(11.87, 12.84))),
    ("IMG_9952", 2.30, 12.84, 14.86, dict(punch=0.06)),
    ("IMG_9959", 0.30, 14.86, 16.43, dict(punch=0.10)),
    ("IMG_9962", 0.50, 16.43, 18.40, dict(punch=0.06)),
    ("IMG_9955", 0.10, 18.40, 20.30, dict(whip=True, freeze=(18.45, 19.30))),
    ("IMG_9956", 1.00, 20.30, 22.20, dict(punch=0.10)),
    ("IMG_9958", 2.00, 22.20, 24.20, dict(whip=True, freeze=(22.33, 23.25))),
    ("IMG_9953", 0.30, 24.20, 26.00, dict(punch=0.10)),
    ("IMG_9960", 1.00, 26.00, 27.85, dict(punch=0.06)),
    ("IMG_9964", 0.50, 27.85, 29.17, dict(punch=0.0, impact=27.96)),
    ("IMG_9961", 1.55, 29.17, 30.98, dict(punch=0.10)),
    ("IMG_9962", 4.00, 30.98, 33.95, dict(punch=0.06)),
    ("IMG_9948", 1.10, 33.95, 35.75, dict(whip=True, focus=(0.42, 0.36), impact=34.11)),
    ("IMG_9957", 0.30, 35.75, 37.25, dict(punch=0.06)),
    ("IMG_9950", 2.90, 37.25, 38.80, dict(punch=0.10)),
    ("IMG_9954", 2.30, 38.80, 40.90, dict(punch=0.10)),
    ("IMG_9960", 3.40, 40.90, 43.45, dict(whip=True)),
    ("IMG_9942", 0.00, 43.45, END, dict(punch=0.06)),
]
WHIP = 0.10  # seconds each side of a whip cut

# ===================================================================== colour
_gains = {}


def wb_gains(clip):
    if clip in _gains:
        return _gains[clip]
    acc, n = np.zeros(3), 0
    for t in (0.4, 1.2, 2.2):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", os.path.join(PROXY, clip + ".mp4"),
                            "-frames:v", "1", "-vf", "scale=270:480", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           capture_output=True)
        if len(r.stdout) != 270 * 480 * 3:
            continue
        px = np.frombuffer(r.stdout, np.uint8).reshape(-1, 3).astype(np.float32)
        m = (px.sum(1) > 540) & (px.max(1) - px.min(1) < 60)
        acc += px[m].sum(0)
        n += m.sum()
    if n == 0:
        g = np.ones(3)
    else:
        mean = acc / n
        g = np.clip(mean.mean() / mean, 1 / 1.25, 1.25)
    # LUT per channel (BGR order): white balance, then a gentle S-curve
    x = np.arange(256, dtype=np.float32) / 255
    luts = []
    for gi in g[::-1]:
        y = np.clip(x * gi, 0, 1)
        y = y + 0.045 * np.sin(2 * np.pi * y) * -1 * 0.5 + 0.0  # mild contrast
        y = np.clip(y, 0, 1)
        luts.append((y * 255).astype(np.uint8))
    _gains[clip] = np.stack(luts, 1)[:, None, :]  # 256x1x3 for cv2.LUT
    print("wb", clip, np.round(g, 3))
    return _gains[clip]


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIGNETTE = (1 - 0.22 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.72)) ** 2)).clip(0.7, 1)
VIGNETTE = cv2.merge([VIGNETTE] * 3)


# ===================================================================== source frames
class Clip:
    def __init__(self, name, start, dur):
        n = int(math.ceil(dur * FPS)) + 2
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-i", os.path.join(PROXY, name + ".mp4"),
                            "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           capture_output=True, check=True)
        buf = np.frombuffer(r.stdout, np.uint8)
        self.frames = buf.reshape(-1, H, W, 3)
        lut = wb_gains(name)
        self.frames = np.stack([cv2.LUT(f, lut) for f in self.frames])

    def at(self, t):
        i = int(round(t * FPS))
        return self.frames[min(max(i, 0), len(self.frames) - 1)]


def shot_at(t):
    for i, s in enumerate(SHOTS):
        if s[2] <= t < s[3]:
            return i
    return len(SHOTS) - 1


def warp(img, scale, cx, cy, dx=0.0, dy=0.0):
    """Scale about the focus point (cx, cy in px), with sub-pixel accuracy."""
    M = np.float32([[scale, 0, (1 - scale) * cx + dx], [0, scale, (1 - scale) * cy + dy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def shake_offset(t, t0, amp=16, dur=0.28):
    if not (t0 <= t < t0 + dur):
        return 0.0, 0.0
    k = 1 - (t - t0) / dur
    return amp * k * math.sin(t * 97), amp * k * math.cos(t * 83)


def base_frame(t, clips):
    i = shot_at(t)
    name, src, t0, t1, o = SHOTS[i]
    clip = clips[i]
    local = t - t0
    fr = o.get("freeze")
    frozen = False
    if fr:
        if fr[0] <= t < fr[1]:
            local = fr[0] - t0
            frozen = True
        elif t >= fr[1]:
            local -= fr[1] - fr[0]
    img = clip.at(local)
    fx, fy = o.get("focus", (0.5, 0.45))
    cx, cy = fx * W, fy * H
    dur = t1 - t0
    z = 1.0 + 0.045 * (t - t0) / dur                                    # slow push
    p = o.get("punch", 0)
    if p:
        z += p * (1 - ease_out_cubic((t - t0) / 0.24))
    imp = o.get("impact")
    if imp and t >= imp:
        z += 0.12 * (1 - ease_out_cubic((t - imp) / 0.3))
    if frozen:
        z += 0.05 * ease_out_cubic((t - fr[0]) / (fr[1] - fr[0]))
    dx, dy = (0, 0)
    for it in (27.96, 34.11):
        sx, sy = shake_offset(t, it)
        dx, dy = dx + sx, dy + sy

    # whip transitions: zoom-blur out of the previous shot and into this one
    whip_amt = 0.0
    if o.get("whip") and local < WHIP:
        whip_amt = 1 - local / WHIP
    elif i + 1 < len(SHOTS) and SHOTS[i + 1][4].get("whip") and t1 - t < WHIP:
        whip_amt = 1 - (t1 - t) / WHIP
    if whip_amt > 0:
        zz = z + 0.28 * whip_amt
        acc = np.zeros((H, W, 3), np.float32)
        for k in range(4):
            acc += warp(img, zz * (1 + 0.035 * whip_amt * k), cx, cy, dx, dy)
        out = (acc / 4).astype(np.uint8)
    else:
        out = warp(img, z, cx, cy, dx, dy)
    if frozen:
        k = ease_out_cubic((t - fr[0]) / 0.18)
        out = cv2.addWeighted(out, 1 - 0.42 * k, np.zeros_like(out), 0, 0)
    return (out.astype(np.float32) * VIGNETTE).astype(np.uint8)


# ===================================================================== captions
EXCLUDE = set()
for i, w in enumerate(WORDS):
    c = w["chunk"]
    if c in (4, 6, 7, 8):              # replaced by graphics
        EXCLUDE.add(i)
    if c == 2 and w["s"] < 12.80:      # "ასი მილიგრამი ჰიალურონის მჟავა" -> ingredient card
        EXCLUDE.add(i)
    if c == 3 and w["w"] == "ამინომჟავები":
        EXCLUDE.add(i)
EMOJI_AFTER = {"დატენიანებული": "💧", "მომწერეთ": "📩"}
SPARKLE_WORD = "ბზინვარე,"


def build_pages():
    pages, cur = [], []
    idx = [i for i in range(len(WORDS)) if i not in EXCLUDE]
    for n, i in enumerate(idx):
        w = WORDS[i]
        cur.append(i)
        nxt = idx[n + 1] if n + 1 < len(idx) else None
        chars = sum(len(WORDS[j]["w"]) for j in cur)
        brk = (len(cur) >= 2 or chars > 15 or w["w"][-1] in ",.?!—" or nxt is None
               or WORDS[nxt]["chunk"] != w["chunk"] or WORDS[nxt]["s"] - w["e"] > 0.45
               or (nxt is not None and chars + len(WORDS[nxt]["w"]) > 18))
        if brk:
            pages.append(cur)
            cur = []
    out = []
    for k, pg in enumerate(pages):
        s = WORDS[pg[0]]["s"] - 0.04
        e = WORDS[pg[-1]]["e"] + 0.30
        if k + 1 < len(pages):
            e = min(e, WORDS[pages[k + 1][0]]["s"] - 0.04)
        out.append({"idx": pg, "s": s, "e": min(e, 45.45)})
    return out


PAGES = build_pages()
CAP_Y = 1265
_page_cache = {}


def render_page(pg, active):
    key = (tuple(pg["idx"]), active)
    if key in _page_cache:
        return _page_cache[key]
    tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    size = 84
    texts = [WORDS[i]["w"] for i in pg["idx"]]
    while True:
        widths = [mixed_width(tmp, t, size, 900, 900) for t in texts]
        ems = [EMOJI_AFTER.get(t.strip(",.?!")) for t in texts]
        total = sum(widths) + 26 * (len(texts) - 1) + sum(size + 10 for e in ems if e)
        if total <= 820 or size <= 60:
            break
        size -= 4
    padx, top, bot = 18, int(size * 0.98), int(size * 0.38)
    im = Image.new("RGBA", (int(total) + 2 * padx + 20, top + bot + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x, base = padx + 10, top + 10
    for k, (t, wd, em) in enumerate(zip(texts, widths, ems)):
        if pg["idx"][k] == active:
            d.rounded_rectangle((x - 14, base - top + 4, x + wd + 14, base + bot - 2), 20, fill=TEAL + (255,))
            draw_mixed(d, x, base, t, size, 900, 900, WHITE, stroke=0)
        else:
            draw_mixed(d, x, base, t, size, 900, 900, WHITE, stroke=6, stroke_fill=(0, 0, 0, 255))
        x += wd
        if em:
            e = emoji_img(em, int(size * 0.9))
            im.alpha_composite(e, (int(x + 10), int(base - size * 0.82)))
            x += size + 10
        x += 26
    p = Patch(shadowed(im, radius=9, offset=(0, 6), alpha=140))
    _page_cache[key] = p
    return p


def draw_captions(frame, t):
    for pg in PAGES:
        if pg["s"] <= t < pg["e"]:
            active = pg["idx"][0]
            for i in pg["idx"]:
                if WORDS[i]["s"] <= t + 0.02:
                    active = i
            pt = render_page(pg, active)
            a = (t - pg["s"]) / 0.16
            sc = 0.80 + 0.20 * ease_out_back(a) if a < 1 else 1.0
            blend(frame, pt, W / 2 - 10, CAP_Y, opacity=clamp(a * 3), scale=sc)
            return


# English line under the captions: (start, end, text)
ENGLISH = [
    (0.20, 4.83, "Want glowing, hydrated, healthy skin for the New Year?"),
    (4.83, 6.95, "Then watch this video till the end"),
    (7.05, 10.95, "BioReFeel — a new, unique product by CMed Aesthetics"),
    (12.84, 14.86, "in three molecular weights"),
    (14.86, 18.40, "hydrates both the surface and the deep layers of the skin"),
    (19.30, 22.10, "Amino acids improve skin structure and firm it"),
    (23.40, 27.75, "Succinic acid restores tissue at a cellular level and gives it new life"),
    (35.86, 38.70, "Want this treatment?"),
    (38.89, 40.90, "Send me a direct message"),
    (40.98, 45.45, "Online or in-person consultation, and we plan your treatment together"),
]
_en_cache = {}


def english_patch(text):
    if text in _en_cache:
        return _en_cache[text]
    tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    f = font(EN[700], 34)
    words, lines, cur = text.split(), [], ""
    for w in words:
        tt = (cur + " " + w).strip()
        if tmp.textlength(tt, font=f) <= 760:
            cur = tt
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    lw = max(tmp.textlength(l, font=f) for l in lines)
    lh = 46
    im = Image.new("RGBA", (int(lw) + 48, lh * len(lines) + 22), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), 22, fill=(0, 0, 0, 120))
    for k, l in enumerate(lines):
        d.text((im.width / 2, 11 + lh * k + lh / 2), l, font=f, fill=(255, 255, 255, 240), anchor="mm")
    p = Patch(im)
    _en_cache[text] = p
    return p


def draw_english(frame, t):
    for s, e, text in ENGLISH:
        if s <= t < e:
            p = english_patch(text)
            a = clamp((t - s) / 0.15) * clamp((e - t) / 0.12)
            blend(frame, p, W / 2 - 10, CAP_Y + 92 + p.h / 2, opacity=a)
            return


# ===================================================================== graphics
def text_img(text, size, gw=900, ew=900, fill=WHITE, stroke=0, stroke_fill=None, tracking=0):
    tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    if tracking:
        f = font(EN[ew], size)
        wd = sum(tmp.textlength(c, font=f) for c in text) + tracking * (len(text) - 1)
    else:
        wd = mixed_width(tmp, text, size, gw, ew)
    im = Image.new("RGBA", (int(wd) + 2 * stroke + 8, int(size * 1.45) + 2 * stroke), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    base = int(size * 1.08) + stroke
    if tracking:
        x = stroke + 4
        for c in text:
            d.text((x, base), c, font=font(EN[ew], size), fill=fill, anchor="ls",
                   stroke_width=stroke, stroke_fill=stroke_fill)
            x += tmp.textlength(c, font=font(EN[ew], size)) + tracking
    else:
        draw_mixed(d, stroke + 4, base, text, size, gw, ew, fill, stroke, stroke_fill)
    return im.crop(im.getbbox()) if im.getbbox() else im


def pill(w, h, fill, radius=None):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), radius or h // 2, fill=fill)
    return im


# ---- ingredient cards (shown during freeze frames)
CARDS = [
    (11.87, 12.84, "01", "ჰიალურონის მჟავა", "HYALURONIC ACID", "3 მოლეკულური წონა · 3 molecular weights"),
    (18.45, 19.30, "02", "ამინომჟავები", "AMINO ACIDS", "სტრუქტურა და სიმკვრივე · structure & firmness"),
    (22.33, 23.25, "03", "ქარვის მჟავა", "SUCCINIC ACID", "უჯრედული აღდგენა · cellular renewal"),
]
_card_cache = {}


def card_parts(c):
    if c[2] in _card_cache:
        return _card_cache[c[2]]
    num = text_img(c[2], 190, ew=900, fill=(0, 0, 0, 0), stroke=5, stroke_fill=TEAL_LIGHT + (255,))
    num = glow(num, TEAL, radius=16, strength=0.8)
    name = shadowed(text_img(c[3], 92, gw=900), radius=12, alpha=170)
    en = text_img(c[4], 40, ew=800, fill=TEAL_LIGHT, tracking=6)
    det = shadowed(text_img(c[5], 32, gw=500, ew=500, fill=(235, 245, 246)), radius=8, alpha=150)
    parts = [Patch(num), Patch(name), Patch(en), Patch(det)]
    _card_cache[c[2]] = parts
    return parts


def draw_cards(frame, t):
    for c in CARDS:
        s, e = c[0], c[1]
        if s <= t < e + 0.18:
            num, name, en, det = card_parts(c)
            out = clamp((t - e) / 0.18) if t >= e else 0
            ys = [640, 800, 885, 950]
            for k, (p, y) in enumerate(zip((num, name, en, det), ys)):
                a = ease_out_cubic((t - s - 0.05 * k) / 0.22)
                op = a * (1 - out)
                blend(frame, p, W / 2, y + 40 * (1 - a) - 30 * out, opacity=op, scale=1 - 0.08 * out)
            # underline grows
            u = ease_out_cubic((t - s - 0.1) / 0.3)
            if u > 0:
                bar = Patch(pill(max(4, int(260 * u)), 8, TEAL_LIGHT + (255,)))
                blend(frame, bar, W / 2, 1000, opacity=1 - out)


# ---- ingredient tracker chip (open loop)
TRACK = [(10.30, 0, "3 აქტიური კომპონენტი", "3 active ingredients"),
         (12.84, 1, "ჰიალურონის მჟავა", "Hyaluronic acid"),
         (19.30, 2, "ამინომჟავები", "Amino acids"),
         (23.25, 3, "ქარვის მჟავა", "Succinic acid")]
TRACK_END = 27.90
_track_cache = {}


def track_patch(state):
    if state in _track_cache:
        return _track_cache[state]
    _, n, ge, en = TRACK[state]
    tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    w1 = mixed_width(tmp, ge, 34, 800, 800)
    w2 = tmp.textlength(en, font=font(EN[700], 24))
    w = int(max(w1, w2)) + 190
    im = pill(w, 104, (0, 0, 0, 150), radius=30)
    d = ImageDraw.Draw(im)
    for k in range(3):
        cx = 36 + k * 34
        if k < n:
            d.ellipse((cx - 12, 52 - 12, cx + 12, 52 + 12), fill=TEAL_LIGHT + (255,))
        else:
            d.ellipse((cx - 11, 52 - 11, cx + 11, 52 + 11), outline=(255, 255, 255, 200), width=3)
    if n:
        d.text((150, 30), f"{n:02d}/03", font=font(EN[800], 20), fill=TEAL_LIGHT, anchor="lm")
        draw_mixed(d, 150, 74, ge, 34, 800, 800, WHITE)
        d.text((150 + w1 + 14, 72), en, font=font(EN[700], 22), fill=(220, 235, 238), anchor="ls")
        im2 = Image.new("RGBA", (int(150 + w1 + 14 + tmp.textlength(en, font=font(EN[700], 22)) + 30), 104))
        im = pill(im2.width, 104, (0, 0, 0, 150), radius=30)
        d = ImageDraw.Draw(im)
        for k in range(3):
            cx = 36 + k * 34
            if k < n:
                d.ellipse((cx - 12, 40, cx + 12, 64), fill=TEAL_LIGHT + (255,))
            else:
                d.ellipse((cx - 11, 41, cx + 11, 63), outline=(255, 255, 255, 200), width=3)
        d.text((150, 30), f"{n:02d}/03", font=font(EN[800], 20), fill=TEAL_LIGHT, anchor="lm")
        draw_mixed(d, 150, 80, ge, 34, 800, 800, WHITE)
        d.text((150 + w1 + 14, 78), en, font=font(EN[700], 22), fill=(220, 235, 238), anchor="ls")
    else:
        draw_mixed(d, 150, 56, ge, 32, 800, 800, WHITE)
        d.text((150, 86), en, font=font(EN[700], 22), fill=(220, 235, 238), anchor="ls")
    p = Patch(im)
    _track_cache[state] = p
    return p


def draw_tracker(frame, t):
    if not (TRACK[0][0] <= t < TRACK_END + 0.2):
        return
    st = max(k for k, s in enumerate(TRACK) if s[0] <= t)
    if any(c[0] <= t < c[1] for c in CARDS):   # hide while the big card is up
        return
    p = track_patch(st)
    since = t - TRACK[st][0]
    sc = 0.85 + 0.15 * ease_out_back(since / 0.2) if since < 0.2 else 1.0
    op = clamp(since / 0.12) * (1 - clamp((t - TRACK_END) / 0.2))
    blend(frame, p, 48 + p.w / 2, 300, opacity=op, scale=sc)


# ---- name tag
def draw_nametag(frame, t, s=4.85, e=6.95):
    if not (s <= t < e):
        return
    if "nt" not in _track_cache:
        tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        w = int(max(tmp.textlength("Dr. Luka Chigogidze", font=font(EN[800], 36)),
                    mixed_width(tmp, "ექიმი ლუკა ჩიგოგიძე", 26, 700, 700))) + 120
        im = pill(w, 104, (0, 0, 0, 150), radius=30)
        d = ImageDraw.Draw(im)
        d.ellipse((24, 30, 68, 74), fill=TEAL + (255,))
        d.line([(36, 52), (44, 61), (58, 43)], fill=WHITE, width=5, joint="curve")
        d.text((88, 50), "Dr. Luka Chigogidze", font=font(EN[800], 36), fill=WHITE, anchor="ls")
        draw_mixed(d, 88, 84, "ექიმი ლუკა ჩიგოგიძე", 26, 700, 700, TEAL_LIGHT)
        _track_cache["nt"] = Patch(im)
    p = _track_cache["nt"]
    a = ease_out_cubic((t - s) / 0.3)
    op = clamp((e - t) / 0.2)
    blend(frame, p, 48 + p.w / 2 - 300 * (1 - a), 300, opacity=a * op)


# ---- "შედეგი?" impact
def draw_result_q(frame, t, s=27.96, e=29.12):
    if not (s - 0.02 <= t < e + 0.15):
        return
    if "rq" not in _track_cache:
        g = glow(text_img("შედეგი?", 170, gw=900), TEAL, radius=26, strength=1.2)
        _track_cache["rq"] = (Patch(g), Patch(text_img("THE RESULT?", 54, ew=900, fill=TEAL_LIGHT, tracking=8)))
    a, b = _track_cache["rq"]
    k = (t - s) / 0.14
    sc = 1.5 - 0.5 * ease_out_cubic(k)
    out = clamp((t - e) / 0.15)
    blend(frame, a, W / 2, 860, opacity=clamp(k * 2) * (1 - out), scale=sc * (1 + 0.3 * out))
    blend(frame, b, W / 2, 1000, opacity=clamp((t - s - 0.12) / 0.15) * (1 - out))


# ---- results checklist
CHECKS = [(29.17, "ღრმა დატენიანება", "Deep hydration", "💧"),
          (30.12, "მკვრივი კანი", "Firmer skin", None),
          (31.76, "ბზინვარე, ახალგაზრდული იერი", "Glowing, rejuvenated look", "✨")]
CHECK_END = 33.95


def check_patch(k):
    key = ("chk", k)
    if key in _track_cache:
        return _track_cache[key]
    _, ge, en, em = CHECKS[k]
    tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    size = 42
    while mixed_width(tmp, ge, size, 800, 800) > 600:
        size -= 2
    im = pill(840, 128, (255, 255, 255, 242), radius=36)
    d = ImageDraw.Draw(im)
    d.ellipse((24, 26, 100, 102), fill=TEAL + (255,))
    d.line([(44, 64), (57, 78), (81, 50)], fill=WHITE, width=8, joint="curve")
    draw_mixed(d, 124, 70, ge, size, 800, 800, DARK)
    d.text((124, 106), en, font=font(EN[700], 26), fill=TEAL, anchor="ls")
    if em:
        im.alpha_composite(emoji_img(em, 58), (840 - 90, 35))
    p = Patch(shadowed(im, radius=12, alpha=110))
    _track_cache[key] = p
    return p


def draw_checklist(frame, t):
    if not (CHECKS[0][0] - 0.05 <= t < CHECK_END + 0.15):
        return
    if "rh" not in _track_cache:
        im = pill(330, 62, TEAL + (255,))
        d = ImageDraw.Draw(im)
        draw_mixed(d, 26, 42, "შედეგი", 30, 800, 800, WHITE)
        d.text((150, 41), "· RESULT", font=font(EN[800], 26), fill=WHITE, anchor="ls")
        _track_cache["rh"] = Patch(im.crop(im.getbbox()))
    out = clamp((t - CHECK_END) / 0.15)
    hp = _track_cache["rh"]
    blend(frame, hp, 60 + hp.w / 2, 990, opacity=clamp((t - CHECKS[0][0] + 0.05) / 0.15) * (1 - out))
    for k, (s, *_r) in enumerate(CHECKS):
        if t < s - 0.04:
            continue
        p = check_patch(k)
        a = (t - s + 0.04) / 0.24
        x = W / 2 - 10 + 140 * (1 - ease_out_cubic(a))
        blend(frame, p, x, 1100 + k * 148, opacity=clamp(a * 2) * (1 - out),
              scale=0.9 + 0.1 * ease_out_back(a))


# ---- "no extra volume" stamp
def draw_stamp(frame, t, s=34.11, e=35.70):
    if not (s <= t < e + 0.15):
        return
    if "st" not in _track_cache:
        ge = text_img("ზედმეტი მოცულობის გარეშე", 58, gw=900)
        en = text_img("NO EXTRA VOLUME", 44, ew=900, fill=DARK, tracking=6)
        w = max(ge.width, en.width) + 90
        im = Image.new("RGBA", (w, 230), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w - 1, 229), 26, fill=TEAL + (250,))
        d.rounded_rectangle((26, 132, w - 27, 206), 18, fill=(255, 255, 255, 245))
        im.alpha_composite(ge, ((w - ge.width) // 2, 34))
        im.alpha_composite(en, ((w - en.width) // 2, 169 - en.height // 2))
        im = shadowed(im, radius=16, alpha=150).rotate(4, resample=Image.BICUBIC, expand=True)
        _track_cache["st"] = Patch(im)
    p = _track_cache["st"]
    k = (t - s) / 0.13
    sc = 1.7 - 0.7 * ease_out_cubic(k) if k < 1 else 1.0 + 0.012 * math.sin((t - s) * 6)
    out = clamp((t - e) / 0.15)
    blend(frame, p, W / 2, 1180, opacity=clamp(k * 3) * (1 - out), scale=sc)


# ---- DM button
def draw_dm(frame, t, s=38.89, e=40.90):
    if not (s - 0.05 <= t < e + 0.15):
        return
    if "dm" not in _track_cache:
        im = pill(700, 150, (255, 255, 255, 248))
        d = ImageDraw.Draw(im)
        d.ellipse((22, 20, 132, 130), fill=TEAL + (255,))
        # paper plane icon
        d.polygon([(52, 76), (108, 50), (88, 104), (76, 84)], fill=WHITE)
        d.polygon([(52, 76), (76, 84), (108, 50)], fill=(220, 245, 248))
        draw_mixed(d, 160, 80, "მომწერეთ", 54, 900, 900, DARK)
        d.text((162, 120), "Send me a DM", font=font(EN[700], 30), fill=TEAL, anchor="ls")
        badge = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        bd.ellipse((0, 0, 63, 63), fill=(239, 68, 68, 255))
        bd.text((32, 33), "1", font=font(EN[800], 34), fill=WHITE, anchor="mm")
        _track_cache["dm"] = (Patch(shadowed(im, radius=16, alpha=120)), Patch(badge))
    p, badge = _track_cache["dm"]
    k = (t - s + 0.05) / 0.22
    out = clamp((t - e) / 0.15)
    pulse = 1 + 0.035 * math.sin((t - s) * 2 * math.pi * 1.6) if k >= 1 else 0.85 + 0.15 * ease_out_back(k)
    blend(frame, p, W / 2 - 10, 1010, opacity=clamp(k * 2) * (1 - out), scale=pulse)
    kb = (t - s - 0.12) / 0.18
    if kb > 0:
        blend(frame, badge, W / 2 - 10 + 330 * pulse, 1010 - 66 * pulse, opacity=clamp(kb * 2) * (1 - out),
              scale=0.4 + 0.6 * ease_out_back(kb, 2.6))


# ---- sparkles
def star_patch(size, color):
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, r, q = s / 2, s / 2 * 0.95, s * 0.06
    d.polygon([(c, c - r), (c + q, c - q), (c + r, c), (c + q, c + q), (c, c + r), (c - q, c + q),
               (c - r, c), (c - q, c - q)], fill=color + (255,))
    return Patch(glow(im, TEAL_LIGHT, radius=size // 2, strength=0.9, pad=size).resize(
        (s // 2 + size, s // 2 + size), Image.LANCZOS))


SPARK_STARS = [star_patch(26, WHITE), star_patch(18, (230, 255, 255)), star_patch(34, WHITE)]
rs = np.random.default_rng(3)
SPARKS = []
for t0, (cx, cy, rad) in ((0.58, (390, 600, 260)), (31.74, (560, 640, 330)), (45.50, (540, 700, 380))):
    for _ in range(14):
        SPARKS.append((t0 + rs.uniform(0, 0.5), cx + rs.uniform(-rad, rad), cy + rs.uniform(-rad * 0.8, rad * 0.8),
                       rs.integers(0, 3), rs.uniform(0.45, 0.8)))


def draw_sparkles(frame, t):
    for t0, x, y, k, life in SPARKS:
        a = (t - t0) / life
        if 0 <= a <= 1:
            env = math.sin(math.pi * a)
            blend(frame, SPARK_STARS[k], x, y, opacity=env, scale=0.4 + 0.8 * env)


# ---- flashes
FLASHES = [(0.0, 0.85, 0.22), (2.63, 0.55, 0.18), (27.96, 0.6, 0.2)]


def draw_flash(frame, t):
    for t0, amp, d in FLASHES:
        if t0 <= t < t0 + d:
            a = amp * (1 - (t - t0) / d) ** 2
            cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255), a, 0, dst=frame)


# ---- end card
def draw_endcard(frame, t, s=45.45):
    if t < s:
        return
    k = ease_out_cubic((t - s) / 0.35)
    wash = np.empty_like(frame)
    wash[:] = (38, 30, 4)  # BGR dark teal
    cv2.addWeighted(frame, 1 - 0.74 * k, wash, 0.74 * k, 0, dst=frame)
    if "end" not in _track_cache:
        logo = glow(text_img("BioReFeel®", 124, ew=900), TEAL, radius=30, strength=1.1)
        name_ge = shadowed(text_img("ექიმი ლუკა ჩიგოგიძე", 60, gw=900), alpha=120)
        name_en = text_img("DR. LUKA CHIGOGIDZE", 34, ew=800, fill=TEAL_LIGHT, tracking=5)
        dm = pill(760, 110, (255, 255, 255, 250))
        d = ImageDraw.Draw(dm)
        dm.alpha_composite(emoji_img("📩", 56), (34, 27))
        draw_mixed(d, 112, 70, "მომწერეთ", 44, 900, 900, DARK)
        wge = mixed_width(d, "მომწერეთ", 44, 900, 900)
        d.text((112 + wge + 18, 68), "· DM for a consultation", font=font(EN[700], 28), fill=TEAL, anchor="ls")
        dm = dm.crop((0, 0, int(min(760, 112 + wge + 18 + d.textlength("· DM for a consultation",
                                                                       font=font(EN[700], 28)) + 40)), 110))
        dm2 = pill(dm.width, 110, (255, 255, 255, 250))
        dm2.alpha_composite(dm)
        sub = text_img("ონლაინ ან პირისპირ · Online or in-person", 30, gw=500, ew=500, fill=(225, 240, 242))
        disc = text_img("შედეგი ინდივიდუალურია · Individual results may vary", 22, gw=500, ew=500,
                        fill=(170, 200, 205))
        _track_cache["end"] = [(Patch(logo), 700), (Patch(name_ge), 880), (Patch(name_en), 960),
                               (Patch(dm2), 1100), (Patch(sub), 1200), (Patch(disc), 1480)]
    for i, (p, y) in enumerate(_track_cache["end"]):
        a = (t - s - 0.12 - 0.08 * i) / 0.3
        blend(frame, p, W / 2, y + 30 * (1 - ease_out_cubic(a)), opacity=clamp(a * 1.5),
              scale=(0.85 + 0.15 * ease_out_back(a)) if i in (0, 3) else 1.0)


# ===================================================================== audio
def build_audio(path_out, duration):
    sr = sfx.SR
    ev = [(0.02, sfx.shutter(), "start"), (2.63, sfx.shutter(-20), "start"),
          (0.58, sfx.shimmer(1.0, -26), "start"), (31.74, sfx.shimmer(1.0, -25), "start"),
          (4.85, sfx.pop(-26), "start"), (10.30, sfx.pop(-24, 700, 300), "start"),
          (26.76, sfx.riser(1.2, -21), "start"), (27.96, sfx.impact(-15), "start"),
          (34.11, sfx.impact(-14), "start"), (38.92, sfx.chime(-19), "start"),
          (45.50, sfx.shimmer(1.4, -24, 34), "start")]
    for s in SHOTS:
        if s[4].get("whip"):
            ev.append((s[2], sfx.whoosh(0.5, -21), "center"))
    for c in CARDS:
        ev.append((c[0], sfx.pop(-21, 1100, 300), "start"))
    for t0, *_r in CHECKS:
        ev.append((t0, sfx.pop(-22, 950 + 120 * CHECKS.index((t0, *_r)), 320), "start"))
    track = sfx.build_track(ev, duration)
    vo = subprocess.run(["ffmpeg", "-v", "error", "-i", VO, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                        capture_output=True, check=True).stdout
    vo = np.frombuffer(vo, np.float32)
    mix = np.zeros(int(duration * sr), np.float32)
    mix[:min(len(vo), len(mix))] += vo[:len(mix)]
    mix += track
    raw = path_out + ".f32"
    mix.tofile(raw)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", raw,
                    "-af", "alimiter=limit=0.89:attack=3:release=50,loudnorm=I=-14:TP=-1.5:LRA=9",
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", path_out], check=True)
    os.remove(raw)


# ===================================================================== main
def render_frame(t, clips):
    f = base_frame(t, clips).copy()
    draw_flash(f, t)
    draw_sparkles(f, t)
    draw_cards(f, t)
    draw_tracker(f, t)
    draw_nametag(f, t)
    draw_result_q(f, t)
    draw_checklist(f, t)
    draw_stamp(f, t)
    draw_dm(f, t)
    draw_captions(f, t)
    draw_english(f, t)
    draw_endcard(f, t)
    return f


def main():
    args = sys.argv[4:]
    t_start, t_end = 0.0, END
    stills = None
    if "--preview" in args:
        i = args.index("--preview")
        t_start, t_end = float(args[i + 1]), float(args[i + 2])
    if "--stills" in args:
        stills = [float(x) for x in args[args.index("--stills") + 1].split(",")]

    needed = range(len(SHOTS))
    if stills is not None:
        needed = sorted({shot_at(t) for t in stills})
    else:
        needed = [i for i, s in enumerate(SHOTS) if s[3] > t_start and s[2] < t_end]
    clips = {}

    def get_clip(i):
        if i not in clips:
            name, src, t0, t1, o = SHOTS[i]
            fr = o.get("freeze")
            dur = (t1 - t0) - ((fr[1] - fr[0]) if fr else 0)
            for k in list(clips):           # keep memory bounded
                if k < i - 1:
                    del clips[k]
            clips[i] = Clip(name, src, dur + 0.1)
        return clips

    if stills is not None:
        os.makedirs(OUT, exist_ok=True)
        for t in stills:
            cl = get_clip(shot_at(t))
            cv2.imwrite(os.path.join(OUT, f"still_{t:06.2f}.jpg"), render_frame(t, cl), [cv2.IMWRITE_JPEG_QUALITY, 88])
        return

    wav = OUT + ".audio.wav"
    build_audio(wav, END)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-ss", f"{t_start:.3f}", "-t", f"{t_end - t_start:.3f}", "-i", wav,
         "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
         "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "256k",
         "-movflags", "+faststart", "-shortest", OUT], stdin=subprocess.PIPE)
    n0, n1 = int(round(t_start * FPS)), int(round(t_end * FPS))
    for n in range(n0, n1):
        t = n / FPS
        cl = get_clip(shot_at(t))
        enc.stdin.write(render_frame(t, cl).tobytes())
        if n % 150 == 0:
            print(f"frame {n}/{n1}", flush=True)
    enc.stdin.close()
    enc.wait()
    os.remove(wav)
    print("done", OUT)


if __name__ == "__main__":
    main()
