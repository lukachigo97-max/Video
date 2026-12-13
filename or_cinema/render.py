"""Render the OR reels (or a quick preview sheet of their shots).

  python3 -I render.py --footage DIR --models DIR --cache DIR --out DIR [--reels 1,2,3,4]
                       [--preview] [--only 1,2] [--workers 4]

--footage holds the clips and photos (kept out of git), --models the ONNX
files rife_v4.9.onnx and depth_v2_base.onnx. --only limits a preview or a
render to some shot numbers (a partial render joins just those shots).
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

TAUS = (0.0, 0.25, 0.5, 0.75, 1.0)


def preview(reel, ctx, out_dir, only=None):
    """Five graded frames per shot (camera path at tau 0, .25, .5, .75, 1), two shots per row."""
    look = cine.LOOKS[reel['look']]
    cw, ch = cine.LAYOUTS[reel['layout']]
    fin = cine.Finisher(dict(look, grain=look['grain'] * 0.5), cw, ch)
    th = 200 if reel['layout'] == 'band' else 330
    tw = int(cw * th / ch)
    blocks = []
    for i, shot in enumerate(reel['shots']):
        if only and (i + 1) not in only:
            continue
        src = cine.ShotSource(shot, ctx, cw, ch, preview=True)
        idx = [int(round(t * (src.n - 1))) for t in TAUS]
        gains, ev, mask = cine.grade_params(src.frame(src.n // 2), shot, cw, ch)
        smask = cine.spec_mask(shot, cw, ch)
        tiles = []
        for k in idx:
            tau = src.tau(k)
            e = cine.kf_linear(shot['ev'], tau)[0] if 'ev' in shot else 0.0
            g = fin(cine.grade(src.frame(k), look, gains, mask, kev=2.0 ** e, smask=smask), streak=shot.get('streak', 1.0))
            t = cv2.resize((g * 255).astype(np.uint8)[:, :, ::-1], (tw, th), interpolation=cv2.INTER_AREA)
            tiles.append(np.pad(t, ((0, 4), (0, 4), (0, 0))))
        row = np.hstack(tiles)
        cv2.putText(row, f"{i + 1} {shot['src'][:16]} {ev:+.1f}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 255, 255), 1, cv2.LINE_AA)
        blocks.append(np.pad(row, ((0, 0), (0, 12), (0, 0))))
    if len(blocks) % 2:
        blocks.append(np.zeros_like(blocks[0]))
    sheet = np.vstack([np.hstack(blocks[k:k + 2]) for k in range(0, len(blocks), 2)])
    suffix = '_' + '-'.join(map(str, sorted(only))) if only else ''
    p = os.path.join(out_dir, f"preview_{reel['name']}{suffix}.jpg")
    cv2.imwrite(p, sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(p, sheet.shape)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--footage', required=True)
    ap.add_argument('--models', required=True)
    ap.add_argument('--cache', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--reels', default='1,2,3,4')
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--only', default='', help='only these shot numbers, e.g. 1,2')
    ap.add_argument('--workers', type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    only = {int(x) for x in a.only.split(',') if x}
    t0 = time.time()
    keys = a.reels.split(',')
    if a.preview:
        for key in keys:
            preview(REELS[key], cine.Context(a.footage, a.models, a.cache), a.out, only)
    else:
        specs = []
        for key in keys:
            reel = REELS[key]
            print(f"reel {key}: {reel['name']}", flush=True)
            name = reel['name'] + ('_part' + '-'.join(map(str, sorted(only))) if only else '')
            specs.append((reel, os.path.join(a.out, name + '.mp4'), only))
        cine.render_reels(specs, a.footage, a.models, a.cache, workers=a.workers,
                          log=lambda m: print(m, flush=True))
    print(f'  {time.time() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
