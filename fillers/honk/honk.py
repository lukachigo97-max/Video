"""Mask the slip at source 22.0-22.52 ("სიკვდილის") with a synthetic street car horn.

Usage: python3 honk.py <orig44.wav> <out.wav> <preview.wav>
"""
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

orig_p, out_p, prev_p = sys.argv[1:4]
SR = 44100
WORD = (21.98, 22.53)      # the wrong word, incl. the shared 'ს'
H0, HDUR = 21.90, 0.60      # horn starts just before the word and ends as 'კვდომა' begins

w = wave.open(orig_p)
ch = w.getnchannels()
x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64).reshape(-1, ch) / 32768
mono = x.mean(1)
rng = np.random.default_rng(3)


def sos(kind, f, order=4):
    return butter(order, f, kind, fs=SR, output="sos")


# ---- horn: two detuned, slightly wobbly buzzy tones (classic dual-tone car horn)
n = int(HDUR * SR)
t = np.arange(n) / SR
horn = np.zeros(n)
for f0, amp in ((412.0, 1.0), (517.0, 0.85)):
    wob = 1 + 0.004 * np.sin(2 * np.pi * 5.3 * t + rng.uniform(0, 6)) + 0.002 * rng.standard_normal(n).cumsum() / np.sqrt(n)
    ph = 2 * np.pi * np.cumsum(f0 * wob) / SR
    # band-limited sawtooth-ish: sum of harmonics with 1/k roll-off
    tone = sum(np.sin(k * ph) / k for k in range(1, 18) if k * f0 < 9000)
    horn += amp * tone
horn = np.tanh(2.2 * horn / np.abs(horn).max())            # diaphragm saturation
# horn body resonance + speaker band limits
horn = sosfilt(sos("bandpass", [300, 4200]), horn)
pk = sosfilt(sos("bandpass", [1500, 2600], 2), horn)
horn = horn + 0.6 * pk
# envelope: quick bite, steady, short release
env = np.ones(n)
a, r = int(0.018 * SR), int(0.05 * SR)
env[:a] = np.linspace(0, 1, a) ** 0.7
env[-r:] = np.linspace(1, 0, r) ** 1.5
env *= 1 + 0.06 * np.exp(-t / 0.05)                          # small initial "blat"
horn *= env

# ---- distance: soften highs, add street reflections + short tail
horn = sosfiltfilt(sos("lowpass", 2400), horn)   # far away: highs mostly gone
tail_len = int(0.9 * SR)
out = np.zeros(n + tail_len)
out[:n] += horn
for d_ms, g in ((13, 0.30), (24, 0.20), (37, 0.12)):
    d = int(d_ms * SR / 1000)
    out[d:d + n] += g * sosfilt(sos("lowpass", 2600), horn)
noise = rng.standard_normal(len(out))
ir = noise[:int(0.6 * SR)] * np.exp(-np.arange(int(0.6 * SR)) / (0.035 * SR))
ir = sosfilt(sos("lowpass", 2200), ir)
rev = np.zeros(len(out))
rc = np.convolve(horn, ir)[:len(out)]
rev[:len(rc)] = rc
out += 0.05 * rev / (np.abs(rev).max() + 1e-9) * np.abs(horn).max() * 3

# ---- level: faint, like a car further down the street (~16 dB below the v3 horn)
voice_rms = np.sqrt((mono[int(20.3 * SR):int(21.8 * SR)] ** 2).mean())
horn_rms = np.sqrt((out[:n] ** 2).mean())
out *= voice_rms * 0.25 / horn_rms

# ---- mute the wrong word completely, smooth 25 ms ramps
gain = np.ones(len(mono))
a0, a1 = int(WORD[0] * SR), int(WORD[1] * SR)
rmp = int(0.025 * SR)
gain[a0:a1] = 0.0
gain[a0 - rmp:a0] = np.linspace(1, gain[a0], rmp)
gain[a1:a1 + rmp] = np.linspace(gain[a0], 1, rmp)
y = x * gain[:, None]
h0 = int(H0 * SR)
y[h0:h0 + len(out)] += out[:, None] * np.array([1.0, 0.92])[:ch]   # tiny stereo offset

peak = np.abs(y).max()
if peak > 0.98:
    y *= 0.98 / peak
print("horn rms/voice rms = 0.25, peak %.2f" % peak)


def save(p, sig, s=0.0, e=None):
    sig = sig[int(s * SR):int(e * SR) if e else None]
    f = wave.open(p, "wb")
    f.setnchannels(ch); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes((np.clip(sig, -1, 1) * 32767).astype(np.int16).tobytes())
    f.close()


save(out_p, y)
save(prev_p, y, 19.8, 23.4)
