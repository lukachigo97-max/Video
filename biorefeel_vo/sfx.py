"""Synthesised sound effects (48 kHz mono float32). No samples, nothing licensed."""
import numpy as np

SR = 48000
rng = np.random.default_rng(7)


def _t(d):
    return np.arange(int(d * SR)) / SR


def _band(x, lo, hi):
    """Brick-wall band-pass via FFT (fine for short one-shots)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, len(x)).astype(np.float32)


def _norm(x, peak_db):
    m = np.max(np.abs(x)) or 1
    return (x / m * 10 ** (peak_db / 20)).astype(np.float32)


def whoosh(d=0.5, peak_db=-21):
    """Air sweep that peaks in the middle (place its centre on the cut)."""
    n = int(d * SR)
    noise = rng.standard_normal(n).astype(np.float32)
    bands = [_band(noise, lo, hi) for lo, hi in ((150, 600), (500, 1800), (1500, 5000), (4000, 9000))]
    t = np.linspace(0, 1, n)
    pos = np.sin(np.pi * t) * (len(bands) - 1)          # low -> high -> low
    out = np.zeros(n, np.float32)
    for i, b in enumerate(bands):
        out += b * np.clip(1 - np.abs(pos - i), 0, 1)
    env = np.sin(np.pi * t) ** 2.2
    return _norm(out * env, peak_db)


def pop(peak_db=-23, f0=900, f1=260, d=0.09):
    t = _t(d)
    f = f1 + (f0 - f1) * np.exp(-t / 0.012)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / 0.025)
    x[:48] += rng.standard_normal(48) * np.linspace(0.6, 0, 48)
    return _norm(x, peak_db)


def shutter(peak_db=-17):
    d = 0.14
    t = _t(d)
    x = np.zeros_like(t, dtype=np.float32)
    for t0, dec, amp in ((0.0, 0.004, 1.0), (0.055, 0.012, 0.8)):
        i = int(t0 * SR)
        seg = rng.standard_normal(len(t) - i) * np.exp(-t[: len(t) - i] / dec) * amp
        x[i:] += seg.astype(np.float32)
    return _norm(_band(x, 1500, 12000), peak_db)


def shimmer(d=0.9, peak_db=-25, density=26):
    t = _t(d)
    x = np.zeros(len(t), np.float32)
    for _ in range(density):
        t0 = rng.uniform(0, d * 0.7)
        f = rng.uniform(2600, 7000)
        i = int(t0 * SR)
        tt = t[: len(t) - i]
        x[i:] += (np.sin(2 * np.pi * f * tt) * np.exp(-tt / rng.uniform(0.05, 0.16))
                  * rng.uniform(0.3, 1)).astype(np.float32)
    env = np.minimum(1, t / 0.05) * np.exp(-t / (d * 0.6))
    return _norm(x * env, peak_db)


def riser(d=1.2, peak_db=-22):
    t = _t(d)
    n = len(t)
    noise = rng.standard_normal(n).astype(np.float32)
    lo, hi = _band(noise, 300, 1500), _band(noise, 2000, 8000)
    k = (t / d) ** 2
    x = lo * (1 - k) + hi * k
    f = 180 * (5 ** (t / d))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
    env = (t / d) ** 2.5
    return _norm((x + tone) * env, peak_db)


def impact(peak_db=-15):
    d = 0.9
    t = _t(d)
    f = 38 + 50 * np.exp(-t / 0.06)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.28)
    crack = _band(rng.standard_normal(len(t)).astype(np.float32), 800, 7000) * np.exp(-t / 0.03) * 0.5
    return _norm(boom + crack, peak_db)


def chime(peak_db=-20):
    """Two-note notification ding."""
    d = 0.75
    t = _t(d)
    x = np.zeros(len(t), np.float32)
    for t0, f in ((0.0, 1318.5), (0.11, 1760.0)):
        i = int(t0 * SR)
        tt = t[: len(t) - i]
        note = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * 2 * f * tt)
                + 0.12 * np.sin(2 * np.pi * 3 * f * tt)) * np.exp(-tt / 0.22)
        x[i:] += note.astype(np.float32) * np.minimum(1, tt / 0.003)
    return _norm(x, peak_db)


def build_track(events, duration):
    """events: list of (time_seconds, sound_array, align) where align is 'start' or 'center'."""
    out = np.zeros(int(duration * SR) + SR, np.float32)
    for t0, snd, align in events:
        i = int((t0 - (len(snd) / SR / 2 if align == "center" else 0)) * SR)
        if i < 0:
            snd, i = snd[-i:], 0
        out[i:i + len(snd)] += snd[: len(out) - i]
    return out[: int(duration * SR)]


def swell(d=1.6, peak_db=-24):
    """Soft airy swell with a gentle high chord: a premium replacement for glittery shimmer."""
    t = _t(d)
    n = len(t)
    air = _band(rng.standard_normal(n).astype(np.float32), 3000, 11000) * 0.5
    chord = np.zeros(n, np.float32)
    for f, g in ((880.0, 1.0), (1108.7, 0.7), (1318.5, 0.6), (1760.0, 0.35)):
        chord += (g * np.sin(2 * np.pi * f * t + rng.uniform(0, 6))).astype(np.float32)
    env = np.minimum(1, (t / (d * 0.3)) ** 1.5) * np.exp(-np.maximum(0, t - d * 0.3) / (d * 0.35))
    return _norm((air + chord * 0.25) * env, peak_db)


def thump(peak_db=-17):
    """Rounded low thump (no crack): elegant emphasis."""
    d = 0.6
    t = _t(d)
    f = 55 + 35 * np.exp(-t / 0.05)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.2) * np.minimum(1, t / 0.004)
    return _norm(x, peak_db)
