#!/usr/bin/env python3
"""Replace the background of a portrait photo or video with a clean studio backdrop.

Uses the MODNet portrait-matting model (Apache-2.0, ONNX). Only background pixels
change: the subject is composited back untouched through a soft alpha matte.

  python3 bgswap.py MODEL in.jpg out.png            # photo
  python3 bgswap.py MODEL in.mp4 out.mp4            # video (alpha smoothed over time)
"""
import subprocess
import sys

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageFilter

sess = None


def load(model):
    global sess
    sess = ort.InferenceSession(model, providers=["CPUExecutionProvider"])


def keep_largest(a):
    """Drop stray matte blobs (furniture the model mistook for the person): keep only the
    largest connected region of the matte, found on a 1/4-size grid."""
    h, w = a.shape
    small = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w // 4, h // 4)), np.float32) > 64
    sh, sw = small.shape
    lab = np.zeros(small.shape, np.int32)
    best, best_n, cur = 0, 0, 0
    for y0 in range(sh):
        for x0 in range(sw):
            if small[y0, x0] and not lab[y0, x0]:
                cur += 1
                stack, n = [(y0, x0)], 0
                lab[y0, x0] = cur
                while stack:
                    y, x = stack.pop()
                    n += 1
                    for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                        if 0 <= yy < sh and 0 <= xx < sw and small[yy, xx] and not lab[yy, xx]:
                            lab[yy, xx] = cur
                            stack.append((yy, xx))
                if n > best_n:
                    best, best_n = cur, n
    keep = Image.fromarray(((lab == best) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    keep = np.asarray(keep.resize((w, h), Image.BILINEAR), np.float32) / 255.0
    return a * keep


def matte(rgb):
    """rgb: HxWx3 uint8 -> HxW float alpha in 0..1."""
    h, w = rgb.shape[:2]
    s = 512 / max(h, w)
    nh, nw = max(32, int(h * s) // 32 * 32), max(32, int(w * s) // 32 * 32)
    x = np.asarray(Image.fromarray(rgb).resize((nw, nh), Image.BILINEAR), np.float32)
    x = ((x / 255.0 - 0.5) / 0.5).transpose(2, 0, 1)[None]
    a = sess.run(None, {"input": x})[0][0, 0]
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR),
                   np.float32) / 255.0
    return a


_bg = {}


def backdrop(w, h):
    """Soft studio backdrop: warm white centre fading to a pale clinic blue at the edges."""
    if (w, h) not in _bg:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.sqrt(((xx - w * 0.5) / (w * 0.75)) ** 2 + ((yy - h * 0.38) / (h * 0.85)) ** 2)
        r = np.clip(r, 0, 1)[..., None]
        centre = np.array([246, 245, 243], np.float32)
        edge = np.array([196, 210, 228], np.float32)
        bg = centre * (1 - r) + edge * r
        bg += np.random.default_rng(0).normal(0, 1.2, bg.shape)  # tiny grain against banding
        _bg[(w, h)] = np.clip(bg, 0, 255)
    return _bg[(w, h)]


def composite(rgb, a):
    # slightly tighten and feather the matte edge
    a = np.clip((a - 0.08) / 0.84, 0, 1)
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)),
                   np.float32)[..., None] / 255.0
    out = rgb.astype(np.float32) * a + backdrop(rgb.shape[1], rgb.shape[0]) * (1 - a)
    return out.astype(np.uint8)


if __name__ == "__main__":
    MODEL, SRC, OUT = sys.argv[1:4]
    load(MODEL)
    if SRC.lower().endswith((".jpg", ".jpeg", ".png")):
        rgb = np.asarray(Image.open(SRC).convert("RGB"))
        Image.fromarray(composite(rgb, keep_largest(matte(rgb)))).save(OUT)
    else:
        w, h = map(int, subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
             "-of", "csv=p=0", SRC]).decode().strip().split(","))
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", SRC, "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-"], stdout=subprocess.PIPE)
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", f"{w}x{h}", "-r", "30", "-i", "-", "-c:v", "libx264", "-crf", "14",
                                "-preset", "fast", "-pix_fmt", "yuv420p", OUT], stdin=subprocess.PIPE)
        prev = None
        while True:
            buf = dec.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            rgb = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            a = matte(rgb)
            prev = a if prev is None else 0.6 * a + 0.4 * prev  # temporal smoothing against flicker
            enc.stdin.write(composite(rgb, prev).tobytes())
        enc.stdin.close()
        enc.wait()
        dec.wait()
