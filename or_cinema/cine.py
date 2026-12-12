"""Cinematic OR reel engine.

Decodes clips with ffmpeg, retimes them with RIFE frame interpolation,
reframes with sub-pixel camera moves (plus optional stabilisation), animates
stills with depth parallax (Depth Anything V2), grades (teal or black & white),
finishes (halation, bloom, vignette, grain) and encodes 1080x1920 H.264.

All image maths is float32 RGB in [0, 1], display-referred (BT.709 gamma).
"""
from __future__ import annotations

import json
import math
import os
import subprocess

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


class Encoder:
    def __init__(self, path, n_frames, crf=17, preset='slow'):
        W, H = CANVAS
        dur = n_frames / FPS
        cmd = ['ffmpeg', '-v', 'error', '-y',
               '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
               '-f', 'lavfi', '-t', f'{dur:.3f}', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000',
               '-map', '0:v', '-map', '1:a',
               '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
               '-c:v', 'libx264', '-preset', preset, '-crf', str(crf), '-tune', 'grain',
               '-profile:v', 'high', '-level:v', '4.2', '-g', str(FPS * 2),
               '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
               '-color_range', 'tv', '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', path]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def write(self, rgb8):
        self.p.stdin.write(np.ascontiguousarray(rgb8).tobytes())

    def close(self):
        self.p.stdin.close()
        return self.p.wait()


# ------------------------------------------------------------------ AI models
class Rife:
    """RIFE v4.9 frame interpolation (ONNX, input = img0 | img1 | timestep)."""

    def __init__(self, model_path, threads=4):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        so.inter_op_num_threads = 1
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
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


def grade(img, look, gains, mask=None):
    """Grade one frame (float RGB 0..1) with per-shot linear gains and power-window mask."""
    look = _prepare_look(look)
    lin = to_lin(img) * np.asarray(gains, np.float32)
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

    def __call__(self, img, alpha=1.0):
        L = self.look
        Y = luma(img)
        hl = smoothstep(L['hl'][0], L['hl'][1], Y)
        src = img * hl[..., None]
        halo = luma(np.maximum(self._blur(src, 0.006), 0) * 0.6 + np.maximum(self._blur(src, 0.018), 0) * 0.4)
        glow = halo[..., None] * np.asarray(L['hal_tint'], np.float32) * L['halation']
        out = 1.0 - (1.0 - img) * (1.0 - np.clip(glow, 0, 1))
        bloom = np.maximum(self._blur(src, 0.05), 0) * L['bloom']
        out = 1.0 - (1.0 - out) * (1.0 - np.clip(bloom, 0, 1))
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


# ------------------------------------------------------------------ geometry
def window_rect(shot, tau, sw, sh, cw, ch):
    """Camera window at shot time tau (0..1) in source pixels: x0, y0, w, h."""
    e = ease(tau, shot.get('ease', 'linear'))
    c0 = shot['c0']
    c1 = shot.get('c1', c0)
    w0 = shot['w0']
    w1 = shot.get('w1', w0)
    cx = c0[0] + (c1[0] - c0[0]) * e
    cy = c0[1] + (c1[1] - c0[1]) * e
    wn = w0 + (w1 - w0) * e
    wpx = wn * sw
    hpx = wpx * ch / cw
    if hpx > sh:                       # too tall for the source: shrink
        hpx = sh
        wpx = hpx * cw / ch
    if wpx > sw:
        wpx = sw
        hpx = wpx * ch / cw
    x0 = min(max(cx * sw - wpx / 2, 0.0), sw - wpx)
    y0 = min(max(cy * sh - hpx / 2, 0.0), sh - hpx)
    return x0, y0, wpx, hpx


def _affine(rect, cw, ch, rx0, ry0, sx, sy):
    x0, y0, wpx, hpx = rect
    a, b = wpx / cw * sx, hpx / ch * sy
    return np.array([[a, 0, (x0 - rx0) * sx + 0.5 * a - 0.5],
                     [0, b, (y0 - ry0) * sy + 0.5 * b - 0.5]], np.float64)


def _interp_kf(kf, x):
    kf = sorted(kf)
    if x <= kf[0][0]:
        return list(kf[0][1:])
    if x >= kf[-1][0]:
        return list(kf[-1][1:])
    for (t0, *p0), (t1, *p1) in zip(kf[:-1], kf[1:]):
        if t0 <= x <= t1:
            f = (x - t0) / max(t1 - t0, 1e-6)
            return [u + (v - u) * f for u, v in zip(p0, p1)]


def _soft_blur(img, shot, tau, rect, sw, sh, cw, ch):
    """Obscure graphic or private regions.

    Each entry: {'kf': [(tau, cx, cy, rx, ry), ...]} keyed on shot time, or
    {'kft': [(source_seconds, cx, cy, rx, ry), ...]} keyed on clip time, in source
    units; optional 'dim' darkens the obscured area (1 = keep brightness).
    """
    t_src = shot.get('t', 0.0) + tau * shot['dur'] * shot.get('speed', 1.0)
    for b in shot.get('blur', []):
        cx, cy, rx, ry = _interp_kf(b['kft'], t_src) if 'kft' in b else _interp_kf(b['kf'], tau)
        x0, y0, wpx, hpx = rect
        ux = (cx * sw - x0) / wpx
        uy = (cy * sh - y0) / hpx
        rux = rx * sw / wpx
        ruy = ry * sh / hpx
        if ux + 1.2 * rux < 0 or ux - 1.2 * rux > 1 or uy + 1.2 * ruy < 0 or uy - 1.2 * ruy > 1:
            continue
        r = ellipse_r(cw, ch, ux, uy, rux, ruy)
        m = (1.0 - smoothstep(0.7, 1.15, r))[..., None]
        if m.max() <= 0:
            continue
        sig = max(14.0, 0.035 * cw)
        bl = cv2.GaussianBlur(img, (0, 0), sig)
        bl = cv2.GaussianBlur(bl, (0, 0), sig)
        y = luma(bl)[..., None]
        bl = (y + 0.25 * (bl - y)) * b.get('dim', 0.92)     # drain colour (no red glow)
        img = img * (1.0 - m) + bl * m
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


# ------------------------------------------------------------------ shots
class Context:
    def __init__(self, footage, models, cache):
        self.footage, self.models, self.cache = footage, models, cache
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
            self._rife = Rife(os.path.join(self.models, 'rife_v4.9.onnx'))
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


def clip_frames(shot, ctx, cw, ch, taus=None):
    """Retimed, reframed, stabilised content frames of a video shot."""
    name = shot['src']
    info = ctx.info(name)
    sw, sh, fps = info['w'], info['h'], info['fps']
    N = int(round(shot['dur'] * FPS))
    samples = np.linspace(0, 1, 21)
    rects = [window_rect(shot, t, sw, sh, cw, ch) for t in samples]
    stab = shot.get('stab', 0)
    mg = 0.03 if stab else 0.0
    bx0 = max(0.0, min(r[0] for r in rects) - mg * sw)
    by0 = max(0.0, min(r[1] for r in rects) - mg * sh)
    bx1 = min(sw, max(r[0] + r[2] for r in rects) + mg * sw)
    by1 = min(sh, max(r[1] + r[3] for r in rects) + mg * sh)
    rx0, ry0 = int(bx0 // 2 * 2), int(by0 // 2 * 2)
    rx1, ry1 = min(sw, int(math.ceil(bx1 / 2) * 2)), min(sh, int(math.ceil(by1 / 2) * 2))
    rw, rh = rx1 - rx0, ry1 - ry0
    s = min(1.0, cw / min(r[2] for r in rects))
    dw, dh = even(rw * s), even(rh * s)
    sx, sy = dw / rw, dh / rh
    sp = shot.get('speed', 1.0)
    step = sp * fps / FPS
    idx = range(N) if taus is None else [int(round(t * (N - 1))) for t in taus]
    if taus is not None:                 # quick preview: nearest frames, seek per frame
        raw = []
        for i in idx:
            r = Reader(ctx.path(name), shot['t'] + i * step / fps, 0.3, (rw, rh, rx0, ry0), (dw, dh),
                       info['range'])
            raw.append(r.get(0))
            r.close()
    else:
        src_dur = ((N - 1) * step + 3) / fps
        r = Reader(ctx.path(name), shot['t'], src_dur, (rw, rh, rx0, ry0), (dw, dh), info['range'])
        raw = []
        for i in idx:
            pos = i * step
            k = int(math.floor(pos + 1e-6))
            fr = pos - k
            if fr < 0.03:
                raw.append(r.get(k).astype(np.float16))
            elif fr > 0.97:
                raw.append(r.get(k + 1).astype(np.float16))
            else:
                a = r.get(k)
                b = r.get(k + 1)
                raw.append(ctx.rife(a, b, fr).astype(np.float16))
        r.close()
    corr = _stab_corrections(raw, stab) if (stab and taus is None) else [np.eye(3)] * len(raw)
    out = []
    for j, i in enumerate(idx):
        tau = i / max(N - 1, 1)
        rect = window_rect(shot, tau, sw, sh, cw, ch)
        A = np.vstack([_affine(rect, cw, ch, rx0, ry0, sx, sy), [0, 0, 1]])
        M = (corr[j] @ A)[:2]
        fr = cv2.warpAffine(raw[j].astype(np.float32), M, (cw, ch), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                            borderMode=cv2.BORDER_REFLECT101)
        fr = _soft_blur(np.clip(fr, 0, 1), shot, tau, rect, sw, sh, cw, ch)
        out.append(fr.astype(np.float16) if taus is None else fr)
    return out


_STILL_CACHE = {}


def _still_source(shot, ctx):
    key = shot.get('key', os.path.splitext(shot['src'])[0])
    if key not in _STILL_CACHE:
        if is_still(shot['src']):
            img = load_image(ctx.path(shot['src']))
        else:
            info = ctx.info(shot['src'])
            img = grab_frame(ctx.path(shot['src']), shot['t'], info['range'])
        _STILL_CACHE.clear()
        _STILL_CACHE[key] = (img, ctx.depth_of(key, img))
    return key, _STILL_CACHE[key]


def still_frames(shot, ctx, cw, ch, taus=None):
    """Depth-parallax animation of a photo (or a frozen video frame)."""
    key, (img, depth) = _still_source(shot, ctx)
    H0, W0 = img.shape[:2]
    N = int(round(shot['dur'] * FPS))
    rects = [window_rect(shot, t, W0, H0, cw, ch) for t in np.linspace(0, 1, 11)]
    s = min(1.0, 1.1 * cw / min(r[2] for r in rects))
    W, H = int(round(W0 * s)), int(round(H0 * s))
    imgs = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA) if s < 1 else img
    d = cv2.resize(depth, (W, H), interpolation=cv2.INTER_LINEAR)
    k = max(3, int(W * 0.012) | 1)
    d = cv2.dilate(d, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    d = cv2.GaussianBlur(d, (0, 0), W * 0.006)
    fx, fy = shot.get('focus', shot['c0'])
    dref = float(d[min(H - 1, int(fy * H)), min(W - 1, int(fx * W))])
    dolly = shot.get('dolly', 0.03)
    par = shot.get('par', (0.0, 0.0))
    drift = shot.get('drift', 1.0)
    idx = range(N) if taus is None else [int(round(t * (N - 1))) for t in taus]
    u = np.arange(cw, dtype=np.float32) + 0.5
    v = np.arange(ch, dtype=np.float32) + 0.5
    out = []
    ph = (hash(key) % 1000) / 1000.0 * 6.28
    for i in idx:
        tau = i / max(N - 1, 1)
        e = ease(tau, shot.get('ease', 'linear'))
        x0, y0, wpx, hpx = window_rect(shot, tau, W0, H0, cw, ch)
        x0, y0, wpx, hpx = x0 * s, y0 * s, wpx * s, hpx * s
        t_sec = i / FPS
        jx = drift * (math.sin(2 * math.pi * 0.23 * t_sec + ph) + 0.5 * math.sin(2 * math.pi * 0.41 * t_sec))
        jy = drift * (math.sin(2 * math.pi * 0.19 * t_sec + 2 * ph) + 0.5 * math.sin(2 * math.pi * 0.37 * t_sec))
        X0 = np.broadcast_to((x0 + (u * wpx / cw) - 0.5 + jx * wpx / cw)[None, :], (ch, cw)).astype(np.float32)
        Y0 = np.broadcast_to((y0 + (v * hpx / ch) - 0.5 + jy * hpx / ch)[:, None], (ch, cw)).astype(np.float32)
        cxp, cyp = x0 + wpx / 2, y0 + hpx / 2
        kz = dolly * e
        tx = par[0] * wpx * (e - 0.5)
        ty = par[1] * wpx * (e - 0.5)
        X, Y = X0, Y0
        if kz != 0 or tx != 0 or ty != 0:
            for _ in range(3):
                dd = cv2.remap(d, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - dref
                sc = 1.0 / (1.0 + kz * dd)
                X = (cxp + (X0 - cxp) * sc - tx * dd).astype(np.float32)
                Y = (cyp + (Y0 - cyp) * sc - ty * dd).astype(np.float32)
        fr = cv2.remap(imgs, X, Y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT101)
        rect0 = (x0 / s, y0 / s, wpx / s, hpx / s)
        fr = _soft_blur(np.clip(fr, 0, 1), shot, tau, rect0, W0, H0, cw, ch)
        out.append(fr.astype(np.float16) if taus is None else fr)
    return out


def shot_frames(shot, ctx, cw, ch, taus=None):
    if shot.get('freeze') or is_still(shot['src']):
        return still_frames(shot, ctx, cw, ch, taus)
    return clip_frames(shot, ctx, cw, ch, taus)


def grade_params(frames, shot, cw, ch):
    """Constant (flicker-free) per-shot grade parameters from the middle frame."""
    mid = frames[len(frames) // 2].astype(np.float32)
    km = None
    if 'key' in shot:
        cx, cy, rx, ry = shot['key']
        km = ellipse_r(cw, ch, cx, cy, rx, ry) < 1.0
    gains, ev = auto_gains(mid, shot, km)
    return gains, ev, window_mask(cw, ch, shot.get('win'))


# ------------------------------------------------------------------ reels
def render_reel(reel, ctx, out_path, log=print):
    look = LOOKS[reel['look']]
    cw, ch = LAYOUTS[reel['layout']]
    fin = Finisher(look, cw, ch, seed=reel.get('seed', 11))
    W, H = CANVAS
    oy, ox = (H - ch) // 2, (W - cw) // 2
    shots = reel['shots']
    lens = [int(round(s['dur'] * FPS)) for s in shots]
    xin = [s.get('xin', 0) for s in shots]
    total = sum(lens) - sum(xin[1:])
    enc = Encoder(out_path, total, crf=reel.get('crf', 18))
    fade_in = int(round(reel.get('fade_in', 0.8) * FPS))
    fade_out = int(round(reel.get('fade_out', 1.2) * FPS))
    canvas = np.zeros((H, W, 3), np.uint8)
    t = 0
    tail = []
    for si, shot in enumerate(shots):
        log(f"  shot {si + 1}/{len(shots)} {shot['src']} {shot['dur']}s")
        frames = shot_frames(shot, ctx, cw, ch)
        gains, ev, mask = grade_params(frames, shot, cw, ch)
        log(f'    exposure {ev:+.2f} EV')
        nx = shot.get('xin', 0) if si > 0 else 0
        nnext = shots[si + 1].get('xin', 0) if si + 1 < len(shots) else 0
        n_body = len(frames) - nnext
        new_tail = []
        for j in range(len(frames)):
            g = grade(frames[j].astype(np.float32), look, gains, mask)
            frames[j] = None
            if j < nx:                              # dissolve with the previous tail
                a = (j + 1) / (nx + 1)
                g = tail[j] * (1 - a) + g * a
            if j >= n_body:
                new_tail.append(g)
                continue
            alpha = 1.0
            if t < fade_in:
                alpha = ease((t + 1) / (fade_in + 1), 'inout')
            if t >= total - fade_out:
                alpha = min(alpha, ease((total - t) / (fade_out + 1), 'inout'))
            out = fin(g, alpha)
            canvas[oy:oy + ch, ox:ox + cw] = (out * 255.0 + 0.5).astype(np.uint8)
            enc.write(canvas)
            t += 1
        tail = new_tail
        del frames
    rc = enc.close()
    log(f'  wrote {out_path} ({t} frames, rc={rc})')
    return t
