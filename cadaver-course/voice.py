#!/usr/bin/env python3
"""Clean up and master the voiceover for the reel.

Usage: python3 voice.py <input (audio or video)> <output.wav>

The source is a phone recording (AAC ~60 kb/s, band-limited to ~10 kHz, boomy 100-400 Hz,
thin presence). Chain: high-pass -> mud cut -> presence lift -> light denoise -> soft gate -> de-ess ->
gentle compression -> subtle exciter for air above the codec cut-off -> two-pass loudness
normalisation to -14 LUFS integrated, -1.5 dBTP (Instagram/Reels level).
"""
import json
import subprocess
import sys

SRC, OUT = sys.argv[1:3]

CHAIN = ",".join([
    "aresample=48000",
    "pan=mono|c0=0.5*c0+0.5*c1",
    "highpass=f=85:poles=2",
    "equalizer=f=170:t=q:w=1.0:g=-5",       # proximity boom
    "equalizer=f=340:t=q:w=1.4:g=-2.5",     # boxiness
    "equalizer=f=2800:t=q:w=0.9:g=3.5",     # intelligibility
    "equalizer=f=6000:t=q:w=1.1:g=3",       # presence
    "equalizer=f=9000:t=q:w=1.2:g=2",       # a little air below the codec cut-off
    "afftdn=nr=8:nf=-55:tn=1",              # light broadband denoise, tracks the noise
    "agate=threshold=0.004:ratio=3:range=0.06:attack=8:release=220:knee=2",  # quiet the pauses
    "deesser=i=0.35:m=0.5:f=0.5:s=o",
    "acompressor=threshold=-26dB:ratio=3:attack=6:release=120:knee=6:makeup=5dB",
    "aexciter=amount=1.2:drive=5:freq=6500:ceil=16000:blend=0",
    "lowpass=f=16000",
])


def run(af, out=None):
    cmd = ["ffmpeg", "-hide_banner", "-y", "-i", SRC, "-vn", "-af", af]
    cmd += (["-c:a", "pcm_s24le", out] if out else ["-f", "null", "-"])
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stderr


# pass 1: measure
log = run(CHAIN + ",loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json")
m = json.loads(log[log.rindex("{"):log.rindex("}") + 1])
# pass 2: linear normalisation with the measured values
ln = (f"loudnorm=I=-14:TP=-1.5:LRA=7:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
      f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
      f"offset={m['target_offset']}:linear=true")
run(CHAIN + "," + ln + ",aresample=48000", OUT)
print("wrote", OUT)
