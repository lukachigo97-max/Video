"""Smooth dry/flaky patches on the lips in one frame (test tool). Usage: lips_retouch.py in.png out.png"""
import sys
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, __import__("os").path.dirname(__file__))
from lips import lip_mask

def _box(x, r, axis):
    c = np.cumsum(np.pad(x, [(r + 1, r) if i == axis else (0, 0) for i in range(x.ndim)], mode="edge"), axis=axis)
    hi = np.take(c, range(2 * r + 1, c.shape[axis]), axis=axis)
    lo = np.take(c, range(0, c.shape[axis] - 2 * r - 1), axis=axis)
    return (hi - lo) / (2 * r + 1)


def gblur(x, r):
    """~Gaussian blur (3 box passes per axis) on float arrays."""
    x = x.astype(np.float32)
    b = max(1, int(round(r * 0.6)))
    for axis in (0, 1):
        for _ in range(3):
            x = _box(x, b, axis)
    return x


def lip_region(a):
    raw = lip_mask(a)
    # keep only the main lip blob: stray reddish bits in the moustache have little mass around them
    dens = gblur(raw, 30)
    keep = np.clip((dens / (dens.max() + 1e-6) - 0.25) / 0.1, 0, 1)
    core = ((raw * keep) > 0.45).astype(np.uint8) * 255
    # hysteresis: paler/shinier lip pixels (dry patches, highlights) count if they touch the core
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    hue = np.where(mx == R, 60 * ((G - B) / (mx - mn + 1e-6)), 99)
    weak = (hue < 21) & (R - G > 48) & (mx > 100) & (mx < 235)
    near = np.asarray(Image.fromarray(core).filter(ImageFilter.MaxFilter(31))) > 0
    core = np.maximum(core, (weak & near).astype(np.uint8) * 255)
    mi = Image.fromarray(core)
    # close holes (pale dry flakes fail the colour test) without growing past the lip edge
    mi = mi.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15))
    mi = mi.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(2.5))
    return np.asarray(mi).astype(np.float32) / 255, raw * keep


def retouch(a, smooth=0.85, colour=0.3, radius=6, grain=1.4, seed=1):
    m, raw = lip_region(a)
    # reference lip colour from the lip interior only (no skin, no beard, no flakes)
    ri = Image.fromarray((raw * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9))
    ws = (np.asarray(ri).astype(np.float32) / 255) ** 2
    num = gblur(a * ws[..., None], radius)
    den = gblur(ws, radius)[..., None]
    smooth_img = np.where(den > 0.02, num / np.maximum(den, 1e-4), a)
    have = np.clip((den[..., 0] - 0.02) / 0.06, 0, 1)
    # replace pixels that are lip-like or paler (dry flakes); keep anything clearly darker
    # than the surrounding lip (lip edge, skin, mouth line) so the outline stays sharp
    lum = lambda x: x @ np.array([0.3, 0.59, 0.11], np.float32)
    d = lum(a) - lum(smooth_img)
    keep_dark = np.clip((d + 14) / 10, 0, 1)
    k = (m * smooth * have * keep_dark)[..., None]
    out = a * (1 - k) + smooth_img * k
    # a little grain so it doesn't look plastic
    rng = np.random.default_rng(seed)
    out += rng.normal(0, grain, a.shape[:2])[..., None].astype(np.float32) * k
    # gentle colour softening
    kc = (m * colour)[..., None]
    grey = out.mean(-1, keepdims=True)
    target = (grey + (out - grey) * 0.75) * 0.95
    out = out * (1 - kc) + target * kc
    return out, m

if __name__ == "__main__":
    a = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float32)
    out, m = retouch(a)
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(sys.argv[2])
    Image.fromarray((m * 255).astype(np.uint8)).save(sys.argv[2] + ".mask.png")
