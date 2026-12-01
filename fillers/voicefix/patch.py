"""Replace 'სიკვდილის' (src 22.03-22.52) with voice-converted 'ქსოვილის'."""
import sys, wave, numpy as np
from scipy.signal import butter, sosfiltfilt, resample_poly
orig_p, conv_p, out_p, preview_p = sys.argv[1:5]
SR = 44100
O0, O1 = 22.03, 22.52          # slot in the original
C0, C1 = 1.05, 1.56            # new word in the converted phrase (12.8 kHz timeline)

w = wave.open(orig_p); ch = w.getnchannels()
orig = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64).reshape(-1, ch) / 32768
w = wave.open(conv_p)
conv = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768

# 1) vocoder output is really 12.8 kHz -> 44.1 kHz
conv = resample_poly(conv, 441, 128)
seg = conv[int(C0 * SR):int(C1 * SR)]
# 2) fit exactly into the slot (4% resample => +0.7 semitone, which lands on the speaker's own pitch)
n_slot = int(round((O1 - O0) * SR))
seg = resample_poly(seg, n_slot, len(seg))[:n_slot]
if len(seg) < n_slot: seg = np.pad(seg, (0, n_slot - len(seg)))

def band(x, lo, hi):
    if hi is None: sos = butter(6, lo, "highpass", fs=SR, output="sos")
    else: sos = butter(6, [lo, hi], "bandpass", fs=SR, output="sos")
    return sosfiltfilt(sos, x)
def env(x, ms=6):
    k = int(SR * ms / 1000); return np.sqrt(np.convolve(x ** 2, np.ones(k) / k, "same"))

mono = orig.mean(1)
# 3) bandwidth extension: shaped noise above 6.2 kHz following the 4-6.2 kHz envelope,
#    with the HF/MF ratio measured on the speaker's own 'ს' (21.96-22.06 and 22.43-22.50)
ref_s = np.concatenate([mono[int(21.96*SR):int(22.06*SR)], mono[int(22.43*SR):int(22.50*SR)]])
ratio = np.sqrt((band(ref_s, 6200, None) ** 2).mean() / ((band(ref_s, 4000, 6200) ** 2).mean() + 1e-12))
rng = np.random.default_rng(7)
noise = band(rng.standard_normal(len(seg)), 6200, 15000)
noise /= np.sqrt((noise ** 2).mean())
hf = noise * env(band(seg, 4000, 6200)) * ratio
seg = seg + hf
# 4) loudness match: voiced RMS of the new word == voiced RMS of the original word
def voiced_rms(x):
    e = env(x, 20); thr = e.max() * 0.25; return np.sqrt((x[e > thr] ** 2).mean())
g = voiced_rms(mono[int(O0*SR):int(O1*SR)]) / voiced_rms(seg)
seg *= g
# 6) splice with 12 ms equal-power crossfades (both joins sit in a sibilant / stop closure)
xf = int(0.012 * SR)
a0, a1 = int(O0 * SR), int(O1 * SR)
out = orig.copy()
fade_in = np.sin(np.linspace(0, np.pi / 2, xf)) ** 2
new = np.tile(seg[:, None], (1, ch))
blend = out[a0:a1].copy()
blend[:] = new
blend[:xf] = out[a0:a0+xf] * (1 - fade_in[:, None]) + new[:xf] * fade_in[:, None]
blend[-xf:] = new[-xf:] * (1 - fade_in[:, None]) + out[a1-xf:a1] * fade_in[:, None]
out[a0:a1] = blend
# 7) transplant the speaker's real 'ქს' (from 'ქსელია', 8.985-9.145) over the converted one,
#    shortening the stationary 's' so it fits the converted burst+s slot (22.090-22.188)
def piece(s0, s1): return orig[int(s0*SR):int(s1*SR)].copy()
xs = int(0.006 * SR)
burst, s_tail = piece(8.985, 9.035), piece(9.080, 9.145)
f = np.sin(np.linspace(0, np.pi/2, xs))[:, None] ** 2
ks = np.concatenate([burst[:-xs], burst[-xs:] * (1 - f) + s_tail[:xs] * f, s_tail[xs:]])
r0 = int(22.090 * SR); r1 = r0 + len(ks)
ks[:xs] = out[r0:r0+xs] * (1 - f) + ks[:xs] * f
ks[-xs:] = ks[-xs:] * (1 - f) + out[r1-xs:r1] * f
out[r0:r1] = ks
print("ks transplant %.3f-%.3f" % (r0/SR, r1/SR))
print("gain dB %.1f  hf ratio %.2f" % (20*np.log10(g), ratio))
def save(p, x, s=0, e=None):
    x = x[int(s*SR):int(e*SR) if e else None]
    w = wave.open(p, "wb"); w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
save(out_p, out)
save(preview_p, out, 17.4, 25.0)
