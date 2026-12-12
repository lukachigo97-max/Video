"""QA for rendered reels: format, duration, letterbox purity, flicker / glitch scan, contact sheet.

  python3 -I qa.py OUT_DIR/reel.mp4 [more.mp4 ...]
"""
import json
import subprocess
import sys

import cv2
import numpy as np


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                          'stream=codec_name,width,height,r_frame_rate,pix_fmt,color_space,color_transfer,'
                          'color_primaries:format=duration,size,bit_rate', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def frames(path, w=270, h=480):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={w}:{h}:flags=area',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


def main():
    for path in sys.argv[1:]:
        info = probe(path)
        v = [s for s in info['streams'] if s.get('width')][0]
        fmt = info['format']
        print(f"\n{path}\n  {v['codec_name']} {v['width']}x{v['height']} {v['r_frame_rate']} {v['pix_fmt']} "
              f"{v.get('color_space')}/{v.get('color_transfer')}/{v.get('color_primaries')}  "
              f"{float(fmt['duration']):.2f}s  {int(fmt['size']) / 1e6:.1f} MB  "
              f"{int(fmt['bit_rate']) / 1e6:.1f} Mb/s  streams={[s['codec_name'] for s in info['streams']]}")
        lum, diffs, bar_max, means = [], [], 0, []
        prev = None
        thumbs = []
        for i, f in enumerate(frames(path)):
            g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32)
            rows = np.where(g.max(1) > 6)[0]
            band = (rows.min(), rows.max()) if len(rows) else (0, 0)
            if band[1] - band[0] < 300:                 # letterboxed: check the bars stay black
                bar_max = max(bar_max, int(g[:band[0]].max(initial=0)), int(g[band[1] + 1:].max(initial=0)))
            lum.append(g.mean())
            means.append(f.reshape(-1, 3).mean(0))
            if prev is not None:
                diffs.append(np.abs(g - prev).mean())
            prev = g
            if i % 15 == 0:
                thumbs.append(f[:, :, ::-1].copy())
        lum, diffs = np.array(lum), np.array(diffs)
        med = np.median(diffs)
        spikes = np.where(diffs > max(6 * med, 8))[0] + 1
        print(f'  frames {len(lum)}  mean luma {lum.mean():.1f}  letterbox max {bar_max}  '
              f'frame-diff median {med:.2f}  cuts/spikes at frames {spikes.tolist()}')
        m = np.array(means)
        print(f'  average RGB {m.mean(0).round(1).tolist()}  (R-G {m[:, 0].mean() - m[:, 1].mean():+.1f}, '
              f'B-G {m[:, 2].mean() - m[:, 1].mean():+.1f})')
        cols = 10
        rows_ = (len(thumbs) + cols - 1) // cols
        h, w = thumbs[0].shape[:2]
        sheet = np.zeros((rows_ * h, cols * w, 3), np.uint8)
        for k, t in enumerate(thumbs):
            r, c = divmod(k, cols)
            sheet[r * h:(r + 1) * h, c * w:(c + 1) * w] = t
            cv2.putText(sheet, f'{k * 0.5:.1f}', (c * w + 4, r * h + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                        (0, 255, 255), 1, cv2.LINE_AA)
        out = path.rsplit('.', 1)[0] + '_sheet.jpg'
        cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
        print('  sheet', out)


if __name__ == '__main__':
    main()
