"""Build Instagram-feed (4:5) before/after images from the photos in collage/src.

Each output is one before/after pair, side by side. Faces are aligned so both
halves show the face at the same size and position; the eyes are blurred.
The photos are not retouched.

Run collage/landmarks.py first, then: python3 collage/build.py
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).parent
SRC, OUT = HERE / "src", HERE / "output"
LM = json.loads((HERE / "landmarks.json").read_text())

# (output name, before, after, view)  view: front | left | right  (direction the face points, on screen)
PAIRS = [
    ("patient1_front", "IMG_0486", "IMG_0491", "front"),
    ("patient1_side", "IMG_0487", "IMG_0492", "right"),
    ("patient2_front", "IMG_9038", "IMG_9048", "front"),
    ("patient2_side_left", "IMG_9040", "IMG_9051", "left"),
    ("patient2_side_right", "IMG_9045", "IMG_9053", "right"),
    ("patient3_front", "IMG_0227", "IMG_0236", "front"),
    ("patient3_side", "IMG_0229", "IMG_0239", "left"),
]

W, H = 1080, 1350
MARGIN, GAP, TOP = 40, 14, 40
PW = (W - 2 * MARGIN - GAP) // 2
PH = 1120
RADIUS = 22

BG = (246, 243, 238)          # soft ivory
INK = (31, 42, 68)            # deep navy text
ACCENT = (36, 96, 184)        # royal blue from the clinic's scrubs
MUTED = (138, 142, 150)

FONT_DIR = Path("/usr/share/fonts/opentype/inter")
F_LABEL = ImageFont.truetype(str(FONT_DIR / "Inter-SemiBold.otf"), 27)
F_NOTE = ImageFont.truetype(str(FONT_DIR / "Inter-Regular.otf"), 19)


def load(name):
    return ImageOps.exif_transpose(Image.open(SRC / f"{name}.jpg")).convert("RGB")


def face_geom(lm, view):
    pts = np.array(lm["all"])
    fh = float(np.linalg.norm(np.subtract(lm["chin"], lm["forehead"])))
    r_c, l_c = np.mean(lm["r_eye"], 0), np.mean(lm["l_eye"], 0)
    cx = (pts[:, 0].min() + pts[:, 0].max()) / 2
    cy = (pts[:, 1].min() + pts[:, 1].max()) / 2
    angle = 0.0
    if view == "front":  # level the eye line on straight-on shots
        dx, dy = l_c - r_c
        angle = math.degrees(math.atan2(dy, dx))
    bw = (pts[:, 0].max() - pts[:, 0].min()) / fh
    bh = (pts[:, 1].max() - pts[:, 1].min()) / fh
    return np.array([cx, cy]), fh, angle, bw, bh


def window_corners(center, fh, angle, hf, dx, dy, ph):
    """Source-image corners of the crop window. hf = window height in face heights."""
    s = ph / (hf * fh)                  # source px -> panel px
    a = math.radians(angle)
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    origin = center + rot @ np.array([dx * fh, dy * fh])
    hw, hh = PW / 2 / s, ph / 2 / s
    return [origin + rot @ np.array(c) for c in [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]], origin, s, rot


def fits(img, corners):
    w, h = img.size
    return all(-1 <= x <= w + 1 and -1 <= y <= h + 1 for x, y in corners)


def choose_framing(items, view):
    """Find one framing (panel height, zoom, offset in face units) that fits both photos
    of a pair and keeps the whole face visible in both."""
    pref_dx = {"front": 0.0, "left": 0.12, "right": -0.12}[view]  # leave room for the back of the head
    half_w = max(bw for *_, bw, bh in items) / 2 * 1.02
    half_h = max(bh for *_, bw, bh in items) / 2
    for ph in range(PH, 520, -20):
        best = None
        for hf in np.arange(2.45, 1.0, -0.05):
            ww = hf * PW / ph / 2
            for dy in np.arange(0.12, -0.4, -0.02):
                if dy - hf / 2 > -half_h - 0.01 or dy + hf / 2 < half_h + 0.01:
                    continue
                for dx in np.arange(-0.3, 0.31, 0.02):
                    if abs(dx) + half_w > ww:
                        continue
                    if all(fits(img, window_corners(c, fh, ang, hf, dx, dy, ph)[0])
                           for img, c, fh, ang, _, _ in items):
                        cost = abs(dx - pref_dx) * 2 + abs(dy - 0.1)
                        if best is None or cost < best[0]:
                            best = (cost, hf, dx, dy)
            if best:
                return ph, *(float(v) for v in best[1:])
    raise RuntimeError("no framing fits")


def render_panel(img, center, fh, angle, hf, dx, dy, ph):
    corners, origin, s, rot = window_corners(center, fh, angle, hf, dx, dy, ph)
    # panel point q -> source point p = origin + rot @ ((q - panel_center) / s)
    m = rot / s
    off = origin - m @ np.array([PW / 2, ph / 2])
    big = img.transform((PW * 2, ph * 2), Image.AFFINE,
                        (m[0, 0] / 2, m[0, 1] / 2, off[0], m[1, 0] / 2, m[1, 1] / 2, off[1]),
                        resample=Image.BICUBIC)
    panel = big.resize((PW, ph), Image.LANCZOS)

    def to_panel(p):
        return rot.T @ (np.asarray(p) - origin) * s + np.array([PW / 2, ph / 2])
    return panel, to_panel


def blur_eyes(panel, lm, to_panel, fh_panel):
    ph = panel.height
    r = np.array([to_panel(p) for p in lm["r_eye"]])
    l = np.array([to_panel(p) for p in lm["l_eye"]])
    rc, lc = r.mean(0), l.mean(0)
    pts = np.vstack([r, l])
    axis = lc - rc
    ang = math.atan2(axis[1], axis[0])
    u = np.array([math.cos(ang), math.sin(ang)])
    v = np.array([-u[1], u[0]])
    mid = (rc + lc) / 2
    along = (pts - mid) @ u
    across = (pts - mid) @ v
    pad = 0.07 * fh_panel
    x0, x1 = along.min() - pad, along.max() + pad
    half_h = max(across.max(), -across.min()) + 0.055 * fh_panel
    band_c = mid + u * (x0 + x1) / 2
    length = x1 - x0

    # draw the rotated rounded band as a mask, supersampled for smooth edges
    ss = 3
    mask = Image.new("L", (PW * ss, ph * ss), 0)
    band = Image.new("L", (int(length * ss), int(2 * half_h * ss)), 0)
    ImageDraw.Draw(band).rounded_rectangle([0, 0, band.width - 1, band.height - 1],
                                           radius=int(half_h * ss), fill=255)
    band = band.rotate(-math.degrees(ang), expand=True, resample=Image.BICUBIC)
    mask.paste(band, (int(band_c[0] * ss - band.width / 2), int(band_c[1] * ss - band.height / 2)))
    mask = mask.resize((PW, ph), Image.LANCZOS).filter(ImageFilter.GaussianBlur(fh_panel * 0.012))

    blurred = panel.filter(ImageFilter.GaussianBlur(fh_panel * 0.045))
    blurred = blurred.filter(ImageFilter.GaussianBlur(fh_panel * 0.03))
    return Image.composite(blurred, panel, mask)


def rounded(ph):
    ss = 4
    m = Image.new("L", (PW * ss, ph * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, PW * ss - 1, ph * ss - 1], radius=RADIUS * ss, fill=255)
    return m.resize((PW, ph), Image.LANCZOS)


def spaced(draw, xy_center, text, font, fill, tracking):
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = xy_center[0] - total / 2
    for ch, w in zip(text, widths):
        draw.text((x, xy_center[1]), ch, font=font, fill=fill, anchor="lm")
        x += w + tracking


def build(name, before, after, view):
    items = []
    for key in (before, after):
        img = load(key)
        items.append((img, *face_geom(LM[key], view)))
    ph, hf, dx, dy = choose_framing(items, view)
    top = TOP + (PH - ph) // 2   # shorter panels sit centred

    canvas = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(canvas)
    mask = rounded(ph)
    for i, (key, (img, c, fh, ang, _, _)) in enumerate(zip((before, after), items)):
        panel, to_panel = render_panel(img, c, fh, ang, hf, dx, dy, ph)
        panel = blur_eyes(panel, LM[key], to_panel, float(ph / hf))
        x = MARGIN + i * (PW + GAP)
        canvas.paste(panel, (x, top), mask)

    # labels
    label_y = top + ph + 52
    for i, text in enumerate(("BEFORE", "AFTER")):
        cx = MARGIN + i * (PW + GAP) + PW / 2
        spaced(draw, (cx, label_y), text, F_LABEL, INK, 7)
        draw.rounded_rectangle([cx - 18, label_y + 26, cx + 18, label_y + 29], radius=2, fill=ACCENT)
    # thin divider between labels
    draw.line([(W / 2, label_y - 16), (W / 2, label_y + 16)], fill=(205, 205, 210), width=2)
    draw.text((W / 2, H - 34), "Individual results may vary", font=F_NOTE, fill=MUTED, anchor="mm")

    OUT.mkdir(exist_ok=True)
    path = OUT / f"{name}.jpg"
    canvas.save(path, quality=95, subsampling=0)
    print(f"{path.name}: panel h {ph}, zoom {hf:.2f} face-heights, offset ({dx:+.2f}, {dy:+.2f})")


if __name__ == "__main__":
    for p in PAIRS:
        build(*p)
