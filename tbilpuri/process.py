#!/usr/bin/env python3
"""Studio retouch + dark premium grade for the Tbilpuri "Sunflower & Plum bread" photos.

Output: Instagram Stories frames, 1080x1920 JPEG.

Usage: python3 process.py <src_dir> <lama_onnx> <out_dir> [name ...]
<src_dir> holds the upright photos as IMG_xxxx.png (EXIF rotation already applied).

Per photo:
  1. LaMa inpainting removes the third-party jam label.
  2. The black glass splashback behind the product is rebuilt as a clean studio
     backdrop (sockets, cables, window glare and reflections disappear); a soft
     luminance key keeps the edges of the product, basket and tree.
  3. The canvas is extended upward with the same backdrop to reach 9:16.
  4. Grade: warm white balance, deep blacks, local contrast, vibrance, vignette.
  5. Lanczos resize to 1080x1920, sharpening, fine grain (prevents banding).
"""
import os
import sys

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw

OUT_W, OUT_H = 1080, 1920

# Coordinates are pixels of the upright 1717x2576 source.
CONFIG = {
    "IMG_9578": dict(
        wall=[(0, 0), (1717, 0), (1717, 1028), (0, 1192)],
        protect=[[(494, 214), (1350, 300), (1362, 1100), (444, 1100), (446, 600)]],
        core=[[(522, 250), (1318, 338), (1322, 1100), (472, 1100)]],
        glow=(900, 650), ev=0.10, order=1,
    ),
    "IMG_9580": dict(
        wall=[(0, 0), (1717, 0), (1717, 1383), (1100, 1398), (700, 1418), (286, 1348), (0, 1293)],
        protect=[[(720, 264), (1604, 318), (1636, 860), (1705, 1400), (1705, 1500), (660, 1500), (668, 800)],
                 [(228, 1298), (470, 1286), (622, 1328), (705, 1420), (705, 1500), (228, 1500)]],
        core=[[(748, 300), (1570, 354), (1600, 860), (1652, 1450), (692, 1450)]],
        glow=(1150, 700), ev=0.12, order=2,
    ),
    "IMG_9564": dict(
        wall=[(0, 0), (1717, 0), (1717, 1183), (1110, 1226), (1110, 1300), (0, 1300)],
        protect=[[(0, 40), (175, 45), (270, 240), (370, 470), (470, 680), (615, 790), (610, 880),
                  (720, 815), (772, 665), (838, 665), (882, 838), (1092, 846), (1098, 908),
                  (985, 1010), (1122, 1022), (1128, 1310), (0, 1310)]],
        core=[[(590, 900), (760, 845), (800, 700), (820, 700), (850, 860), (1050, 880), (940, 990),
               (980, 1180), (590, 1180)]],
        lama=[[(541, 1392), (652, 1386), (654, 1578), (600, 1572), (546, 1580)],
              [(733, 1430), (800, 1405), (893, 1384), (900, 1705), (860, 1705), (790, 1640), (736, 1606)]],
        glow=(820, 900), ev=0.30, order=3,
    ),
    "IMG_9553": dict(
        wall=[(0, 0), (1717, 0), (1717, 246), (0, 262)],
        protect=[],
        core=[],
        lama=[[(370, 945), (450, 952), (560, 922), (660, 892), (708, 884), (712, 1102),
               (655, 1155), (560, 1166), (450, 1165), (374, 1155)]],
        glow=None, ev=0.0, order=4,
    ),
    "IMG_9539": dict(
        wall=[(0, 0), (1717, 0), (1717, 1505), (0, 1505)],
        protect=[[(0, 296), (205, 248), (262, 192), (430, 194), (620, 228), (722, 328), (822, 478),
                  (882, 640), (1046, 646), (1044, 386), (1717, 444), (1717, 1700), (0, 1700)]],
        core=[],
        glow=(900, 800), ev=0.05, order=5,
    ),
}


def poly_mask(size, polys, value=255):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    for p in polys:
        d.polygon(p, fill=value)
    return np.asarray(m).astype(np.float32) / 255.0


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


class Lama:
    def __init__(self, path):
        self.sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"])

    def inpaint(self, img, mask):
        """img uint8 HxWx3, mask float HxW (1 = fill). Works per component in a 512 tile."""
        out = img.copy()
        n, lab, stats, _ = cv2.connectedComponentsWithStats((mask > 0.5).astype(np.uint8))
        H, W = mask.shape
        for i in range(1, n):
            x, y, w, h = stats[i, :4]
            side = int(max(w, h) * 2.2)
            cx, cy = x + w // 2, y + h // 2
            x0 = int(np.clip(cx - side // 2, 0, max(0, W - side)))
            y0 = int(np.clip(cy - side // 2, 0, max(0, H - side)))
            side = min(side, W - x0, H - y0)
            tile = out[y0:y0 + side, x0:x0 + side]
            m = (lab[y0:y0 + side, x0:x0 + side] == i).astype(np.uint8)
            m = cv2.dilate(m, np.ones((9, 9), np.uint8))
            t512 = cv2.resize(tile, (512, 512), interpolation=cv2.INTER_AREA)
            m512 = (cv2.resize(m, (512, 512), interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
            inp = (t512.astype(np.float32) / 255.0).transpose(2, 0, 1)[None]
            res = self.sess.run(None, {"image": inp, "mask": m512[None, None]})[0][0]
            res = res.transpose(1, 2, 0)
            if res.max() <= 1.5:
                res = res * 255.0
            res = cv2.resize(np.clip(res, 0, 255).astype(np.uint8), (side, side), interpolation=cv2.INTER_CUBIC)
            a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 3)[..., None]
            a = np.clip(a * 1.6, 0, 1)
            out[y0:y0 + side, x0:x0 + side] = (res * a + tile * (1 - a)).astype(np.uint8)
        return out


def backdrop(W, H, base, glow, rng):
    """Seamless dark studio backdrop: base colour, soft warm glow behind the product, darker corners."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.ones((H, W, 3), np.float32) * base[None, None, :]
    if glow is not None:
        gx, gy = glow
        r = np.sqrt(((xx - gx) / (W * 0.55)) ** 2 + ((yy - gy) / (H * 0.38)) ** 2)
        g = np.exp(-r ** 2 * 1.6)[..., None]
        bg = bg + g * np.array([16, 12, 9], np.float32)
    # slight darkening toward the top so the extended area fades into black
    top = smoothstep(0, H * 0.45, yy)[..., None]
    bg = bg * (0.55 + 0.45 * top)
    bg += rng.normal(0, 0.8, (H, W, 1)).astype(np.float32)
    return bg


def rebuild_background(img, cfg, rng):
    H, W = img.shape[:2]
    f = img.astype(np.float32)
    wall = poly_mask((W, H), [cfg["wall"]])
    protect = poly_mask((W, H), cfg["protect"]) if cfg["protect"] else np.zeros((H, W), np.float32)
    core = poly_mask((W, H), cfg["core"]) if cfg["core"] else np.zeros((H, W), np.float32)

    wall_only = (wall > 0.5) & (protect < 0.5)
    base = np.median(f[wall_only], axis=0) if wall_only.any() else np.array([12, 12, 13], np.float32)
    base = np.minimum(base, 14.0) * np.array([1.0, 0.97, 0.95])  # deep, slightly warm black

    lum = cv2.GaussianBlur(f @ np.array([0.299, 0.587, 0.114], np.float32), (0, 0), 1.2)
    key = smoothstep(base.mean() + 16, base.mean() + 50, lum)
    keep = np.where(protect > 0.5, key, 0.0)
    keep = np.maximum(keep, core)
    wall_f = cv2.GaussianBlur(wall, (0, 0), 6)
    keep = cv2.GaussianBlur(keep, (0, 0), 1.0)
    alpha_bg = wall_f * (1 - keep)          # 1 = show backdrop
    return f, alpha_bg, base


def extend_to_916(f, alpha_bg, cfg, base, rng):
    H, W = f.shape[:2]
    newH = int(round(W * OUT_H / OUT_W))
    pad = max(0, newH - H)
    canvas = np.zeros((H + pad, W, 3), np.float32)
    canvas[pad:] = f
    a = np.ones((H + pad, W), np.float32)
    a[pad:] = alpha_bg
    glow = cfg["glow"]
    glow = None if glow is None else (glow[0], glow[1] + pad)
    bg = backdrop(W, H + pad, base, glow, rng)
    out = canvas * (1 - a[..., None]) + bg * a[..., None]
    return out


def grade(f, ev):
    x = np.clip(f / 255.0, 0, 1)
    # warm, clean white balance
    x = x * np.array([1.025, 1.0, 0.965], np.float32) * (2 ** ev)
    x = np.clip(x, 0, 1)
    lum = x @ np.array([0.299, 0.587, 0.114], np.float32)
    # local contrast (clarity) on luminance
    blur = cv2.GaussianBlur(lum, (0, 0), 30)
    detail = lum - blur
    lum2 = np.clip(lum + detail * 0.18, 0, 1)
    ratio = (lum2 + 1e-4) / (lum + 1e-4)
    x = np.clip(x * ratio[..., None], 0, 1)
    # filmic S-curve: crushed blacks, rich mids, soft highlight roll-off
    def curve(v):
        v = np.clip((v - 0.025) / 0.965, 0, 1)
        s = v * v * (3 - 2 * v)
        return np.clip(0.62 * v + 0.38 * s, 0, 1) ** 1.04
    x = curve(x)
    # vibrance: boost less-saturated colours more, protect skin-like bread tones from going orange
    mx, mn = x.max(-1, keepdims=True), x.min(-1, keepdims=True)
    sat = mx - mn
    l = x.mean(-1, keepdims=True)
    x = np.clip(l + (x - l) * (1 + 0.22 * (1 - sat)), 0, 1)
    # split tone: cool deep shadows, warm highlights
    l = x @ np.array([0.299, 0.587, 0.114], np.float32)
    sh = (1 - smoothstep(0.0, 0.35, l))[..., None]
    hi = smoothstep(0.55, 1.0, l)[..., None]
    x = x + sh * np.array([-0.004, -0.002, 0.006]) + hi * np.array([0.012, 0.005, -0.01])
    return np.clip(x, 0, 1)


def vignette(x, strength=0.32):
    H, W = x.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H * 0.55) / (H * 0.6)) ** 2)
    v = 1 - strength * smoothstep(0.55, 1.45, r)
    return x * v[..., None]


def finish(x, rng):
    img = (np.clip(x, 0, 1) * 255).astype(np.uint8)
    H, W = img.shape[:2]
    # crop width to exact 9:16 (canvas height already matches)
    target_w = int(round(H * OUT_W / OUT_H))
    if target_w < W:
        x0 = (W - target_w) // 2
        img = img[:, x0:x0 + target_w]
    pil = Image.fromarray(img).resize((OUT_W, OUT_H), Image.LANCZOS)
    a = np.asarray(pil).astype(np.float32)
    # output sharpening (unsharp mask on luminance-ish via all channels, small radius)
    blur = cv2.GaussianBlur(a, (0, 0), 1.0)
    a = a + (a - blur) * 0.35
    # fine monochrome grain
    a += rng.normal(0, 1.6, a.shape[:2] + (1,))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def main():
    src, lama_path, out_dir = sys.argv[1:4]
    names = sys.argv[4:] or list(CONFIG)
    os.makedirs(out_dir, exist_ok=True)
    lama = Lama(lama_path)
    for name in names:
        cfg = CONFIG[name]
        rng = np.random.default_rng(7)
        img = np.asarray(Image.open(os.path.join(src, name + ".png")).convert("RGB"))
        img = cv2.fastNlMeansDenoisingColored(img, None, 3, 3, 7, 21)
        if cfg.get("lama"):
            m = poly_mask((img.shape[1], img.shape[0]), cfg["lama"])
            img = lama.inpaint(img, m)
        f, alpha_bg, base = rebuild_background(img, cfg, rng)
        canvas = extend_to_916(f, alpha_bg, cfg, base, rng)
        x = vignette(grade(canvas, cfg["ev"]))
        out = finish(x, rng)
        path = os.path.join(out_dir, f"tbilpuri_story_{cfg['order']:02d}_{name}.jpg")
        out.save(path, quality=95, subsampling=0, optimize=True)
        print("saved", path)


if __name__ == "__main__":
    main()
