"""Mute the slip at source 21.98-22.53 ("სიკვდილის").

The word is silenced and the gap is filled with the recording's own background
noise taken from a natural pause (16.60-17.30 s), so it doesn't sound like a dropout.

Usage: python3 mute.py <orig44.wav> <out.wav> <preview.wav>
"""
import sys
import wave

import numpy as np

orig_p, out_p, prev_p = sys.argv[1:4]
SR = 44100
WORD = (21.98, 22.53)
ROOM = (16.60, 17.30)
RAMP = 0.025

w = wave.open(orig_p)
ch = w.getnchannels()
x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64).reshape(-1, ch) / 32768

a0, a1 = int(WORD[0] * SR), int(WORD[1] * SR)
r = int(RAMP * SR)
gain = np.ones(len(x))
gain[a0:a1] = 0.0
gain[a0 - r:a0] = np.linspace(1, 0, r)
gain[a1:a1 + r] = np.linspace(0, 1, r)

room = x[int(ROOM[0] * SR):int(ROOM[0] * SR) + (a1 - a0) + 2 * r]
y = x * gain[:, None]
y[a0 - r:a1 + r] += room * (1 - gain[a0 - r:a1 + r, None])


def save(p, sig, s=0.0, e=None):
    sig = sig[int(s * SR):int(e * SR) if e else None]
    f = wave.open(p, "wb")
    f.setnchannels(ch); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes((np.clip(sig, -1, 1) * 32767).astype(np.int16).tobytes())
    f.close()


save(out_p, y)
save(prev_p, y, 19.8, 23.4)
