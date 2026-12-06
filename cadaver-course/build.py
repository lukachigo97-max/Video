#!/usr/bin/env python3
"""Cadaver Course @ Total Charm School: fast-cut Instagram reel (1080x1920, 45 s, silent).

Usage: python3 build.py <proxy_dir> <photo.jpeg> <work_dir> <output.mp4> [voice.wav]
(set REUSE_SHOTS=1 to keep already-rendered shots in <work_dir> and only redo text/compose)
<proxy_dir> holds IMG_xxxx.mp4 clips already scaled to 1080x1920 @ 30 fps.

Look: documentary grade (contrast, deep blacks, muted colour, grain, vignette), hard cuts,
mid-shot punch-ins, white flash frames between chapters, uppercase Anton titles on black tape
with Georgian lines on the school's blue. Any visible cadaver tissue is blurred (see BLUR).
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

PROXY, PHOTO, WORK, OUT = sys.argv[1:5]  # optional 5th: mastered voiceover wav
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(WORK, exist_ok=True)
W, H, FPS = 1080, 1920, 30

BLUE = (90, 132, 192)      # "Total Charm" blue from the school logo
INK = (12, 12, 14)
WHITE = (255, 255, 255)

FONTS = os.path.join(HERE, "fonts")
F_EN = os.path.join(FONTS, "Anton-Regular.ttf")
F_KA = os.path.join(FONTS, "NotoSansGeorgian-Black.ttf")
F_KA_MED = os.path.join(FONTS, "NotoSansGeorgian-Medium.ttf")
F_MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"
LOGO_SCHOOL = os.path.join(HERE, "assets", "tcs_logo_white.png")
LOGO_CLINIC = os.path.join(HERE, "assets", "tc_clinic_logo_white.png")


def font(path, size):
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------- shots
# (clip, source start, duration, punch-in at mid-shot)
SHOTS = []  # filled in below

# Tissue blur, per clip, in proxy-frame coordinates and SOURCE time:
# clip -> list of (t_start, t_end, w, h, [(t, cx, cy), ...]) - box centre keyframes
BLUR = {}


def lerp_expr(keys):
    """Piecewise-linear ffmpeg expression in t (shot-local) for (t, v) keyframes."""
    if len(keys) == 1:
        return f"{keys[0][1]:.1f}"
    e = f"{keys[-1][1]:.1f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(keys, keys[1:]))):
        seg = f"({v0:.1f}+({v1 - v0:.1f})*(t-{t0:.3f})/{t1 - t0:.3f})"
        e = f"if(lt(t,{t1:.3f}),{seg},{e})"
    return f"if(lt(t,{keys[0][0]:.3f}),{keys[0][1]:.1f},{e})"


GRADE = (
    "eq=contrast=1.13:brightness=-0.015:saturation=0.80:gamma=0.97,"
    "colorbalance=rs=-0.02:bs=0.03:rh=0.03:bh=-0.02,"
    "vignette=angle=PI/4.6,"
    "noise=alls=7:allf=t+u"
)


# ---------------------------------------------------------------- shot-to-shot colour match
# Each shot is measured on the exact frames it uses (upper 70 % of the frame, so subtitles and
# burned captions don't count). White balance comes from near-neutral pixels (walls, gowns,
# gloves); exposure is pulled toward the median of all shots. Both are partial, so scenes keep
# some of their own character while the cuts stop jumping. Brightness is changed on luma only
# (eq), so saturation stays put.
MATCH = {}           # (clip, ss) -> ffmpeg filter string, filled by plan_match()


def shot_stats(clip, ss, d):
    import numpy as np
    w, h = 108, 192
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{ss:.3f}", "-t", f"{d:.3f}",
         "-i", os.path.join(PROXY, clip + ".mp4"), "-vf", f"fps=6,scale={w}:{h}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)[:, : h * 7 // 10].reshape(-1, 3) / 255.0
    lum = x @ [0.2126, 0.7152, 0.0722]
    sat = (x.max(1) - x.min(1)) / (x.max(1) + 1e-3)
    neu = x[(sat < 0.15) & (lum > 0.22) & (lum < 0.96)]
    g = np.ones(3)
    if len(neu) > 200:
        n = neu.mean(0)
        g = np.clip((n.mean() / n) ** 0.8, 0.9, 1.12)
    ly = np.clip(x * g, 0, 1) @ [0.2126, 0.7152, 0.0722]
    return g, float(np.median(ly)), float(np.percentile(ly, 99.5))


def plan_match():
    import numpy as np
    stats = {(c, ss): shot_stats(c, ss, d) for c, ss, d, _ in SHOTS if c != "PHOTO"}
    target = float(np.median([m for _, m, _ in stats.values()]))
    hi_t = float(np.median([hi for _, _, hi in stats.values()]))
    print(f"colour match: target median luma {target * 255:.0f}, highlights {hi_t * 255:.0f}")
    for (c, ss), (g, med, hi) in stats.items():
        k = float(np.clip((hi_t / hi) ** 0.5, 0.94, 1.08))          # half-way on highlights
        med_k = min(0.95, med * k)
        tgt = med_k * (target / med_k) ** 0.6                       # 60 % of the way
        geq = float(np.clip(np.log(med_k) / np.log(tgt), 0.8, 1.25))
        rgb = ":".join(f"{ch}='clip(val*{gc * k:.4f},0,255)'" for ch, gc in zip("rgb", g))
        MATCH[(c, ss)] = f"format=rgb24,lutrgb={rgb},format=yuv420p,eq=gamma={geq:.4f}"
        print(f"  {c}@{ss:5.2f}: wb {np.round(g, 3)} k {k:.3f} eq-gamma {geq:.3f}"
              f"  (median {med * 255:.0f} -> ~{tgt * 255:.0f})")


def shot_filter(clip, ss, d, punch):
    """Filter graph for one shot: colour match -> blur tissue -> grade -> optional punch-in."""
    chain = [f"[0:v]{MATCH[(clip, ss)]}[cm]"]
    cur = "cm"
    boxes = [b for b in BLUR.get(clip, []) if b[0] < ss + d and b[1] > ss]
    for k, (t0, t1, bw, bh, keys) in enumerate(boxes):
        lk = [(t - ss, cx) for t, cx, _ in keys]
        lky = [(t - ss, cy) for t, _, cy in keys]
        x = f"({lerp_expr(lk)})-{bw / 2:.0f}"
        y = f"({lerp_expr(lky)})-{bh / 2:.0f}"
        en = f"between(t,{t0 - ss:.3f},{t1 - ss:.3f})"
        chain.append(f"[{cur}]split[s{k}a][s{k}b]")
        chain.append(f"[s{k}b]gblur=sigma=70,gblur=sigma=40,hue=s=0.15,format=yuva420p[s{k}bl]")
        chain.append(
            f"color=black:s={W}x{H}:r={FPS}:d={d:.3f},format=gray,"
            f"drawbox=x='{x}':y='{y}':w={bw}:h={bh}:color=white:t=fill:enable='{en}',"
            f"gblur=sigma=30[s{k}m]")
        chain.append(f"[s{k}bl][s{k}m]alphamerge[s{k}am]")
        chain.append(f"[s{k}a][s{k}am]overlay=shortest=1[s{k}o]")
        cur = f"s{k}o"
    if punch:
        # hard zoom jump half way through the shot
        m = d / 2
        z = 1.16
        cw, ch = int(W / z) // 2 * 2, int(H / z) // 2 * 2
        chain.append(f"[{cur}]split[p1][p2]")
        chain.append(f"[p1]trim=0:{m:.3f},setpts=PTS-STARTPTS[pa]")
        chain.append(f"[p2]trim={m:.3f},setpts=PTS-STARTPTS,crop={cw}:{ch},"
                     f"scale={W}:{H}:flags=lanczos[pb]")
        chain.append("[pa][pb]concat=n=2:v=1[pc]")
        cur = "pc"
    chain.append(f"[{cur}]{GRADE},format=yuv420p[out]")
    return ";".join(chain)


def render_shots():
    plan_match()
    parts = []
    t_acc = 0.0
    for i, (clip, ss, d, punch) in enumerate(SHOTS):
        out = os.path.join(WORK, f"shot{i:02d}.mp4")
        # frame count from the cumulative timeline, so rounding never drifts the cuts
        n = round((t_acc + d) * FPS) - round(t_acc * FPS)
        t_acc += d
        if os.environ.get("REUSE_SHOTS") and os.path.exists(out):
            parts.append(out)
            continue
        if clip == "PHOTO":
            src = end_photo()
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", f"{d:.3f}", "-i", src,
                 "-vf", "noise=alls=5:allf=t+u,format=yuv420p", "-r", str(FPS),
                 "-frames:v", str(n), "-c:v", "libx264", "-crf", "15", "-preset", "fast", out],
                check=True)
        else:
            src_len = float(subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                 os.path.join(PROXY, clip + ".mp4")], capture_output=True, text=True).stdout)
            if ss + d > src_len - 0.02:
                sys.exit(f"shot {i}: {clip} {ss}+{d} s runs past the clip end ({src_len:.2f} s)")
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{d + 0.2:.3f}",
                 "-i", os.path.join(PROXY, clip + ".mp4"), "-an",
                 "-filter_complex", shot_filter(clip, ss, d, punch), "-map", "[out]",
                 "-r", str(FPS), "-frames:v", str(n),
                 "-c:v", "libx264", "-crf", "15", "-preset", "fast", out],
                check=True)
        parts.append(out)
    lst = os.path.join(WORK, "list.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write(f"file '{p}'\n")
    base = os.path.join(WORK, "base.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", lst, "-c", "copy", base], check=True)
    return base


# ---------------------------------------------------------------- end frame (group photo)
def end_photo():
    """Black frame with the group photo cropped to the people; text/logos sit around it
    inside Instagram's safe area (see end_text)."""
    p = os.path.join(WORK, "endphoto.png")
    from PIL import ImageEnhance
    im = Image.new("RGB", (W, H), INK)
    ph = ImageOps.exif_transpose(Image.open(PHOTO)).convert("RGB")
    ph = ph.crop((0, round(ph.height * 0.40), ph.width, round(ph.height * 0.91)))
    pw = 1000
    ph = ph.resize((pw, round(ph.height * pw / ph.width)), Image.LANCZOS)
    ph = ImageEnhance.Color(ImageEnhance.Contrast(ph).enhance(1.08)).enhance(0.85)
    im.paste(ph, ((W - pw) // 2, PHOTO_TOP))
    d = ImageDraw.Draw(im)
    y = PHOTO_TOP + ph.height
    d.rectangle(((W - pw) // 2, y, (W + pw) // 2, y + 10), fill=BLUE)
    im.save(p)
    return p


PHOTO_TOP = 560


# ---------------------------------------------------------------- text art
def tape(lines, y, name, x=60):
    """Stacked text strips, one PNG per line (so they can be staggered).
    kinds: en (big Anton on black), en_s (smaller Anton on black), ka (Georgian on blue)."""
    out = []
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    for i, (kind, text) in enumerate(lines):
        if kind in ("en", "en_s"):
            f = font(F_EN, 118 if kind == "en" else 84)
            bg, fg, px, py = INK + (235,), WHITE, 26, 16
        else:
            f = font(F_KA, 50)
            bg, fg, px, py = BLUE + (255,), WHITE, 22, 16
        size = f.size
        while tmp.textlength(text, font=f) > W - 2 * x - 2 * px - 60:
            size -= 4
            f = font(f.path, size)
        bb = tmp.textbbox((0, 0), text, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((x, y, x + tw + 2 * px, y + th + 2 * py), fill=bg)
        d.text((x + px - bb[0], y + py - bb[1]), text, font=f, fill=fg)
        p = os.path.join(WORK, f"{name}_{i}.png")
        im.save(p)
        out.append(p)
        y += th + 2 * py + 8
    return out


def chapter(num, en, ka, name):
    """Compact chapter slate, lower left (keeps faces clear): outlined number + label tapes."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fn = font(F_EN, 250)
    top = 1000
    d.text((60, top + 125), num, font=fn, fill=(0, 0, 0, 0), anchor="lm",
           stroke_width=5, stroke_fill=WHITE)
    x = 60 + d.textlength(num, font=fn) + 30
    fe = font(F_EN, 110)
    bb = d.textbbox((0, 0), en, font=fe)
    d.rectangle((x, top + 20, x + bb[2] - bb[0] + 44, top + 20 + bb[3] - bb[1] + 36), fill=INK + (235,))
    d.text((x + 22 - bb[0], top + 38 - bb[1]), en, font=fe, fill=WHITE)
    y2 = top + 20 + bb[3] - bb[1] + 44
    fk = font(F_KA, 48)
    bk = d.textbbox((0, 0), ka, font=fk)
    d.rectangle((x, y2, x + bk[2] - bk[0] + 40, y2 + bk[3] - bk[1] + 30), fill=BLUE)
    d.text((x + 20 - bk[0], y2 + 15 - bk[1]), ka, font=fk, fill=WHITE)
    p = os.path.join(WORK, name + ".png")
    im.save(p)
    return p


def label(text, y, name):
    """Small mono tag with a blue square, top-left (lower-third style kicker)."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(F_MONO, 30)
    d.rectangle((60, y, 84, y + 24), fill=BLUE)
    d.text((100, y + 12), text, font=f, fill=WHITE, anchor="lm",
           stroke_width=2, stroke_fill=(0, 0, 0, 160))
    p = os.path.join(WORK, name + ".png")
    im.save(p)
    return p


def title_hook():
    """Opening title in the lower part of the frame, so the face above stays visible."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fe = font(F_EN, 170)
    for i, w in enumerate(["CADAVER", "COURSE"]):
        y = 1185 + i * 178
        tw = d.textlength(w, font=fe)
        d.rectangle((W / 2 - tw / 2 - 26, y - 88, W / 2 + tw / 2 + 26, y + 92), fill=INK + (230,))
        d.text((W / 2, y + 3), w, font=fe, fill=WHITE, anchor="mm")
    fk = font(F_KA, 56)
    ka = "კადავერ კურსი"
    tk = d.textlength(ka, font=fk)
    d.rectangle((W / 2 - tk / 2 - 28, 1468, W / 2 + tk / 2 + 28, 1564), fill=BLUE)
    d.text((W / 2, 1516), ka, font=fk, fill=WHITE, anchor="mm")
    p = os.path.join(WORK, "hook.png")
    im.save(p)
    return p


def school_tag():
    """'Organised by' + school logo, centred."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lg = Image.open(LOGO_SCHOOL)
    lg = lg.resize((340, round(lg.height * 340 / lg.width)), Image.LANCZOS)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((W / 2 - 260, 700, W / 2 + 260, 1300), fill=(0, 0, 0, 170))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(50)))
    im.alpha_composite(lg, (W // 2 - 170, 1000 - lg.height // 2))
    d = ImageDraw.Draw(im)
    d.text((W / 2, 790), "ORGANISED BY", font=font(F_MONO, 30), fill=WHITE, anchor="mm")
    fk = font(F_KA, 40)
    ka = "ორგანიზატორი"
    tk = d.textlength(ka, font=fk)
    d.rectangle((W / 2 - tk / 2 - 20, 1200, W / 2 + tk / 2 + 20, 1272), fill=BLUE)
    d.text((W / 2, 1236), ka, font=fk, fill=WHITE, anchor="mm")
    p = os.path.join(WORK, "school.png")
    im.save(p)
    return p


def end_text():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((W / 2, 340), "THANK YOU", font=font(F_EN, 140), fill=WHITE, anchor="mm")
    fk = font(F_KA, 48)
    ka = "მადლობა ყველა მონაწილეს"
    tk = d.textlength(ka, font=fk)
    d.rectangle((W / 2 - tk / 2 - 24, 432, W / 2 + tk / 2 + 24, 516), fill=BLUE)
    d.text((W / 2, 474), ka, font=fk, fill=WHITE, anchor="mm")
    y0 = 1420  # logo row centre, under the photo
    items = [(LOGO_SCHOOL, "ORGANISED BY", "ორგანიზატორი"),
             (LOGO_CLINIC, "HOSTED AT", "მასპინძელი")]
    for i, (path, en, ka) in enumerate(items):
        lg = Image.open(path)
        lg = lg.resize((round(lg.width * 150 / lg.height), 150), Image.LANCZOS)
        cx = W / 2 + (-230 if i == 0 else 230)
        d.text((cx, y0 - 118), en, font=font(F_MONO, 24), fill=(215, 215, 220), anchor="mm")
        d.text((cx, y0 - 88), ka, font=font(F_KA_MED, 22), fill=(215, 215, 220), anchor="mm")
        im.alpha_composite(lg, (int(cx - lg.width / 2), y0 - 60))
    d.line([(W / 2, y0 - 120), (W / 2, y0 + 90)], fill=(110, 110, 118), width=2)
    p = os.path.join(WORK, "endtext.png")
    im.save(p)
    return p


SUB_Y = 1330  # centre of the Georgian subtitle line; English sits under it


def subtitle(ka, en, name):
    """Voiceover subtitle: Georgian (white, heavy outline) over English (light blue).
    Lines never shrink below a readable size; they wrap to two lines instead."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = SUB_Y
    for text, path, size, fill in ((ka, F_KA, 54, WHITE), (en.upper(), F_EN, 50, (178, 202, 240))):
        f = font(path, size)
        lines = [text]
        for sz in range(size, size - 9, -2):  # shrink a little before wrapping
            if d.textlength(text, font=font(path, sz)) <= W - 110:
                f, size = font(path, sz), sz
                break
        if d.textlength(text, font=f) > W - 110:
            words = text.split(" ")
            best = min(range(1, len(words)), key=lambda k: abs(
                d.textlength(" ".join(words[:k]), font=f) - d.textlength(" ".join(words[k:]), font=f)))
            lines = [" ".join(words[:best]), " ".join(words[best:])]
        for ln in lines:
            d.text((W / 2, y), ln, font=f, fill=fill, anchor="mm",
                   stroke_width=7, stroke_fill=(0, 0, 0, 255))
            y += size + 18
        y += 2
    # soft shadow under the lines for busy backgrounds
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh.putalpha(im.getchannel("A").point(lambda a: a * 0.55))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    out = Image.alpha_composite(sh, im)
    p = os.path.join(WORK, name + ".png")
    out.save(p)
    return p


# ---------------------------------------------------------------- timeline
TOTAL = 45.0     # set by timeline
VOICE = None     # (path to mastered voiceover wav, offset in seconds) or None
OVERLAYS = []   # (png, start, end, slide)
FLASHES = []    # times of white flash frames


def compose(base):
    args = ["ffmpeg", "-v", "error", "-y", "-i", base]
    for png, s, e, _ in OVERLAYS:
        args += ["-loop", "1", "-t", f"{e:.2f}", "-i", png]
    fc, last = [], "0:v"
    for k, (png, s, e, slide) in enumerate(OVERLAYS, start=1):
        # fast slide in from the left (6 frames, ease-out), hard cut out
        x = (f"'if(lt(t,{s + 0.2:.3f}),-{W}*pow(1-(t-{s:.3f})/0.2,3),0)'" if slide else "0")
        fc.append(f"[{last}][{k}:v]overlay=x={x}:y=0:enable='between(t,{s:.3f},{e:.3f})'[v{k}]")
        last = f"v{k}"
    fl = []
    for t in FLASHES:
        for j, a in enumerate((1.0, 0.65, 0.3)):
            t0 = t + j / FPS
            fl.append(f"drawbox=x=0:y=0:w={W}:h={H}:color=white@{a}:t=fill:"
                      f"enable='between(t,{t0:.4f},{t0 + 1 / FPS - 0.001:.4f})'")
    fc.append(f"[{last}]{','.join(fl) + ',' if fl else ''}format=yuv420p[out]")
    amap = ["-an"]
    if VOICE:
        path, off = VOICE
        k = len(OVERLAYS) + 1
        args += ["-i", path]
        # positive offset delays the voice, negative trims its leading silence
        shift = (f"adelay={round(off * 1000)}:all=1" if off >= 0 else
                 f"atrim=start={-off:.3f},asetpts=PTS-STARTPTS")
        fc.append(f"[{k}:a]{shift},apad,atrim=0:{TOTAL:.3f},"
                  f"afade=t=out:st={TOTAL - 0.6:.3f}:d=0.6[aout]")
        amap = ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    args += ["-filter_complex", ";".join(fc), "-map", "[out]", "-t", f"{TOTAL:.3f}",
             "-r", str(FPS),
             "-c:v", "libx264", "-crf", "19", "-maxrate", "12M", "-bufsize", "24M",
             "-preset", "slow", "-profile:v", "high",
             "-movflags", "+faststart"] + amap + [OUT]
    subprocess.run(args, check=True)


if __name__ == "__main__":
    import timeline  # noqa: E402  (shot list + overlays live in timeline.py)
    off = timeline.setup(sys.modules[__name__])
    if len(sys.argv) > 5:  # mastered voiceover wav (see voice.py)
        VOICE = (sys.argv[5], off)
    total = sum(s[2] for s in SHOTS)
    print("total", round(total, 3))
    base = render_shots()
    compose(base)
    print("wrote", OUT)
