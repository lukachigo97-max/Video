"""Cinematic OR reel engine.

Decodes clips with ffmpeg and retimes them with RIFE frame interpolation
(constant speed or smooth speed ramps). A virtual camera moves over every
source: keyframed path, roll, impact shake, handheld drift and optional
stabilisation. Stills are animated with depth parallax (Depth Anything V2).
Each shot is then graded (teal or black & white), given its transitions
(zoom-through, whip pan, light flash, dip), finished (halation, bloom,
vignette, grain) and encoded as 1080x1920 H.264.

Shots render in parallel worker processes, one H.264 segment each. The
segments are joined without re-encoding.

All image maths is float32 RGB in [0, 1], display-referred (BT.709 gamma).
"""
from __future__ import annotations

import hashlib
import json
import math
import multiprocessing as mp
import os
import subprocess
import time
import zlib

import cv2
import numpy as np

FPS = 30
CANVAS = (1080, 1920)                      # w, h of every output file
LAYOUTS = {'band': (1080, 540), 'full': (1080, 1920)}
REC709 = np.array([0.2126, 0.7152, 0.0722], np.float32)

cv2.setNumThreads(4)


# ------------------------------------------------------------------ helpers
def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ease(t, kind='linear'):
    t = min(max(t, 0.0), 1.0)
    if kind == 'linear':
        return t
    if kind == 'inout':
        return 0.5 - 0.5 * math.cos(math.pi * t)
    if kind == 'out':
        return math.sin(0.5 * math.pi * t)
    if kind == 'in':
        return 1.0 - math.cos(0.5 * math.pi * t)
    raise ValueError(kind)


def pchip(xs, ys, x):
    """Monotone cubic interpolation (Fritsch-Carlson)."""
    xs = np.asarray(xs, np.float64)
    ys = np.asarray(ys, np.float64)
    h = np.diff(xs)
    d = np.diff(ys) / h
    m = np.empty_like(ys)
    m[0], m[-1] = d[0], d[-1]
    for k in range(1, len(xs) - 1):
        if d[k - 1] * d[k] <= 0:
            m[k] = 0.0
        else:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    x = np.asarray(x, np.float64)
    k = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
    t = (x - xs[k]) / h[k]
    h00 = (1 + 2 * t) * (1 - t) ** 2
    h10 = t * (1 - t) ** 2
    h01 = t * t * (3 - 2 * t)
    h11 = t * t * (t - 1)
    return h00 * ys[k] + h10 * h[k] * m[k] + h01 * ys[k + 1] + h11 * h[k] * m[k + 1]


def kf_smooth(kf, x):
    """Monotone-cubic keyframes: kf = [(x, v1, v2, ...), ...] with increasing x."""
    if len(kf) == 1:
        return [float(v) for v in kf[0][1:]]
    xs = [k[0] for k in kf]
    x = min(max(x, xs[0]), xs[-1])
    return [float(pchip(xs, [k[j] for k in kf], x)) for j in range(1, len(kf[0]))]


def kf_linear(kf, x):
    """Piecewise-linear keyframes: kf = [(x, v1, v2, ...), ...]."""
    kf = sorted(kf)
    if x <= kf[0][0]:
        return list(kf[0][1:])
    if x >= kf[-1][0]:
        return list(kf[-1][1:])
    for (t0, *p0), (t1, *p1) in zip(kf[:-1], kf[1:]):
        if t0 <= x <= t1:
            f = (x - t0) / max(t1 - t0, 1e-9)
            return [u + (v - u) * f for u, v in zip(p0, p1)]


_G = np.linspace(0.0, 1.0, 65536)
_TO_LIN = np.where(_G <= 0.04045, _G / 12.92, ((_G + 0.055) / 1.055) ** 2.4).astype(np.float32)
_TO_GAM = np.where(_G <= 0.0031308, _G * 12.92, 1.055 * _G ** (1 / 2.4) - 0.055).astype(np.float32)


def lut16(x, lut):
    return lut[(np.clip(x, 0.0, 1.0) * 65535.0 + 0.5).astype(np.uint16)]


def to_lin(x):
    return lut16(x, _TO_LIN)


def to_gamma(x):
    return lut16(x, _TO_GAM)


def luma(img):
    return cv2.transform(img, REC709.reshape(1, 3))


def ellipse_r(w, h, cx, cy, rx, ry):
    """Normalised elliptical radius over a w x h grid (centre/radii in 0..1 units)."""
    x = (np.arange(w, dtype=np.float32) + 0.5) / w
    y = (np.arange(h, dtype=np.float32) + 0.5) / h
    return np.sqrt(((x[None, :] - cx) / rx) ** 2 + ((y[:, None] - cy) / ry) ** 2)


def even(v):
    return max(2, int(round(v / 2.0)) * 2)


# ------------------------------------------------------------------ media io
def probe(path):
    out = subprocess.run(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
         'stream=width,height,r_frame_rate,pix_fmt,color_range:stream_side_data=rotation:'
         'format=duration', '-of', 'json', path],
        capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = j['streams'][0]
    rot = 0
    for sd in s.get('side_data_list', []) or []:
        if 'rotation' in sd:
            rot = int(sd['rotation'])
    w, h = s['width'], s['height']
    if abs(rot) % 180 == 90:
        w, h = h, w
    num, den = map(int, s['r_frame_rate'].split('/'))
    rng = 'pc' if (s.get('color_range') == 'pc' or s['pix_fmt'].startswith('yuvj')) else 'tv'
    return dict(w=w, h=h, fps=num / den, dur=float(j['format']['duration']), range=rng)


class Reader:
    """Streams a cropped, scaled RGB region of a clip from t0 (frames by index)."""

    def __init__(self, path, t0, dur, crop_px, size, rng):
        rw, rh, rx, ry = crop_px
        W, H = size
        vf = (f'crop={rw}:{rh}:{rx}:{ry},scale={W}:{H}:flags=lanczos+accurate_rnd+full_chroma_int:'
              f'in_color_matrix=bt709:in_range={rng},format=rgb48le')
        self.p = subprocess.Popen(
            ['ffmpeg', '-v', 'error', '-ss', f'{max(t0, 0):.4f}', '-i', path, '-t', f'{dur:.4f}',
             '-vf', vf, '-an', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
        self.W, self.H = W, H
        self.n = 0
        self.buf = {}

    def _read(self):
        nb = self.W * self.H * 6
        b = self.p.stdout.read(nb)
        if len(b) < nb:
            return None
        return np.frombuffer(b, np.uint16).reshape(self.H, self.W, 3).astype(np.float32) * (1 / 65535.0)

    def get(self, k):
        while self.n <= k:
            f = self._read()
            if f is None:
                break
            self.buf[self.n] = f
            self.n += 1
            for old in [i for i in self.buf if i < self.n - 4]:
                del self.buf[old]
        return self.buf[min(k, self.n - 1)]

    def close(self):
        if self.p.poll() is None:
            self.p.kill()
        self.p.stdout.close()
        self.p.wait()


def grab_frame(path, t, rng='tv'):
    """One full-resolution RGB float frame of a clip at time t."""
    info = probe(path)
    r = Reader(path, t, 0.2, (info['w'], info['h'], 0, 0), (info['w'], info['h']), rng)
    f = r.get(0)
    r.close()
    return f


def load_image(path):
    im = cv2.imread(path, cv2.IMREAD_COLOR)          # applies EXIF orientation
    return np.ascontiguousarray(im[:, :, ::-1]).astype(np.float32) / 255.0


_X264 = ['-c:v', 'libx264', '-tune', 'grain', '-profile:v', 'high', '-level:v', '4.2', '-g', str(FPS * 2),
         '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']
_SILENCE = ['-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000']


class Encoder:
    """rgb24 frames in, BT.709 yuv420p H.264 out (optionally with a silent stereo track)."""

    def __init__(self, path, n_frames, crf=18, preset='slow', audio=True, threads=0):
        W, H = CANVAS
        cmd = ['ffmpeg', '-v', 'error', '-y',
               '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-']
        if audio:
            cmd += _SILENCE[:2] + ['-t', f'{n_frames / FPS:.3f}'] + _SILENCE[2:] + ['-map', '0:v', '-map', '1:a']
        cmd += ['-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                '-preset', preset, '-crf', str(crf)] + _X264
        if threads:
            cmd += ['-threads', str(threads)]
        cmd += ['-c:a', 'aac', '-b:a', '96k'] if audio else ['-an']
        cmd += ['-movflags', '+faststart', path]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def write(self, rgb8):
        self.p.stdin.write(np.ascontiguousarray(rgb8).tobytes())

    def close(self):
        self.p.stdin.close()
        return self.p.wait()


def concat_segments(segments, out_path, n_frames):
    """Join H.264 segments without re-encoding and add a silent AAC track."""
    lst = out_path + '.concat.txt'
    with open(lst, 'w') as f:
        for s in segments:
            f.write("file '%s'\n" % os.path.abspath(s).replace("'", "'\\''"))
    cmd = (['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst]
           + _SILENCE[:2] + ['-t', f'{n_frames / FPS:.3f}'] + _SILENCE[2:]
           + ['-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '96k',
              '-movflags', '+faststart', out_path])
    rc = subprocess.run(cmd).returncode
    os.remove(lst)
    return rc


# ------------------------------------------------------------------ AI models
class Rife:
    """RIFE v4.9 frame interpolation (ONNX, input = img0 | img1 | timestep)."""

    def __init__(self, model_path, threads=4):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        so.inter_op_num_threads = 1
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        so.enable_cpu_mem_arena = False          # 0.8 GB instead of 2.1 GB per worker, ~14% slower
        so.enable_mem_pattern = False
        self.s = ort.InferenceSession(model_path, so, providers=['CPUExecutionProvider'])

    def __call__(self, a, b, t):
        H, W = a.shape[:2]
        ph, pw = (-H) % 64, (-W) % 64
        A = np.pad(a, ((0, ph), (0, pw), (0, 0)), mode='edge').transpose(2, 0, 1)[None]
        B = np.pad(b, ((0, ph), (0, pw), (0, 0)), mode='edge').transpose(2, 0, 1)[None]
        T = np.full((1, 1, H + ph, W + pw), t, np.float32)
        x = np.ascontiguousarray(np.concatenate([A, B, T], 1), dtype=np.float32)
        o = self.s.run(None, {'input': x})[0]
        return np.clip(o[0].transpose(1, 2, 0)[:H, :W], 0.0, 1.0)


class Depth:
    """Depth Anything V2 (ONNX). Returns relative inverse depth: 1 = near, 0 = far."""
    MEAN = np.array([0.485, 0.456, 0.406], np.float32)
    STD = np.array([0.229, 0.224, 0.225], np.float32)

    def __init__(self, model_path, threads=4):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        self.s = ort.InferenceSession(model_path, so, providers=['CPUExecutionProvider'])

    def __call__(self, img, short_side=518):
        H, W = img.shape[:2]
        s = short_side / min(H, W)
        h14 = max(14, int(round(H * s / 14)) * 14)
        w14 = max(14, int(round(W * s / 14)) * 14)
        x = cv2.resize(img, (w14, h14), interpolation=cv2.INTER_AREA)
        x = (x - self.MEAN) / self.STD
        d = self.s.run(None, {'pixel_values': x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
        d = cv2.resize(d.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        lo, hi = np.percentile(d, [1, 99])
        return np.clip((d - lo) / (hi - lo + 1e-6), 0, 1).astype(np.float32)


# ------------------------------------------------------------------ looks
LOOKS = {
    # Low-key "film" teal: lifted slate-teal blacks, soft highlight ceiling,
    # low saturation, blues pulled towards teal, warm muted skin.
    'teal': dict(
        mono=False, knee=0.55,
        curve=([0, .15, .30, .55, .80, 1.0], [0, .012, .10, .41, .75, 1.0]),
        black=(0.066, 0.078, 0.088), white=0.82,
        sat=0.55, sat_skin=0.78, blue_rot=0.40, cyan_desat=0.42,
        sh_tint=(0.008, -0.005), hi_tint=(-0.020, 0.013),
        halation=0.16, hal_tint=(1.0, 0.45, 0.24), bloom=0.07, hl=(0.48, 0.88),
        vignette=0.42, grain=0.018, grain_size=1.5, chroma_grain=0.22),
    # Darker and colder than 'teal': deeper blue-teal blacks, darker mids, muted skin,
    # near-neutral highlights, and thin blue anamorphic streaks off the lamps.
    'cool': dict(
        mono=False, knee=0.52,
        curve=([0, .15, .30, .55, .80, 1.0], [0, .006, .075, .345, .69, 1.0]),
        black=(0.030, 0.044, 0.058), white=0.90,
        sat=0.50, sat_skin=0.66, blue_rot=0.28, cyan_desat=0.30,
        sh_tint=(0.016, -0.010), hi_tint=(0.0, 0.0),
        spec=1.3, spec_hl=(0.86, 0.97), spec_chroma=0.3,
        halation=0.10, hal_tint=(0.85, 0.92, 1.0), bloom=0.08, hl=(0.48, 0.88),
        streak=0.10, streak_tint=(0.30, 0.60, 1.0), streak_len=0.22, streak_hl=(0.70, 0.80),
        vignette=0.52, grain=0.018, grain_size=1.5, chroma_grain=0.18),
    'bw': dict(
        mono=True, knee=0.60, mix=(0.36, 0.50, 0.14),
        curve=([0, .12, .30, .55, .80, 1.0], [0, .02, .14, .47, .80, 1.0]),
        black=0.032, white=0.91,
        halation=0.11, hal_tint=(1.0, 1.0, 1.0), bloom=0.08, hl=(0.5, 0.9),
        vignette=0.48, grain=0.028, grain_size=1.6, chroma_grain=0.0),
}


def _prepare_look(look):
    if '_curve' not in look:
        xs, ys = look['curve']
        look['_curve'] = np.clip(pchip(xs, ys, _G), 0, 1).astype(np.float32)
    return look


def shoulder(lin, knee):
    span = 1.0 - knee
    over = np.maximum(lin - knee, 0.0)
    return np.where(lin < knee, lin, knee + span * (1.0 - np.exp(-over / span))).astype(np.float32)


def grade(img, look, gains, mask=None, kev=1.0, smask=None):
    """Grade one frame (float RGB 0..1) with per-shot linear gains and power-window mask;
    kev is the extra keyframed / transition exposure factor, smask limits where clipped
    highlights are kept bright (see spec_mask)."""
    look = _prepare_look(look)
    src = to_lin(img)
    lin = src * np.asarray(gains, np.float32)
    if look.get('spec', 0) > 0:
        # a darker exposure must not grey out what was clipped in the source (lamps,
        # specular glints): those stay at least `spec`, mostly neutral
        hot = smoothstep(look['spec_hl'][0], look['spec_hl'][1], luma(img))
        if smask is not None:
            hot = hot * smask
        hot = hot[..., None]
        ys = luma(src)[..., None]
        tgt = look['spec'] * (ys + look.get('spec_chroma', 0.3) * (src - ys))
        lin = lin + hot * np.maximum(tgt - lin, 0.0)
    if kev != 1.0:
        lin = lin * np.float32(kev)
    if mask is not None:
        lin *= mask[..., None]
    g = to_gamma(shoulder(lin, look['knee']))
    if look['mono']:
        y = cv2.transform(g, np.asarray(look['mix'], np.float32).reshape(1, 3))
        y = look['black'] + (look['white'] - look['black']) * lut16(y, look['_curve'])
        return np.repeat(y[..., None], 3, axis=2)
    c = lut16(g, look['_curve'])
    floor = np.asarray(look['black'], np.float32)
    c = floor + (look['white'] - floor) * c
    Y = luma(c)
    cb = c[..., 2] - Y
    cr = c[..., 0] - Y
    hue = np.arctan2(cr, cb)
    # blues / violets (hue ~ +0.2 rad) rotate towards teal (negative hue)
    wb = np.exp(-((hue - 0.25) ** 2) / (2 * 0.55 ** 2))
    th = -look['blue_rot'] * wb
    ct, st = np.cos(th), np.sin(th)
    cb, cr = cb * ct - cr * st, cb * st + cr * ct
    # saturation, protecting skin (orange, hue ~ 2.3 rad)
    ws = np.exp(-((hue - 2.3) ** 2) / (2 * 0.45 ** 2))
    s = look['sat'] + (look['sat_skin'] - look['sat']) * ws
    h2 = np.arctan2(cr, cb)                    # blue..cyan..teal sector a little quieter
    s = s * (1.0 - look.get('cyan_desat', 0.3) * np.exp(-((h2 + 0.7) ** 2) / (2 * 0.8 ** 2)))
    s = s * (1.0 - 0.45 * smoothstep(0.62, 0.95, Y))
    cb *= s
    cr *= s
    w_sh = 1.0 - smoothstep(0.06, 0.32, Y)
    w_hi = smoothstep(0.16, 0.62, Y)
    cb += w_sh * look['sh_tint'][0] + w_hi * look['hi_tint'][0]
    cr += w_sh * look['sh_tint'][1] + w_hi * look['hi_tint'][1]
    R = Y + cr
    B = Y + cb
    Gc = (Y - 0.2126 * R - 0.0722 * B) / 0.7152
    return np.clip(np.stack([R, Gc, B], -1), 0.0, 1.0)


def auto_gains(img, shot, key_mask=None):
    """Per-shot white balance (partial neutralisation) and exposure to a common key."""
    lin = to_lin(img)
    Y = luma(lin)
    mx, mn = lin.max(2), lin.min(2)
    rel = (mx - mn) / (Y + 1e-3)
    valid = (Y > 0.004) & (Y < 0.7)
    gains = np.ones(3, np.float32)
    strength = shot.get('wb', 0.6)
    if 'gains' in shot:
        gains = np.asarray(shot['gains'], np.float32)
    elif valid.sum() > 500 and strength > 0:
        sel = valid & (rel <= np.percentile(rel[valid], 40))
        m = lin[sel].mean(0) + 1e-5
        gray = float(m @ REC709)
        gains = (gray / m) ** strength
        gains = gains / float(gains @ REC709)
    g = to_gamma(np.clip(lin * gains, 0, 1))
    yg = luma(g)
    if key_mask is None:
        h, w = yg.shape
        key_mask = ellipse_r(w, h, 0.5, 0.45, 0.32, 0.38) < 1.0
    vals = yg[key_mask]
    p = float(np.percentile(vals, shot.get('key_pct', 92))) if vals.size else 0.5
    target = shot.get('key_level', 0.64)
    ev = math.log2(max(_TO_LIN[int(target * 65535)], 1e-4) / max(_TO_LIN[int(min(p, 1) * 65535)], 1e-4))
    ev = float(np.clip(ev, -2.0, 1.6)) + shot.get('exp', 0.0)
    return gains * (2.0 ** ev), ev


def spec_mask(shot, cw, ch):
    """Where clipped highlights are kept bright: everywhere, unless the shot lists ellipses
    (cx, cy, rx, ry) in spec_win, e.g. to keep a blown-out field from glowing."""
    if 'spec_win' not in shot:
        return None
    m = np.zeros((ch, cw), np.float32)
    for cx, cy, rx, ry in shot['spec_win']:
        m = np.maximum(m, 1.0 - smoothstep(0.7, 1.0, ellipse_r(cw, ch, cx, cy, rx, ry)))
    return m


def window_mask(w, h, wins):
    """Power windows: list of (cx, cy, rx, ry, stops_outside) in content-normalised units."""
    if not wins:
        return None
    m = np.ones((h, w), np.float32)
    for cx, cy, rx, ry, stops in wins:
        inside = 1.0 - smoothstep(0.55, 1.35, ellipse_r(w, h, cx, cy, rx, ry))
        m *= 2.0 ** (-stops * (1.0 - inside))
    return m


# ------------------------------------------------------------------ finishing
class Finisher:
    def __init__(self, look, cw, ch, seed=7):
        self.look = look
        self.cw, self.ch = cw, ch
        r = ellipse_r(cw, ch, 0.5, 0.5, 0.5, 0.5) / math.sqrt(2.0)
        self.vig = (1.0 - look['vignette'] * np.clip(r, 0, 1) ** 2.2).astype(np.float32)
        self.rng = np.random.default_rng(seed)
        gs = look['grain_size']
        self.gw, self.gh = int(cw / gs), int(ch / gs)
        test = cv2.resize(np.random.default_rng(1).standard_normal((self.gh, self.gw)).astype(np.float32),
                          (cw, ch), interpolation=cv2.INTER_CUBIC)
        self.gnorm = 1.0 / float(test.std())

    def _blur(self, x, sigma_frac):
        h, w = x.shape[:2]
        f = 4
        sm = cv2.resize(x, (w // f, h // f), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), max(0.6, sigma_frac * w / f))
        return cv2.resize(sm, (w, h), interpolation=cv2.INTER_CUBIC)

    def __call__(self, img, alpha=1.0, streak=1.0):
        L = self.look
        Y = luma(img)
        hl = smoothstep(L['hl'][0], L['hl'][1], Y)
        src = img * hl[..., None]
        halo = luma(np.maximum(self._blur(src, 0.006), 0) * 0.6 + np.maximum(self._blur(src, 0.018), 0) * 0.4)
        glow = halo[..., None] * np.asarray(L['hal_tint'], np.float32) * L['halation']
        out = 1.0 - (1.0 - img) * (1.0 - np.clip(glow, 0, 1))
        bloom = np.maximum(self._blur(src, 0.05), 0) * L['bloom']
        out = 1.0 - (1.0 - out) * (1.0 - np.clip(bloom, 0, 1))
        if L.get('streak', 0) > 0 and streak > 0:
            # anamorphic streaks: thin horizontal glow off the hottest points, a short bright
            # core plus a long faint tail, soft-saturating so a lamp full of LEDs never bands
            f = 8
            pts = smoothstep(L['streak_hl'][0], L['streak_hl'][1], Y)
            sm = cv2.resize(pts, (self.cw // f, self.ch // f), interpolation=cv2.INTER_AREA)
            sx = L['streak_len'] * self.cw / f
            st = (cv2.GaussianBlur(sm, (0, 0), sigmaX=sx, sigmaY=0.6) * 0.75
                  + cv2.GaussianBlur(sm, (0, 0), sigmaX=sx * 0.2, sigmaY=0.6) * 0.25) * sx
            st = cv2.resize(st, (self.cw, self.ch), interpolation=cv2.INTER_LINEAR)
            sg = (1.0 - np.exp(-L['streak'] * streak * st))[..., None] * np.asarray(L['streak_tint'], np.float32)
            out = 1.0 - (1.0 - out) * (1.0 - sg)
        out *= self.vig[..., None]
        n = self.rng.standard_normal((self.gh, self.gw), dtype=np.float32)
        n = cv2.resize(n, (self.cw, self.ch), interpolation=cv2.INTER_CUBIC) * self.gnorm
        Yo = luma(out)
        amp = L['grain'] * (0.45 + 2.2 * Yo * (1.0 - Yo))
        out = out + (amp * n)[..., None]
        if L['chroma_grain'] > 0:
            cn = self.rng.standard_normal((self.gh // 2, self.gw // 2, 3), dtype=np.float32)
            cn = cv2.resize(cn, (self.cw, self.ch), interpolation=cv2.INTER_CUBIC) * self.gnorm
            out = out + cn * (amp * L['chroma_grain'])[..., None]
        return np.clip(out * alpha, 0.0, 1.0)


# ------------------------------------------------------------------ camera
def camera(shot, tau):
    """Virtual camera at shot time tau (0..1).

    Returns the window centre (cx, cy) and width w in source-normalised units
    and the roll in degrees. 'path' = [(tau, cx, cy, w), ...] (smooth), or the
    simple c0/c1, w0/w1 move; 'rot' = [(tau, degrees), ...].
    """
    te = ease(tau, shot.get('ease', 'linear'))
    if 'path' in shot:
        cx, cy, w = kf_smooth(shot['path'], te)
    else:
        c0 = shot.get('c0', (0.5, 0.5))
        c1 = shot.get('c1', c0)
        w0 = shot.get('w0', 1.0)
        w1 = shot.get('w1', w0)
        cx = c0[0] + (c1[0] - c0[0]) * te
        cy = c0[1] + (c1[1] - c0[1]) * te
        w = w0 + (w1 - w0) * te
    roll = kf_smooth(shot['rot'], tau)[0] if 'rot' in shot else 0.0
    return cx, cy, w, roll


def shake(shot, tsec, phase=0.0):
    """Camera shake in output pixels (dx, dy) and degrees.

    'shake' = [(t_seconds, amplitude_px, decay_s), ...] decaying impacts;
    'hand' = amplitude of a slow handheld drift.
    """
    dx = dy = dr = 0.0
    for t0, amp, decay in shot.get('shake', ()):
        u = tsec - t0
        if u < 0:
            continue
        e = amp * math.exp(-u / decay)
        dx += e * math.sin(2 * math.pi * 6.1 * u + 0.4)
        dy += e * 0.8 * math.sin(2 * math.pi * 4.7 * u + 1.9)
        dr += e * 0.015 * math.sin(2 * math.pi * 3.9 * u + 0.7)
    h = shot.get('hand', 0.0)
    if h:
        p = phase
        dx += h * (math.sin(2 * math.pi * 0.37 * tsec + p) + 0.6 * math.sin(2 * math.pi * 0.83 * tsec + 2.1 * p)
                   + 0.25 * math.sin(2 * math.pi * 1.9 * tsec + 1.3))
        dy += h * (math.sin(2 * math.pi * 0.29 * tsec + 2.0 * p) + 0.6 * math.sin(2 * math.pi * 0.71 * tsec + p)
                   + 0.25 * math.sin(2 * math.pi * 1.7 * tsec + 0.4))
        dr += h * 0.012 * math.sin(2 * math.pi * 0.23 * tsec + p)
    return dx, dy, dr


def view_matrix(shot, i, n, sw, sh, cw, ch, phase=0.0):
    """3x3 map from output pixel index (u, v, 1) to source pixel-edge coordinates."""
    cx, cy, w, roll = camera(shot, i / max(n - 1, 1))
    wpx = w * sw
    hpx = wpx * ch / cw
    if hpx > sh:                       # too tall for the source: shrink
        hpx = sh
        wpx = hpx * cw / ch
    if wpx > sw:
        wpx = sw
        hpx = wpx * ch / cw
    k = wpx / cw
    dx, dy, dr = shake(shot, i / FPS, phase)
    Cx = min(max(cx * sw, wpx / 2), sw - wpx / 2) + dx * k
    Cy = min(max(cy * sh, hpx / 2), sh - hpx / 2) + dy * k
    th = math.radians(roll + dr)
    c, s = math.cos(th), math.sin(th)
    ou, ov = 0.5 - cw / 2.0, 0.5 - ch / 2.0
    return np.array([[k * c, -k * s, Cx + k * (c * ou - s * ov)],
                     [k * s, k * c, Cy + k * (s * ou + c * ov)],
                     [0.0, 0.0, 1.0]])


def soft_blur(img, shot, tau, t_src, M, to_work, sw, sh):
    """Obscure graphic or private regions.

    Each entry: {'kf': [(tau, cx, cy, rx, ry), ...]} keyed on shot time, or
    {'kft': [(source_seconds, cx, cy, rx, ry), ...]} keyed on clip time, in source
    units; optional 'dim' darkens the obscured area (1 = keep brightness).
    M maps output pixels to work pixels; to_work = (scale_x, scale_y, x0, y0)
    maps source pixels to work pixels.
    """
    blurs = shot.get('blur')
    if not blurs:
        return img
    ch, cw = img.shape[:2]
    Minv = np.linalg.inv(M)
    msc = math.sqrt(abs(np.linalg.det(M[:2, :2])))
    scx, scy, ox, oy = to_work
    bl = None
    for b in blurs:
        if 'kft' in b:
            cx, cy, rx, ry = kf_linear(b['kft'], t_src)
        else:
            cx, cy, rx, ry = kf_linear(b['kf'], tau)
        wx = (cx * sw - ox) * scx - 0.5
        wy = (cy * sh - oy) * scy - 0.5
        u, v, _ = Minv @ np.array([wx, wy, 1.0])
        ux, uy = (u + 0.5) / cw, (v + 0.5) / ch
        rnx = rx * sw * scx / msc / cw
        rny = ry * sh * scy / msc / ch
        if ux + 1.2 * rnx < 0 or ux - 1.2 * rnx > 1 or uy + 1.2 * rny < 0 or uy - 1.2 * rny > 1:
            continue
        m = (1.0 - smoothstep(0.7, 1.15, ellipse_r(cw, ch, ux, uy, rnx, rny)))[..., None]
        if m.max() <= 0:
            continue
        if bl is None:                 # heavy blur at 1/8 resolution, colour drained (no red glow)
            f = 8
            sig = max(14.0, 0.035 * cw) / f
            sm = cv2.resize(img, (cw // f, ch // f), interpolation=cv2.INTER_AREA)
            sm = cv2.GaussianBlur(cv2.GaussianBlur(sm, (0, 0), sig), (0, 0), sig)
            bl = cv2.resize(sm, (cw, ch), interpolation=cv2.INTER_CUBIC)
            y = luma(bl)[..., None]
            bl = y + 0.25 * (bl - y)
        img = img * (1.0 - m) + bl * b.get('dim', 0.92) * m
    return img


def _stab_corrections(frames, sigma):
    """Similarity-motion trajectory smoothing. Returns per-frame 3x3 correction maps."""
    n = len(frames)
    if n < 3 or sigma <= 0:
        return [np.eye(3)] * n
    h, w = frames[0].shape[:2]
    f = 480.0 / w
    small = [cv2.cvtColor((np.clip(cv2.resize(fr.astype(np.float32), (480, int(h * f)),
                                              interpolation=cv2.INTER_AREA), 0, 1) * 255).astype(np.uint8),
                          cv2.COLOR_RGB2GRAY) for fr in frames]
    traj = [np.zeros(4)]
    for i in range(1, n):
        p0 = cv2.goodFeaturesToTrack(small[i - 1], 400, 0.01, 7)
        dx = dy = da = ds = 0.0
        if p0 is not None and len(p0) >= 12:
            p1, st, _ = cv2.calcOpticalFlowPyrLK(small[i - 1], small[i], p0, None)
            ok = st.ravel() == 1
            if ok.sum() >= 10:
                M, _ = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC,
                                                   ransacReprojThreshold=1.5)
                if M is not None:
                    dx, dy = M[0, 2] / f, M[1, 2] / f
                    da = math.atan2(M[1, 0], M[0, 0])
                    ds = math.log(math.hypot(M[0, 0], M[1, 0]))
        traj.append(traj[-1] + np.array([dx, dy, da, ds]))
    traj = np.array(traj)
    k = int(3 * sigma)
    pad = np.pad(traj, ((k, k), (0, 0)), mode='reflect')
    ker = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma) ** 2)
    ker /= ker.sum()
    smooth = np.stack([np.convolve(pad[:, j], ker, mode='valid') for j in range(4)], 1)
    corr = smooth - traj
    cx, cy = w / 2.0, h / 2.0
    out = []
    for dx, dy, da, ds in corr:
        s = math.exp(ds)
        c, si = math.cos(da) * s, math.sin(da) * s
        T = np.array([[c, -si, cx - c * cx + si * cy + dx],
                      [si, c, cy - si * cx - c * cy + dy],
                      [0, 0, 1]])
        out.append(np.linalg.inv(T))      # stabilised -> original
    return out


def speed_at(shot, tau):
    sp = shot.get('speed', 1.0)
    if isinstance(sp, (int, float)):
        return float(sp)
    return kf_smooth(sp, tau)[0]


def source_positions(shot, n, src_fps):
    """Fractional source frame of every output frame ('speed' may be [(tau, speed), ...])."""
    pos = np.zeros(n)
    for i in range(1, n):
        pos[i] = pos[i - 1] + speed_at(shot, (i - 0.5) / max(n - 1, 1)) * src_fps / FPS
    return pos


# ------------------------------------------------------------------ shots
class Context:
    def __init__(self, footage, models, cache, rife_threads=4):
        self.footage, self.models, self.cache = footage, models, cache
        self.rife_threads = rife_threads
        os.makedirs(cache, exist_ok=True)
        self._rife = self._depth = None
        self._info = {}

    def path(self, name):
        return os.path.join(self.footage, name)

    def info(self, name):
        if name not in self._info:
            self._info[name] = probe(self.path(name))
        return self._info[name]

    @property
    def rife(self):
        if self._rife is None:
            self._rife = Rife(os.path.join(self.models, 'rife_v4.9.onnx'), threads=self.rife_threads)
        return self._rife

    def depth_of(self, key, img):
        f = os.path.join(self.cache, f'depth_{key}.npy')
        if os.path.exists(f):
            d = np.load(f)
            if d.shape == img.shape[:2]:
                return d
        if self._depth is None:
            self._depth = Depth(os.path.join(self.models, 'depth_v2_base.onnx'))
        d = self._depth(img)
        np.save(f, d)
        return d


def is_still(name):
    return name.lower().endswith(('.jpg', '.jpeg', '.png'))


def _phase(name):
    return (zlib.crc32(name.encode()) % 1000) / 1000.0 * 2 * math.pi


class ShotSource:
    """Content frames of one shot (camera, retiming, parallax, blur) at output size.

    Clips are decoded (and interpolated) up front into a disk-backed array (raw_path);
    stills are animated per frame. With preview=True clips are sampled by seeking,
    without stabilisation.
    """

    def __init__(self, shot, ctx, cw, ch, preview=False, raw_path=None):
        self.shot, self.ctx, self.cw, self.ch = shot, ctx, cw, ch
        self.raw_path = raw_path
        self.n = int(round(shot['dur'] * FPS))
        self.preview = preview
        self.phase = _phase(shot['src'])
        self.still = bool(shot.get('freeze')) or is_still(shot['src'])
        if self.still:
            self._init_still()
        else:
            self._init_clip()

    def tau(self, i):
        return i / max(self.n - 1, 1)

    # ---- clips
    def _init_clip(self):
        shot, ctx, cw, ch, n = self.shot, self.ctx, self.cw, self.ch, self.n
        info = ctx.info(shot['src'])
        sw, sh, fps = info['w'], info['h'], info['fps']
        self.sw, self.sh, self.info = sw, sh, info
        self.V = [view_matrix(shot, i, n, sw, sh, cw, ch, self.phase) for i in range(n)]
        self.pos = source_positions(shot, n, fps)
        self.t_src = shot.get('t', 0.0) + self.pos / fps
        corners = np.array([[-0.5, -0.5, 1], [cw - 0.5, -0.5, 1], [-0.5, ch - 0.5, 1], [cw - 0.5, ch - 0.5, 1]]).T
        pts = np.hstack([(V @ corners)[:2] for V in self.V])
        stab = shot.get('stab', 0)
        mg = 0.03 if stab else 0.004
        bx0 = max(0.0, pts[0].min() - mg * sw)
        by0 = max(0.0, pts[1].min() - mg * sh)
        bx1 = min(sw, pts[0].max() + mg * sw)
        by1 = min(sh, pts[1].max() + mg * sh)
        rx0, ry0 = int(bx0 // 2 * 2), int(by0 // 2 * 2)
        rx1, ry1 = min(sw, int(math.ceil(bx1 / 2) * 2)), min(sh, int(math.ceil(by1 / 2) * 2))
        rw, rh = rx1 - rx0, ry1 - ry0
        kmin = min(math.sqrt(abs(np.linalg.det(V[:2, :2]))) for V in self.V)
        s = min(1.0, 1.0 / kmin)
        dw, dh = even(rw * s), even(rh * s)
        sx, sy = dw / rw, dh / rh
        self.crop = (rw, rh, rx0, ry0)
        self.dsize = (dw, dh)
        self.to_work = (sx, sy, rx0, ry0)
        self.D = np.array([[sx, 0, -rx0 * sx - 0.5], [0, sy, -ry0 * sy - 0.5], [0, 0, 1.0]])
        self.raw = None
        self.corr = [np.eye(3)] * n
        if self.preview:
            return
        r = Reader(ctx.path(shot['src']), shot.get('t', 0.0), (self.pos[-1] + 3) / fps, self.crop, self.dsize,
                   info['range'])
        if self.raw_path:
            raw = np.lib.format.open_memmap(self.raw_path, mode='w+', dtype=np.float16, shape=(n, dh, dw, 3))
        else:
            raw = np.zeros((n, dh, dw, 3), np.float16)
        for i, p in enumerate(self.pos):
            k = int(math.floor(p + 1e-6))
            fr = p - k
            if fr < 0.03:
                f = r.get(k)
            elif fr > 0.97:
                f = r.get(k + 1)
            else:
                f = ctx.rife(r.get(k), r.get(k + 1), fr)
            raw[i] = f
        r.close()
        self.raw = raw
        if stab:
            self.corr = _stab_corrections(raw, stab)

    def _clip_frame(self, i):
        if self.raw is None:
            r = Reader(self.ctx.path(self.shot['src']), self.t_src[i], 0.3, self.crop, self.dsize,
                       self.info['range'])
            raw = r.get(0)
            r.close()
        else:
            raw = self.raw[i].astype(np.float32)
        M = self.corr[i] @ self.D @ self.V[i]
        fr = cv2.warpAffine(raw, M[:2], (self.cw, self.ch), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                            borderMode=cv2.BORDER_REFLECT101)
        return soft_blur(np.clip(fr, 0, 1), self.shot, self.tau(i), self.t_src[i], M, self.to_work,
                         self.sw, self.sh)

    # ---- stills
    def _init_still(self):
        shot, ctx, cw, ch, n = self.shot, self.ctx, self.cw, self.ch, self.n
        key, (img, depth) = _still_source(shot, ctx)
        H0, W0 = img.shape[:2]
        self.sw, self.sh = W0, H0
        self.V = [view_matrix(shot, i, n, W0, H0, cw, ch, self.phase) for i in range(n)]
        kmin = min(math.sqrt(abs(np.linalg.det(V[:2, :2]))) for V in self.V)
        s = min(1.0, 1.1 / kmin)
        W, H = int(round(W0 * s)), int(round(H0 * s))
        self.img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA) if s < 1 else img
        d = cv2.resize(depth, (W, H), interpolation=cv2.INTER_LINEAR)
        kk = max(3, int(W * 0.012) | 1)
        d = cv2.dilate(d, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kk, kk)))
        self.d = cv2.GaussianBlur(d, (0, 0), W * 0.006)
        if 'focus' in shot:
            fx, fy = shot['focus']
        elif 'path' in shot:
            fx, fy = shot['path'][0][1:3]
        else:
            fx, fy = shot.get('c0', (0.5, 0.5))
        self.dref = float(self.d[min(H - 1, int(fy * H)), min(W - 1, int(fx * W))])
        self.s = s
        self.D = np.array([[s, 0, -0.5], [0, s, -0.5], [0, 0, 1.0]])
        self.to_work = (s, s, 0.0, 0.0)
        self.U = np.arange(cw, dtype=np.float32)[None, :]
        self.Vg = np.arange(ch, dtype=np.float32)[:, None]

    def _dolly(self, tau):
        shot = self.shot
        if 'dolly_kf' in shot:
            return kf_smooth(shot['dolly_kf'], tau)[0]
        return shot.get('dolly', 0.03) * ease(tau, shot.get('ease', 'linear'))

    def _still_frame(self, i):
        shot, cw, ch = self.shot, self.cw, self.ch
        tau = self.tau(i)
        M = self.D @ self.V[i]                          # output pixel -> work pixel
        X0 = (M[0, 0] * self.U + M[0, 1] * self.Vg + M[0, 2]).astype(np.float32)
        Y0 = (M[1, 0] * self.U + M[1, 1] * self.Vg + M[1, 2]).astype(np.float32)
        cxp, cyp, _ = M @ np.array([cw / 2.0 - 0.5, ch / 2.0 - 0.5, 1.0])
        kz = self._dolly(tau)
        par = shot.get('par', (0.0, 0.0))
        span = math.sqrt(abs(np.linalg.det(M[:2, :2]))) * cw
        e = ease(tau, shot.get('ease', 'linear'))
        tx, ty = par[0] * span * (e - 0.5), par[1] * span * (e - 0.5)
        X, Y = X0, Y0
        if kz != 0 or tx != 0 or ty != 0:
            for _ in range(3):
                dd = cv2.remap(self.d, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - self.dref
                sc = 1.0 / (1.0 + kz * dd)
                X = (cxp + (X0 - cxp) * sc - tx * dd).astype(np.float32)
                Y = (cyp + (Y0 - cyp) * sc - ty * dd).astype(np.float32)
        fr = cv2.remap(self.img, X, Y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT101)
        return soft_blur(np.clip(fr, 0, 1), shot, tau, None, M, self.to_work, self.sw, self.sh)

    def frame(self, i):
        return self._still_frame(i) if self.still else self._clip_frame(i)


_STILL_CACHE = {}


def _still_source(shot, ctx):
    key = shot.get('cache_key', os.path.splitext(shot['src'])[0])
    if key not in _STILL_CACHE:
        if is_still(shot['src']):
            img = load_image(ctx.path(shot['src']))
        else:
            info = ctx.info(shot['src'])
            img = grab_frame(ctx.path(shot['src']), shot['t'], info['range'])
        _STILL_CACHE.clear()
        _STILL_CACHE[key] = (img, ctx.depth_of(key, img))
    return key, _STILL_CACHE[key]


def grade_params(frame, shot, cw, ch):
    """Constant (flicker-free) per-shot grade parameters from one representative frame."""
    km = None
    if 'key' in shot:
        cx, cy, rx, ry = shot['key']
        km = ellipse_r(cw, ch, cx, cy, rx, ry) < 1.0
    gains, ev = auto_gains(np.asarray(frame, np.float32), shot, km)
    return gains, ev, window_mask(cw, ch, shot.get('win'))


# ------------------------------------------------------------------ transitions
# frames taken from the end of the outgoing shot / the start of the incoming one
TRANSITIONS = {'zoom': (6, 7), 'whip': (5, 6), 'flash': (3, 5), 'dip': (8, 10)}


def _scale_about(img, s, px, py):
    M = np.array([[1 / s, 0, px * (1 - 1 / s)], [0, 1 / s, py * (1 - 1 / s)]])
    return cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REFLECT101)


def zoom_blur(img, scale, blur, cx=0.5, cy=0.5):
    """Scale about (cx, cy) (mirrored edges when shrinking) with a radial blur; blur=1
    smears by ~30% of the distance from the centre."""
    h, w = img.shape[:2]
    px, py = cx * w - 0.5, cy * h - 0.5
    r = 0.3 * blur
    if r < 0.004:
        return img if abs(scale - 1) < 1e-4 else _scale_about(img, scale, px, py)
    acc = np.zeros_like(img)
    for j in range(8):
        acc += _scale_about(img, scale * (1 + r * j / 7), px, py)
    acc *= 1 / 8
    out = np.zeros_like(img)                        # second pass fills the gaps between copies
    for j in range(4):
        out += _scale_about(acc, 1 + (r / 8) * j / 3, px, py)
    return out * 0.25


def whip_blur(img, shift, blur, d):
    """Translate along d (unit axis vector) by shift (fraction of the frame) with motion blur."""
    h, w = img.shape[:2]
    dx, dy = d
    M = np.array([[1, 0, -dx * shift * w], [0, 1, -dy * shift * h]], np.float64)
    out = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                         borderMode=cv2.BORDER_REFLECT101)
    L = int(blur * (w if dx else h)) | 1
    if L >= 3:
        k = (L, 1) if dx else (1, L)
        out = cv2.blur(cv2.blur(out, k, borderType=cv2.BORDER_REFLECT101), k, borderType=cv2.BORDER_REFLECT101)
    return out


def _fx_part(fx, tr, p, incoming):
    """Add one half of a transition at strength p (1 = at the cut)."""
    kind = tr['kind']
    if kind == 'zoom':
        if incoming:
            s0 = tr.get('s_in', 0.62)
            fx['zoom'] = (1.0 - (1.0 - s0) * p * p, p ** 1.3, tr.get('c_in', (0.5, 0.5)))
        else:
            s1 = tr.get('s_out', 1.7)
            fx['zoom'] = (1.0 + (s1 - 1.0) * p * p, p ** 1.3, tr.get('c_out', (0.5, 0.5)))
        fx['ev'] = fx.get('ev', 0.0) + 0.5 * p * p
    elif kind == 'whip':
        sh = tr.get('shift', 0.32) * p * p
        fx['whip'] = (-sh if incoming else sh, tr.get('blur', 0.22) * p ** 1.2, tr.get('dir', (1, 0)))
    elif kind == 'flash':
        a = 0.92 * p ** 1.6 if incoming else 0.85 * p ** 2.2
        fx['flash'] = max(fx.get('flash', 0.0), a)
        fx['ev'] = fx.get('ev', 0.0) + (2.5 if incoming else 3.0) * p * p
    elif kind == 'dip':
        fx['alpha'] = fx.get('alpha', 1.0) * (1.0 - ease(p, 'inout'))


def transition_fx(i, n, tin, tout):
    """Per-frame effects from the transition into this shot (tin) and out of it (tout)."""
    fx = {}
    if tin and tin['kind'] in TRANSITIONS:
        m = tin.get('n_in', TRANSITIONS[tin['kind']][1])
        if i < m:
            _fx_part(fx, tin, 1.0 - i / m, True)
    if tout and tout['kind'] in TRANSITIONS:
        m = tout.get('n_out', TRANSITIONS[tout['kind']][0])
        j = i - (n - m)
        if j >= 0:
            _fx_part(fx, tout, (j + 1) / m, False)
    return fx


def apply_fx(img, fx):
    if 'zoom' in fx:
        s, b, (cx, cy) = fx['zoom']
        img = zoom_blur(img, s, b, cx, cy)
    if 'whip' in fx:
        sh, b, d = fx['whip']
        img = whip_blur(img, sh, b, d)
    if 'flash' in fx:
        img = img + (np.array([1.0, 0.975, 0.94], np.float32) - img) * fx['flash']
    return img


# ------------------------------------------------------------------ rendering
def render_segment(job):
    """Render one shot, with its halves of the neighbouring transitions, to an H.264 segment."""
    cv2.setNumThreads(job.get('cv_threads', 1))
    t0 = time.time()
    ctx = Context(job['footage'], job['models'], job['cache'], rife_threads=job.get('rife_threads', 1))
    shot, look = job['shot'], LOOKS[job['look']]
    cw, ch = LAYOUTS[job['layout']]
    raw_path = job['out'] + '.raw.npy'
    src = ShotSource(shot, ctx, cw, ch, raw_path=raw_path)
    n = src.n
    gains, ev0, mask = grade_params(src.frame(n // 2), shot, cw, ch)
    smask = spec_mask(shot, cw, ch)
    fin = Finisher(look, cw, ch, seed=job['seed'])
    W, H = CANVAS
    oy, ox = (H - ch) // 2, (W - cw) // 2
    canvas = np.zeros((H, W, 3), np.uint8)
    enc = Encoder(job['out'], n, crf=job.get('crf', 18), audio=False, threads=job.get('enc_threads', 2))
    fi, fo = job.get('fade_in', 0), job.get('fade_out', 0)
    for i in range(n):
        tau = src.tau(i)
        fx = transition_fx(i, n, job.get('tin'), job.get('tout'))
        ev = fx.get('ev', 0.0) + (kf_linear(shot['ev'], tau)[0] if 'ev' in shot else 0.0)
        g = apply_fx(grade(src.frame(i), look, gains, mask, kev=2.0 ** ev, smask=smask), fx)
        alpha = fx.get('alpha', 1.0)
        if i < fi:
            alpha *= ease((i + 1) / (fi + 1), 'inout')
        if i >= n - fo:
            alpha *= ease((n - i) / (fo + 1), 'inout')
        sk = shot.get('streak', 1.0) * (1.0 - fx.get('flash', 0.0))
        canvas[oy:oy + ch, ox:ox + cw] = (fin(g, alpha, streak=sk) * 255.0 + 0.5).astype(np.uint8)
        enc.write(canvas)
    rc = enc.close()
    src.raw = None
    if os.path.exists(raw_path):
        os.remove(raw_path)
    return dict(index=job['index'], frames=n, rc=rc, secs=time.time() - t0, ev=ev0, out=job['out'])


def plan_reel(reel, footage, models, cache, seg_dir, only=None):
    """One job per shot: shot i gets transition tin from shot i and tout from shot i+1."""
    shots = reel['shots']
    sel = [i for i in range(len(shots)) if not only or (i + 1) in only]
    jobs = []
    for pos, i in enumerate(sel):
        s = shots[i]
        nxt = shots[i + 1] if i + 1 < len(shots) and (i + 1) in sel else None
        jobs.append(dict(
            index=i, shot=s, look=reel['look'], layout=reel['layout'],
            tin=s.get('tin') if pos > 0 and (i - 1) in sel else None,
            tout=nxt.get('tin') if nxt else None,
            fade_in=int(round(reel.get('fade_in', 0.5) * FPS)) if pos == 0 else 0,
            fade_out=int(round(reel.get('fade_out', 1.0) * FPS)) if pos == len(sel) - 1 else 0,
            seed=reel.get('seed', 11) * 100 + i, crf=reel.get('crf', 18),
            footage=footage, models=models, cache=cache,
            out=os.path.join(seg_dir, f"{reel['name']}_{i:02d}.mp4")))
    return jobs


def job_cost(job, ctx):
    shot = job['shot']
    n = int(round(shot['dur'] * FPS))
    if shot.get('freeze') or is_still(shot['src']):
        return float(n)
    pos = source_positions(shot, n, ctx.info(shot['src'])['fps'])
    frac = pos - np.floor(pos + 1e-6)
    return n + 6.0 * float(((frac > 0.03) & (frac < 0.97)).sum())


def _signature(job):
    keep = {k: v for k, v in job.items() if k not in ('footage', 'models', 'cache', 'out', 'index')}
    with open(os.path.abspath(__file__), 'rb') as f:
        code = f.read()
    return hashlib.sha1(json.dumps(keep, sort_keys=True, default=repr).encode() + code).hexdigest()


def render_reels(specs, footage, models, cache, workers=4, log=print):
    """Render several reels with one worker pool. specs = [(reel, out_path, only), ...]."""
    ctx = Context(footage, models, cache)
    plans, jobs = [], []
    for reel, out_path, only in specs:
        seg_dir = out_path + '.parts'
        os.makedirs(seg_dir, exist_ok=True)
        rj = plan_reel(reel, footage, models, cache, seg_dir, only)
        for j in rj:
            j['reel'] = reel['name']
        plans.append((reel, out_path, rj))
        jobs += rj
    todo = []
    for j in jobs:                     # reuse segments whose shot, transitions and engine are unchanged
        sig = _signature(j)
        if os.path.exists(j['out']) and os.path.exists(j['out'] + '.sig') and open(j['out'] + '.sig').read() == sig:
            log(f"  {j['reel']} shot {j['index'] + 1}: unchanged, reused")
        else:
            todo.append(j)
    todo.sort(key=lambda j: job_cost(j, ctx), reverse=True)
    with mp.get_context('fork').Pool(workers, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(render_segment, todo):
            job = next(j for j in todo if j['out'] == r['out'])
            log(f"  {job['reel']} shot {r['index'] + 1}: {r['frames']} frames, {r['secs']:.0f}s, "
                f"exposure {r['ev']:+.2f} EV, rc={r['rc']}")
            if r['rc'] != 0:
                raise RuntimeError(f"encoder failed for {job['reel']} shot {r['index'] + 1}")
            with open(job['out'] + '.sig', 'w') as f:
                f.write(_signature(job))
    for reel, out_path, rj in plans:
        segs = [j['out'] for j in sorted(rj, key=lambda j: j['index'])]
        total = sum(int(round(j['shot']['dur'] * FPS)) for j in rj)
        rc = concat_segments(segs, out_path, total)
        log(f'  wrote {out_path} ({total} frames, rc={rc})')


def render_reel(reel, footage, models, cache, out_path, workers=4, only=None, log=print):
    render_reels([(reel, out_path, only)], footage, models, cache, workers, log)
