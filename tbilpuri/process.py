#!/usr/bin/env python3
"""Studio retouch + dark premium grade for the Tbilpuri "Sunflower & Plum bread" photos (v2).

Outputs per photo: Instagram Stories frame 1080x1920 and a 2160x3840 master (JPEG).

Usage: python3 process.py <src_dir> <models_dir> <out_dir> [name ...]
<src_dir>    upright photos as IMG_xxxx.png (EXIF rotation applied)
<models_dir> lama_fp32.onnx (inpainting) and esrgan_general_dn05.onnx (Real-ESRGAN general x4v3,
             denoise 0.5, converted from the official .pth with tools/pth2onnx.py)

Pipeline:
  1. Real-ESRGAN x4 restores detail and removes JPEG artefacts; result is reduced to 2x
     and mixed with a little of the original for natural texture. All work happens at 2x.
  2. LaMa removes the third-party jam label; the fill is clipped to the jar silhouette so
     the jar keeps its exact shape.
  3. The black glass splashback is rebuilt as a clean backdrop (sockets, cables, glare,
     reflections removed). Product areas are protected by polygons + a luminance key.
  4. Canvas is extended upward with the same backdrop to reach 9:16.
  5. Grade in Lab: neutral white balance from real whites, tone curve on lightness only
     (hues of the package stay true), fine-detail boost without halos, gentle chroma.
"""
import os
import sys

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw

OUT_W, OUT_H = 1080, 1920
K = 2  # working scale relative to the 1717x2576 source

# Coordinates are pixels of the upright 1717x2576 source.
CONFIG = {
    "IMG_9578": dict(
        wall=[(0, 0), (1717, 0), (1717, 1028), (0, 1192)],
        protect=[[(494, 214), (1350, 300), (1362, 1300), (444, 1300), (446, 600)]],
        core=[[(522, 250), (1318, 338), (1330, 1300), (470, 1300), (468, 700)]],
        glow=(900, 650), order=1,
    ),
    "IMG_9580": dict(
        wall=[(0, 0), (1717, 0), (1717, 1383), (1100, 1398), (700, 1418), (286, 1348), (0, 1293)],
        protect=[[(720, 264), (1604, 318), (1636, 860), (1705, 1400), (1705, 1520), (660, 1520), (668, 800)],
                 [(228, 1298), (470, 1286), (622, 1328), (705, 1420), (705, 1520), (228, 1520)],
                 [(0, 1285), (300, 1340), (300, 1520), (0, 1520)]],
        core=[[(748, 300), (1570, 354), (1600, 860), (1660, 1520), (690, 1520)],
              [(0, 1305), (280, 1360), (280, 1520), (0, 1520)]],
        glow=(1150, 700), order=2,
    ),
    "IMG_9564": dict(
        wall=[(0, 0), (1717, 0), (1717, 1183), (1110, 1226), (1110, 1300), (0, 1300)],
        protect=[[(0, 40), (175, 45), (270, 240), (370, 470), (470, 680), (615, 790), (610, 880),
                  (720, 815), (772, 665), (838, 665), (882, 838), (1092, 846), (1098, 908),
                  (985, 1010), (1122, 1022), (1128, 1320), (0, 1320)]],
        core=[[(590, 900), (760, 845), (800, 700), (820, 700), (850, 860), (1050, 880), (940, 990),
               (980, 1180), (590, 1180)],
              [(0, 1045), (1108, 1045), (1112, 1320), (0, 1320)]],
        jarfix=dict(label=[[(524, 1385), (560, 1390), (600, 1402), (664, 1410), (664, 1600), (524, 1600)],
                           [(732, 1436), (800, 1414), (860, 1394), (904, 1378), (907, 1748), (732, 1748)]],
                    # everything above the front edge of the bread slices (hand traced)
                    above_bread=[(500, 1200), (920, 1200), (920, 1752), (878, 1748), (870, 1735), (862, 1720), (852, 1705),
                                 (840, 1690), (825, 1675), (812, 1660), (800, 1645), (790, 1628), (775, 1612),
                                 (760, 1603), (740, 1598), (708, 1599), (680, 1604), (652, 1597), (640, 1585), (624, 1577),
                                 (600, 1572), (572, 1573), (536, 1585), (500, 1590)],
                    jar=[(528, 1240), (898, 1240), (895, 1450), (888, 1560), (881, 1660), (879, 1752), (528, 1752)],
                    jar_x=(528, 906), tile_y=(1240, 1760), jam_x=(662, 734)),
        glow=(820, 900), order=3,
    ),
    "IMG_9553": dict(
        wall=[(0, 0), (1717, 0), (1717, 246), (0, 262)],
        protect=[], core=[],
        lama=[[(460, 938), (525, 933), (600, 910), (665, 887), (722, 866), (722, 1000), (701, 1108),
               (640, 1137), (580, 1152), (525, 1162), (478, 1152), (476, 1050), (468, 990)],
              [(371, 868), (412, 866), (414, 1104), (396, 1112), (379, 1100)]],
        jar=[(373, 850), (376, 950), (384, 1050), (399, 1120), (425, 1165), (470, 1186), (560, 1193),
             (650, 1181), (686, 1150), (698, 1095), (709, 1000), (718, 900), (721, 850)],
        glow=None, order=4,
    ),
    "IMG_9539": dict(
        wall=[(0, 0), (1717, 0), (1717, 1505), (0, 1505)],
        protect=[[(0, 296), (205, 248), (262, 192), (430, 194), (620, 228), (722, 328), (822, 478),
                  (882, 640), (1046, 646), (1044, 386), (1717, 444), (1717, 1700), (0, 1700)]],
        core=[[(0, 1160), (1010, 1100), (1010, 1520), (0, 1520)],
              [(1075, 430), (1700, 490), (1700, 1520), (1060, 1520)]],
        glow=(900, 800), order=5,
    ),
}


def sc(polys):
    return [[(x * K, y * K) for x, y in p] for p in polys]


def poly_mask(size, polys):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    for p in polys:
        d.polygon(p, fill=255)
    return np.asarray(m).astype(np.float32) / 255.0


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- restoration
def super_resolve(img, model, tile=256, pad=16):
    sess = ort.InferenceSession(model, providers=["CPUExecutionProvider"])
    x = img.astype(np.float32) / 255.0
    H, W = x.shape[:2]
    out = np.zeros((H * 4, W * 4, 3), np.float32)
    for y0 in range(0, H, tile):
        for x0 in range(0, W, tile):
            ya, xa = max(0, y0 - pad), max(0, x0 - pad)
            yb, xb = min(H, y0 + tile + pad), min(W, x0 + tile + pad)
            r = sess.run(None, {"x": x[ya:yb, xa:xb].transpose(2, 0, 1)[None]})[0][0].transpose(1, 2, 0)
            oy, ox = (y0 - ya) * 4, (x0 - xa) * 4
            h, w = min(tile, H - y0) * 4, min(tile, W - x0) * 4
            out[y0 * 4:y0 * 4 + h, x0 * 4:x0 * 4 + w] = r[oy:oy + h, ox:ox + w]
    out = np.clip(out, 0, 1)
    sr2 = cv2.resize(out, (W * K, H * K), interpolation=cv2.INTER_AREA)
    orig2 = cv2.resize(x, (W * K, H * K), interpolation=cv2.INTER_LANCZOS4)
    return np.clip((0.8 * sr2 + 0.2 * orig2) * 255 + 0.5, 0, 255).astype(np.uint8)


class Lama:
    def __init__(self, path):
        self.sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"])

    def inpaint(self, img, mask, clip=None, ctx=None):
        """Fill mask (1 = remove) per connected component in a 512 tile; paste only inside clip."""
        out = img.copy()
        H, W = mask.shape
        n, lab, stats, _ = cv2.connectedComponentsWithStats((mask > 0.5).astype(np.uint8))
        for i in range(1, n):
            x, y, w, h = stats[i, :4]
            side = min(int(max(w, h) * 2.0), W, H)
            cx, cy = x + w // 2, y + h // 2
            x0 = int(np.clip(cx - side // 2, 0, W - side))
            y0 = int(np.clip(cy - side // 2, 0, H - side))
            tile = out[y0:y0 + side, x0:x0 + side].copy()
            src_tile = tile
            if ctx is not None:  # hide distracting surroundings (towel, backdrop) from the model
                c, colour = ctx
                ct = c[y0:y0 + side, x0:x0 + side] > 0.5
                src_tile = tile.copy()
                src_tile[ct] = colour
            m = (lab[y0:y0 + side, x0:x0 + side] == i).astype(np.uint8)
            m = cv2.dilate(m, np.ones((7, 7), np.uint8))
            t512 = cv2.resize(src_tile, (512, 512), interpolation=cv2.INTER_AREA)
            m512 = (cv2.resize(m, (512, 512), interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
            inp = (t512.astype(np.float32) / 255.0).transpose(2, 0, 1)[None]
            res = self.sess.run(None, {"image": inp, "mask": m512[None, None]})[0][0].transpose(1, 2, 0)
            if res.max() <= 1.5:
                res = res * 255.0
            res = cv2.resize(np.clip(res, 0, 255).astype(np.float32), (side, side), interpolation=cv2.INTER_CUBIC)
            # put back the high-frequency grain lost by the 512 round trip
            res += np.random.default_rng(1).normal(0, 2.0, res.shape[:2] + (1,))
            a = np.clip(cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2.5) * 1.5, 0, 1)
            if clip is not None:
                a = a * clip[y0:y0 + side, x0:x0 + side]
            a = a[..., None]
            out[y0:y0 + side, x0:x0 + side] = np.clip(res * a + tile * (1 - a), 0, 255).astype(np.uint8)
        return out



def bread_mask(img, below):
    f = img.astype(np.int32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    m = (r - g > 6) & (r - b > 15) & (r - g < 40) & (lum < 140) & (lum > 20)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)) > 0
    m[:below] = False
    return m


def jar_fix(img, jf, lama):
    """Remove a wrap-around label from a jam jar seen with a bright towel beside it.
    LaMa runs on a tile that holds only the jar, flanked by mirrored jam, so it cannot copy the
    towel or the label edges; the fill is then colour-matched to the visible jam. Source scale."""
    H, W = img.shape[:2]
    jx0, jx1 = jf["jar_x"]
    ty0, ty1 = jf["tile_y"]
    mx0, mx1 = jf["jam_x"]
    label = poly_mask((W, H), jf["label"]) > 0.5
    label = cv2.dilate(label.astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
    label[:, :jx0 - 4] = False
    label[:, jx1 + 4:] = False
    label[:, mx0 + 4:mx1 - 4] = False
    inside = poly_mask((W, H), [jf["jar"]])
    label &= cv2.dilate(inside, np.ones((3, 3), np.uint8)) > 0.5
    above = cv2.erode(poly_mask((W, H), [jf["above_bread"]]), np.ones((3, 3), np.uint8)) > 0.5
    bread = ~above
    label &= above
    jar = img[ty0:ty1, jx0 - 8:jx1 + 8]
    mm = label[ty0:ty1, jx0 - 8:jx1 + 8].astype(np.float32)
    jam = img[ty0:ty1, mx0:mx1]
    th, tw = jar.shape[:2]
    padw = max(8, (th - tw) // 2)
    side = np.concatenate([jam[:, ::-1], jam, jam[:, ::-1], jam, jam[:, ::-1]], 1)[:, :padw]
    tile = np.concatenate([side, jar, side[:, ::-1]], 1)
    mt = np.concatenate([np.zeros((th, padw)), mm, np.zeros((th, padw))], 1).astype(np.float32)
    s = 512
    t = cv2.resize(tile, (s, s), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    m5 = (cv2.resize(mt, (s, s), interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
    r = lama.sess.run(None, {"image": t.transpose(2, 0, 1)[None], "mask": m5[None, None]})[0][0].transpose(1, 2, 0)
    if r.max() <= 1.5:
        r = r * 255
    r = cv2.resize(np.clip(r, 0, 255).astype(np.uint8), (tile.shape[1], tile.shape[0]), interpolation=cv2.INTER_CUBIC)
    fill = r[:, padw:padw + tw]
    # colour-match the fill to the real jam (Lab mean/std of a, b; partial L)
    ref = img[ty0 + 100:ty0 + 340, mx0:mx1].reshape(-1, 1, 3)
    fl = cv2.cvtColor(fill, cv2.COLOR_RGB2LAB).astype(np.float32)
    rl = cv2.cvtColor(ref, cv2.COLOR_RGB2LAB).astype(np.float32).reshape(-1, 3)
    sel = mm > 0.5
    fm, fs = fl[sel].mean(0), fl[sel].std(0) + 1e-3
    rm, rs = rl.mean(0), rl.std(0)
    for c, wgt in ((0, 1.0), (1, 1.0), (2, 1.0)):
        matched = (fl[..., c] - fm[c]) / fs[c] * rs[c] + rm[c]
        fl[..., c] = fl[..., c] * (1 - wgt) + matched * wgt
    fill = cv2.cvtColor(np.clip(fl, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32)
    fill += np.random.default_rng(5).normal(0, 2.0, fill.shape[:2] + (1,))
    a = cv2.GaussianBlur(mm, (0, 0), 2.0)
    a = np.clip(a * 1.4, 0, 1) * (~bread[ty0:ty1, jx0 - 8:jx1 + 8])
    a = a * cv2.erode(inside, np.ones((3, 3), np.uint8))[ty0:ty1, jx0 - 8:jx1 + 8]  # stay inside the glass
    out = img.copy()
    region = out[ty0:ty1, jx0 - 8:jx1 + 8].astype(np.float32)
    out[ty0:ty1, jx0 - 8:jx1 + 8] = np.clip(fill * a[..., None] + region * (1 - a[..., None]), 0, 255).astype(np.uint8)
    return out


# ---------------------------------------------------------------- backdrop
def backdrop(W, H, base, glow, rng):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.ones((H, W, 3), np.float32) * base[None, None, :]
    if glow is not None:
        gx, gy = glow
        r = np.sqrt(((xx - gx) / (W * 0.55)) ** 2 + ((yy - gy) / (H * 0.38)) ** 2)
        bg = bg + np.exp(-r ** 2 * 1.6)[..., None] * np.array([13, 10, 8], np.float32)
    bg = bg * (0.6 + 0.4 * smoothstep(0, H * 0.45, yy))[..., None]
    return bg + rng.normal(0, 0.7, (H, W, 1)).astype(np.float32)


def rebuild_background(img, cfg):
    H, W = img.shape[:2]
    f = img.astype(np.float32)
    wall = poly_mask((W, H), sc([cfg["wall"]]))
    protect = poly_mask((W, H), sc(cfg["protect"])) if cfg["protect"] else np.zeros((H, W), np.float32)
    core = poly_mask((W, H), sc(cfg["core"])) if cfg["core"] else np.zeros((H, W), np.float32)
    wall_only = (wall > 0.5) & (protect < 0.5)
    base = np.median(f[wall_only], axis=0) if wall_only.any() else np.array([12, 12, 13], np.float32)
    base = np.minimum(base, 13.0) * np.array([1.0, 0.98, 0.97])
    lum = cv2.GaussianBlur(f @ np.array([0.299, 0.587, 0.114], np.float32), (0, 0), 2.0)
    key = smoothstep(base.mean() + 16, base.mean() + 50, lum)
    keep = np.maximum(np.where(protect > 0.5, key, 0.0), core)
    keep = cv2.GaussianBlur(keep, (0, 0), 1.5)
    wall_f = cv2.GaussianBlur(wall, (0, 0), 10)
    return f, wall_f * (1 - keep), base


def extend_to_916(f, alpha_bg, cfg, base, rng):
    H, W = f.shape[:2]
    pad = max(0, int(round(W * OUT_H / OUT_W)) - H)
    canvas = np.zeros((H + pad, W, 3), np.float32)
    canvas[pad:] = f
    a = np.ones((H + pad, W), np.float32)
    a[pad:] = alpha_bg
    glow = None if cfg["glow"] is None else (cfg["glow"][0] * K, cfg["glow"][1] * K + pad)
    bg = backdrop(W, H + pad, base, glow, rng)
    return canvas * (1 - a[..., None]) + bg * a[..., None], a


# ---------------------------------------------------------------- grade
def grade(f, bgmask):
    x = np.clip(f / 255.0, 0, 1).astype(np.float32)
    subj = bgmask < 0.5
    # white balance from genuinely white/grey surfaces (labels, towel), mildly warm target
    mx, mn = x.max(-1), x.min(-1)
    lum = x @ np.array([0.299, 0.587, 0.114], np.float32)
    neutral = subj & (lum > 0.45) & (lum < 0.96) & ((mx - mn) < 0.07)
    if neutral.sum() > 500:
        m = x[neutral].mean(0)
        gains = np.clip(m.mean() / m, 0.94, 1.06) * np.array([1.012, 1.0, 0.982])
        x = np.clip(x * gains, 0, 1).astype(np.float32)
    lab = cv2.cvtColor(x, cv2.COLOR_RGB2LAB)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    # levels from the subject only: whites to ~96, keep blacks deep but not clipped
    lo, hi = np.percentile(L[subj], [0.3, 99.6])
    Ln = np.clip((L - lo) / max(hi - lo, 1e-3), 0, 1.05)
    Ln = 0.03 + Ln * 0.93
    # gentle S-curve + slight shadow lift so bread crumb keeps detail
    s = Ln * Ln * (3 - 2 * Ln)
    Ln = 0.78 * Ln + 0.22 * s
    Ln = Ln ** 0.96
    L2 = (Ln * 100).astype(np.float32)
    # fine detail (crumb, seeds, twine) via edge-preserving base: no halos
    base = cv2.bilateralFilter(L2.astype(np.float32), 0, 6, 5)
    L2 = L2 + (L2 - base) * 0.6
    mid = cv2.GaussianBlur(L2, (0, 0), 25)
    L2 = L2 + (L2 - mid) * 0.08
    lab = np.dstack([np.clip(L2, 0, 100), A * 1.07, B * 1.07]).astype(np.float32)
    x = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), 0, 1)
    # keep the backdrop a clean deep black after the curve
    return x


def vignette(x, strength=0.16):
    H, W = x.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H * 0.55) / (H * 0.6)) ** 2)
    return x * (1 - strength * smoothstep(0.6, 1.5, r))[..., None]


def export(x, size, sharpen, rng):
    img = np.clip(x * 255, 0, 255).astype(np.uint8)
    H, W = img.shape[:2]
    tw = int(round(H * OUT_W / OUT_H))
    if tw < W:
        x0 = (W - tw) // 2
        img = img[:, x0:x0 + tw]
    a = np.asarray(Image.fromarray(img).resize(size, Image.LANCZOS)).astype(np.float32)
    blur = cv2.GaussianBlur(a, (0, 0), 0.8)
    a = a + (a - blur) * sharpen
    a += rng.normal(0, 0.6, a.shape[:2] + (1,))  # dither against banding in the dark backdrop
    return Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8))


def main():
    src, models, out_dir = sys.argv[1:4]
    names = sys.argv[4:] or list(CONFIG)
    os.makedirs(out_dir, exist_ok=True)
    lama = Lama(os.path.join(models, "lama_fp32.onnx"))
    for name in names:
        cfg = CONFIG[name]
        rng = np.random.default_rng(7)
        img = np.asarray(Image.open(os.path.join(src, name + ".png")).convert("RGB"))
        if cfg.get("jarfix"):
            img = jar_fix(img, cfg["jarfix"], lama)
        img = super_resolve(img, os.path.join(models, "esrgan_general_dn05.onnx"))
        H, W = img.shape[:2]
        if cfg.get("lama"):
            m = poly_mask((W, H), sc(cfg["lama"]))
            clip = poly_mask((W, H), sc([cfg["jar"]]))
            clip = cv2.erode(clip, np.ones((3, 3), np.uint8))
            if cfg.get("bread_below"):
                f = img.astype(np.int32)
                r, g, b = f[..., 0], f[..., 1], f[..., 2]
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                bread = (r - g > 6) & (r - b > 15) & (r - g < 40) & (lum < 140) & (lum > 20)
                bread = cv2.morphologyEx(bread.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
                bread = cv2.morphologyEx(bread, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)) > 0
                bread[:cfg["bread_below"] * K] = False
                m[bread] = 0
            ctx = None
            if cfg.get("ctx_outside_jar"):
                inside = poly_mask((W, H), sc([cfg["jar"]])) > 0.5
                jam_px = img[inside & (m < 0.5)]
                colour = np.median(jam_px[(jam_px[:, 0].astype(int) - jam_px[:, 1] > 40)], axis=0).astype(np.uint8)
                ctx = (~inside).astype(np.float32), colour
            img = lama.inpaint(img, m, clip, ctx)
        f, alpha_bg, base = rebuild_background(img, cfg)
        canvas, bgmask = extend_to_916(f, alpha_bg, cfg, base, rng)
        x = vignette(grade(canvas, bgmask))
        stem = f"tbilpuri_story_{cfg['order']:02d}_{name}"
        export(x, (OUT_W, OUT_H), 0.35, rng).save(os.path.join(out_dir, stem + ".jpg"),
                                                   quality=96, subsampling=0, optimize=True)
        os.makedirs(os.path.join(out_dir, "hires"), exist_ok=True)
        export(x, (OUT_W * 2, OUT_H * 2), 0.2, rng).save(os.path.join(out_dir, "hires", stem + "_4k.jpg"),
                                                        quality=95, subsampling=0, optimize=True)
        print("saved", stem, flush=True)


if __name__ == "__main__":
    main()
