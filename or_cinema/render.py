"""Render the OR reels (or a quick preview sheet of their shots).

  python3 -I render.py --footage DIR --models DIR --cache DIR --out DIR [--reels 1,2,3] [--preview]

--footage holds the clips and photos (kept out of git), --models the ONNX
files rife_v4.9.onnx and depth_v2_base.onnx.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import cine  # noqa: E402
from reels import REELS  # noqa: E402


def preview(reel, ctx, out_dir, only=None):
    """Three graded frames (start, middle, end) per shot, one row per shot."""
    look = cine.LOOKS[reel['look']]
    cw, ch = cine.LAYOUTS[reel['layout']]
    fin = cine.Finisher(dict(look, grain=look['grain'] * 0.5), cw, ch)
    th = 200 if reel['layout'] == 'band' else 360
    tw = int(cw * th / ch)
    rows = []
    for i, shot in enumerate(reel['shots']):
        if only and (i + 1) not in only:
            continue
        frames = cine.shot_frames(shot, ctx, cw, ch, taus=(0.0, 0.5, 1.0))
        gains, ev, mask = cine.grade_params(frames, shot, cw, ch)
        tiles = []
        for f in frames:
            g = fin(cine.grade(f, look, gains, mask))
            t = cv2.resize((g * 255).astype(np.uint8)[:, :, ::-1], (tw, th), interpolation=cv2.INTER_AREA)
            tiles.append(np.pad(t, ((0, 4), (0, 4), (0, 0))))
        row = np.hstack(tiles)
        cv2.putText(row, f"{i + 1} {shot['src'][:18]} {ev:+.1f}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 255, 255), 1, cv2.LINE_AA)
        rows.append(row)
    sheet = np.vstack(rows)
    p = os.path.join(out_dir, f"preview_{reel['name']}.jpg")
    cv2.imwrite(p, sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(p, sheet.shape)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--footage', required=True)
    ap.add_argument('--models', required=True)
    ap.add_argument('--cache', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--reels', default='1,2,3')
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--only', default='', help='preview only these shot numbers, e.g. 3,5')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ctx = cine.Context(a.footage, a.models, a.cache)
    only = {int(x) for x in a.only.split(',') if x}
    for key in a.reels.split(','):
        reel = REELS[key]
        t0 = time.time()
        if a.preview:
            preview(reel, ctx, a.out, only)
        else:
            print(f"reel {key}: {reel['name']}", flush=True)
            cine.render_reel(reel, ctx, os.path.join(a.out, reel['name'] + '.mp4'),
                             log=lambda m: print(m, flush=True))
        print(f'  {time.time() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
