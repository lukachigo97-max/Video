#!/bin/sh
# Proxy for the iPhone HDR clip (HEVC 10-bit HLG / BT.2020, Dolby Vision) used as NEW_8048.
# HLG -> linear -> Hable tone map -> BT.709 SDR, then per-channel curves that match the phone's
# own SDR export of the same footage (assets/new8048_sdr_match_curves.txt), so it sits with the
# other SDR clips before build.py's per-shot colour match.
# Usage: sh hdr_proxy.sh <input.mov> <proxy_dir>/NEW_8048.mp4
set -e
CURVES=$(cat "$(dirname "$0")/assets/new8048_sdr_match_curves.txt")
ffmpeg -v error -y -i "$1" -an -vf "zscale=tin=arib-std-b67:min=bt2020nc:pin=bt2020:rin=tv:t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=rgb24,$CURVES,format=yuv420p,scale=-2:1920:flags=lanczos,crop=1080:1920,fps=30" \
  -c:v libx264 -crf 14 -preset medium -colorspace bt709 -color_primaries bt709 -color_trc bt709 "$2"
