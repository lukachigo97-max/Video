#!/usr/bin/env python3
"""Clean up and master the voiceover for the reel.

Usage: python3 voice.py <input (audio or video)> <output.wav>

The source is a phone recording (AAC ~60 kb/s, band-limited to ~10 kHz, boomy 100-400 Hz,
thin presence). Chain: high-pass -> mud cut -> presence lift -> light denoise -> soft gate (threshold follows the take's level) -> de-ess ->
gentle compression -> subtle exciter for air above the codec cut-off -> peak limiter ->
measured gain to -14 LUFS integrated, limited at -1.5 dB (Instagram/Reels level).
"""
import json
import subprocess
import sys

SRC, OUT = sys.argv[1:3]

CHAIN = ",".join([
    "aresample=48000",
    "pan=mono|c0=0.5*c0+0.5*c1",
    "highpass=f={hpf}:poles=2",
    "highpass=f={hpf}:poles=2",             # 24 dB/oct: phone rumble/handling
    "lowshelf=f=200:g={shelf:.1f}",         # extra bass cut, only for boomy takes
    "equalizer=f=170:t=q:w=1.0:g=-5",       # proximity boom
    "equalizer=f=340:t=q:w=1.4:g=-2.5",     # boxiness
    "equalizer=f=2800:t=q:w=0.9:g=3.5",     # intelligibility
    "equalizer=f=6000:t=q:w=1.1:g=3",       # presence
    "equalizer=f=9000:t=q:w=1.2:g=2",       # a little air below the codec cut-off
    "afftdn=nr=8:nf=-55:tn=1",              # light broadband denoise, tracks the noise
    "agate=threshold={gate:.5f}:ratio=3:range=0.06:attack=8:release=220:knee=2",  # quiet pauses
    "deesser=i=0.35:m=0.5:f=0.5:s=o",
    "acompressor=threshold=-26dB:ratio=3:attack=6:release=120:knee=6:makeup=5dB",
    "aexciter=amount=1.2:drive=5:freq=6500:ceil=16000:blend=0",
    "lowpass=f=16000",
])


def speech_rms_db():
    """Overall RMS of the recording (mostly speech) after the high-pass, in dBFS."""
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", SRC, "-vn", "-af",
                          "highpass=f=100:poles=2,astats=measure_overall=RMS_level:measure_perchannel=0",
                          "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    return float([ln for ln in log.splitlines() if "RMS level" in ln][-1].split()[-1])


def low_excess():
    """Bass level of the take relative to its 300-3000 Hz band: (50-100 Hz, 100-200 Hz) in dB."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-vn", "-f", "f32le", "-ac", "1",
                          "-ar", "48000", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    n = 4096
    fr = x[:len(x) // n * n].reshape(-1, n) * np.hanning(n)
    P = (np.abs(np.fft.rfft(fr, axis=1)) ** 2).mean(0)
    f = np.fft.rfftfreq(n, 1 / 48000)
    db = 10 * np.log10(P + 1e-20)
    ref = db[(f > 300) & (f < 3000)].mean()
    return db[(f >= 50) & (f < 100)].mean() - ref, db[(f >= 100) & (f < 200)].mean() - ref


# Low end: the first take (100-200 Hz ~ +17 dB over the mids) sounded right with the fixed EQ;
# boomier takes get an extra shelf cut for the difference, and a higher high-pass if they rumble.
lo1, lo2 = low_excess()
SHELF = max(-10.0, min(0.0, 16.7 - lo2))
HPF = 115 if lo1 > 12 else 90
# gate opens ~17 dB under the average speech level (works for quiet and loud takes alike)
GATE = 10 ** ((speech_rms_db() - 17) / 20)
CHAIN = CHAIN.format(gate=GATE, shelf=SHELF, hpf=HPF)
print(f"low end: 50-100 {lo1:+.1f} dB, 100-200 {lo2:+.1f} dB -> high-pass {HPF} Hz, shelf {SHELF:+.1f} dB")


def run(af, out=None):
    cmd = ["ffmpeg", "-hide_banner", "-y", "-i", SRC, "-vn", "-af", af]
    cmd += (["-c:a", "pcm_s24le", out] if out else ["-f", "null", "-"])
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stderr


# pass 1: measure integrated loudness of the processed voice
log = run(CHAIN + ",ebur128")
I = float([ln for ln in log.splitlines() if ln.strip().startswith("I:")][-1].split()[1])
# pass 2: gain to -14 LUFS, then a brick-wall limiter at -1.5 dB (4x oversampled). The limiter
# shaves a little loudness off, so measure and correct once more.
def master(gain):
    run(CHAIN + f",volume={gain:.2f}dB,aresample=192000,"
        "alimiter=limit=0.841:attack=1:release=50:level=false,aresample=48000", OUT)
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", OUT, "-af", "ebur128",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    return float([ln for ln in log.splitlines() if ln.strip().startswith("I:")][-1].split()[1])


gain = -14.0 - I
for _ in range(3):
    got = master(gain)
    if abs(got + 14.0) < 0.2:
        break
    gain += -14.0 - got
print(f"loudness {I:.1f} LUFS -> gain {gain:+.1f} dB -> {got:.1f} LUFS")
print("wrote", OUT)
