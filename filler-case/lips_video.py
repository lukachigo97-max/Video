"""Retouch dry patches on the lips in every frame of the stabilised base (video only; mux audio after).
Usage: lips_video.py <base.mov> <out.mov> <start_s> [dur_s]. Run in 4 parallel chunks, concat, add audio from base."""
import subprocess, sys, time
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, __import__("os").path.dirname(__file__))
from lips import lip_mask
from lips_retouch import gblur, _box


def dil(b, r):
    return _box(_box(b.astype(np.float32), r, 0), r, 1) > 1e-3


def ero(b, r):
    return _box(_box(b.astype(np.float32), r, 0), r, 1) > 1 - 1e-3


W, H = 1080, 1920
HW, HH = 300, 230          # half-size of the working window around the lips
GX, GY = 175, 120
BAND = (480, 1560)       # lips stay between y=800..1210 in this clip


def peak(raw):
    q = np.asarray(Image.fromarray((raw * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)).astype(np.float32)
    d = gblur(q, 8)
    y, x = np.unravel_index(np.argmax(d), d.shape)
    return x * 4 + 2, y * 4 + 2, d.max()


def retouch_crop(a, raw, cx, cy, seed, smooth=0.85, colour=0.3, radius=6, grain=1.4):
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(np.float32)
    gate = np.clip((1 - np.abs(xx - cx) / GX) * 4, 0, 1) * np.clip((1 - np.abs(yy - cy) / GY) * 4, 0, 1)
    raw = raw * gate
    core = raw > 0.45
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    hue = np.where(mx == R, 60 * ((G - B) / (mx - mn + 1e-6)), 99)
    weak = (hue < 21) & (R - G > 48) & (mx > 100) & (mx < 235) & (gate > 0.5)
    core = core | (weak & dil(core, 15))
    core = ero(dil(core, 7), 7)            # close holes (pale flakes)
    core = ero(core, 2)
    m = np.asarray(Image.fromarray(core.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(2.5))).astype(np.float32) / 255
    ws = (raw * ero(raw > 0.5, 4)) ** 2
    num = gblur(a * ws[..., None], radius)
    den = gblur(ws, radius)[..., None]
    sm = np.where(den > 0.02, num / np.maximum(den, 1e-4), a)
    have = np.clip((den[..., 0] - 0.02) / 0.06, 0, 1)
    lum = np.array([0.3, 0.59, 0.11], np.float32)
    d = a @ lum - sm @ lum
    k = (m * smooth * have * np.clip((d + 14) / 10, 0, 1))[..., None]
    out = a * (1 - k) + sm * k
    rng = np.random.default_rng(seed)
    out += rng.normal(0, grain, a.shape[:2])[..., None].astype(np.float32) * k
    kc = (m * colour)[..., None]
    grey = out.mean(-1, keepdims=True)
    out = out * (1 - kc) + (grey + (out - grey) * 0.75) * 0.95 * kc
    return out


def main(src, dst, start=0.0, dur=None, limit=None):
    sf = int(round(start * 30))
    trim = f"trim=start_frame={sf}" + (f":end_frame={sf + int(round(dur * 30))}" if dur else "") + ",setpts=PTS-STARTPTS"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", trim, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30",
                            "-i", "-", "-map", "0:v", "-c:v", "libx264", "-preset", "slow", "-crf", "14",
                            "-pix_fmt", "yuv420p", dst], stdin=subprocess.PIPE)
    c = None
    n, t0 = 0, time.time()
    while True:
        buf = dec.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        f = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        a = f.astype(np.float32)
        raw = np.zeros((H, W), np.float32)
        raw[BAND[0]:BAND[1]] = lip_mask(a[BAND[0]:BAND[1]])
        px, py, strength = peak(raw)
        if strength > 0.02:
            c = np.array([px, py], float) if c is None or np.hypot(*(np.array([px, py]) - c)) > 120 else c * 0.6 + np.array([px, py]) * 0.4
        out = f.copy()
        if c is not None:
            cx, cy = int(c[0]), int(c[1])
            x0, x1 = max(0, cx - HW), min(W, cx + HW)
            y0, y1 = max(0, cy - HH), min(H, cy + HH)
            r = retouch_crop(a[y0:y1, x0:x1], raw[y0:y1, x0:x1], cx - x0, cy - y0, n + int(start * 1000))
            out[y0:y1, x0:x1] = np.clip(r + 0.5, 0, 255).astype(np.uint8)
        enc.stdin.write(out.tobytes())
        n += 1
        if n % 100 == 0:
            print(n, f"{(time.time() - t0) / n:.2f}s/frame", flush=True)
        if limit and n >= limit:
            break
    enc.stdin.close(); enc.wait(); dec.kill()
    print("done", n)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]) if len(sys.argv) > 4 else None,
         int(sys.argv[5]) if len(sys.argv) > 5 else None)
