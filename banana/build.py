#!/usr/bin/env python3
"""Assemble a Banana Nana Dance episode (Step 5 of the production pack).

Usage:
    python3 build.py <song.json> <assets_dir> <output.mp4> [--placeholders]

<assets_dir> holds the Suno track and the eight image-to-video clips named in
song.json. Edit each scene's "start" in song.json to the real timestamp (in
seconds) where its lyric line starts in your Suno track.

What it does, following the pack:
  * the song is the spine: picture is cut to it, trimmed at "end" with a short fade;
  * scene cuts snap to the nearest beat of the song's BPM grid (anchored on the
    first lyric), so every change lands on the beat; hard cuts are not snapped,
    so "Freeze" cuts exactly where the word is sung;
  * clips are always used from their first frame and trimmed from the end, so the
    locked first frame is never lost; a clip that is too short holds its last frame;
  * a half-second cross-dissolve between scenes, except the hard cuts listed in
    "hard_cuts" (scene 6, "Freeze");
  * lyrics as large captions in the bottom third, one half-line at a time,
    timed from the real lyric starts (not the snapped cuts);
  * exports 1920x1080, 30 fps, H.264 + AAC.

--placeholders fills in any missing clip with a numbered test card, and a
missing song with a 120 BPM click track, so the timing and captions can be
checked before any credits are spent.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1920, 1080, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "Fredoka.ttf")  # SIL OFL, see fonts/OFL.txt

CAPTION_FILL = (255, 255, 255)
CAPTION_STROKE = (74, 32, 90)      # deep plum outline reads on any bright scene
CAPTION_SIZE = 92
CAPTION_MAX_W = 1720
CAPTION_CY = 930                   # centre of the bottom third
MAX_STRETCH = 1.2                  # most a short clip is slowed before it holds


def run(args):
    subprocess.run(args, check=True)


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def caption_font(size):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name("Bold")
    except (OSError, ValueError):
        pass
    return f


# ---------------------------------------------------------------- placeholders
def placeholder_clip(path, n, seconds=8.0):
    """A numbered test card with moving pattern so dissolves and trims are visible."""
    label = path + ".label.png"
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((560, 240, 1360, 640), 60, fill=(255, 214, 10, 235))
    d.text((W / 2, 440), f"SCENE {n}", font=caption_font(150), fill=(74, 32, 90), anchor="mm")
    im.save(label)
    run(["ffmpeg", "-v", "error", "-y",
         "-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r={FPS}:d={seconds}",
         "-i", label, "-filter_complex", "[0:v][1:v]overlay=0:0,format=yuv420p",
         "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", path])
    os.remove(label)


def placeholder_song(path, seconds, bpm):
    beat = 60.0 / bpm
    bar = beat * 4
    expr = (f"0.5*exp(-25*mod(t,{beat}))*sin(2*PI*if(lt(mod(t,{bar}),{beat / 2}),1320,880)*t)")
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", f"aevalsrc='{expr}':s=44100:d={seconds}", "-c:a", "libmp3lame", "-q:a", "4", path])


# ---------------------------------------------------------------- timing
def plan(cfg, song_len):
    scenes = cfg["scenes"]
    end = cfg.get("end") or song_len
    if end > song_len + 0.01:
        sys.exit(f"end {end:.2f}s is past the end of the song ({song_len:.2f}s)")
    starts = [float(s["start"]) for s in scenes]
    if any(b <= a for a, b in zip(starts, starts[1:])):
        sys.exit("scene starts in song.json must increase")
    if starts[-1] >= end:
        sys.exit("last scene starts after the end of the song")

    cuts = list(starts)
    if cfg.get("snap_cuts_to_beat", True):
        beat = 60.0 / cfg.get("bpm", 120)
        anchor = starts[0]
        hard = set(cfg.get("hard_cuts", []))
        for i in range(1, len(cuts)):
            if (i + 1) in hard:
                continue  # a hard cut lands exactly on its word ("Freeze"), not the grid
            snapped = anchor + round((starts[i] - anchor) / beat) * beat
            if abs(snapped - starts[i]) > 0.001:
                print(f"  scene {i + 1}: cut snapped {starts[i]:.2f}s -> {snapped:.2f}s")
            cuts[i] = snapped
    cuts[0] = 0.0  # scene 1 also covers any intro before the first line

    frames = [round(c * FPS) for c in cuts] + [round(end * FPS)]
    if any(b - a < FPS for a, b in zip(frames, frames[1:])):
        sys.exit("a scene is shorter than one second after snapping; check the starts")
    return end, frames


def captions(cfg, end):
    """(text, t_in, t_out) per half-line, from the real lyric starts."""
    scenes = cfg["scenes"]
    out = []
    for i, s in enumerate(scenes):
        t0 = float(s["start"])
        t1 = float(scenes[i + 1]["start"]) if i + 1 < len(scenes) else end
        lines = s.get("lyric") or []
        times = s.get("lyric_times") or [t0 + k * (t1 - t0) / len(lines) for k in range(len(lines))]
        for k, text in enumerate(lines):
            t_out = times[k + 1] if k + 1 < len(lines) else t1
            out.append((text, times[k], min(t_out, end - 0.05)))
    return out


# ---------------------------------------------------------------- rendering
def render_segments(cfg, assets, work, frames):
    hard = set(cfg.get("hard_cuts", []))
    dis = int(cfg.get("dissolve_frames", 15))
    pre_h, post_h = (dis + 1) // 2, dis // 2   # transition centred on the cut
    n = len(cfg["scenes"])
    segs = []
    for i, s in enumerate(cfg["scenes"]):
        into = i > 0 and (i + 1) not in hard
        out_of = i + 1 < n and (i + 2) not in hard
        pre = pre_h if into else 0
        post = post_h if out_of else 0
        need = frames[i + 1] - frames[i] + pre + post
        src = os.path.join(assets, s["clip"])
        have = probe_duration(src) * FPS
        # a short clip is first slowed slightly (invisible up to ~20%), then holds
        stretch = min(MAX_STRETCH, max(1.0, need / have))
        hold = max(0, need - int(have * stretch) + 1)
        if stretch > 1.001 or hold > 2:
            msg = f"  scene {i + 1}: clip is {have / FPS:.2f}s, needs {need / FPS:.2f}s - "
            msg += f"slowed {100 * (stretch - 1):.0f}%"
            if hold > 2:
                msg += f", last frame held {hold / FPS:.2f}s"
            print(msg)
        vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
              f"crop={W}:{H},setsar=1")
        if stretch > 1.001:
            vf += f",setpts={stretch:.5f}*PTS"
        vf += f",fps={FPS}"
        if hold:
            vf += f",tpad=stop_mode=clone:stop={hold}"
        vf += ",format=yuv420p"
        out = os.path.join(work, f"seg{i + 1}.mp4")
        # always from the clip's first frame: trim from the end only
        run(["ffmpeg", "-v", "error", "-y", "-i", src, "-an", "-vf", vf,
             "-frames:v", str(need), "-c:v", "libx264", "-crf", "14", "-preset", "fast", out])
        segs.append((out, need, into))
    return segs, dis


def assemble(segs, dis, work):
    args = ["ffmpeg", "-v", "error", "-y"]
    for path, _, _ in segs:
        args += ["-i", path]
    # one timebase everywhere: concat changes it, and xfade refuses a mismatch
    fc = [f"[{k}:v]settb=1/{FPS},setpts=N[i{k}]" for k in range(len(segs))]
    last, acc = "i0", segs[0][1]
    for k, (_, nframes, dissolve) in enumerate(segs[1:], start=1):
        tag = f"x{k}"
        if dissolve:
            off = (acc - dis) / FPS
            fc.append(f"[{last}][i{k}]xfade=transition=fade:duration={dis / FPS:.4f}:"
                      f"offset={off:.4f}[{tag}]")
            acc += nframes - dis
        else:
            fc.append(f"[{last}][i{k}]concat=n=2:v=1:a=0,settb=1/{FPS},setpts=N[{tag}]")
            acc += nframes
        last = tag
    base = os.path.join(work, "base.mp4")
    run(args + ["-filter_complex", ";".join(fc), "-map", f"[{last}]",
                "-c:v", "libx264", "-crf", "14", "-preset", "fast", base])
    return base, acc


def caption_png(text, path):
    size = CAPTION_SIZE
    f = caption_font(size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    while tmp.textlength(text, font=f) > CAPTION_MAX_W and size > 40:
        size -= 4
        f = caption_font(size)
    stroke = max(6, size // 9)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((W / 2, CAPTION_CY + 8), text, font=f, fill=(0, 0, 0, 120),
                            anchor="mm", stroke_width=stroke, stroke_fill=(0, 0, 0, 120))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(10)))
    ImageDraw.Draw(im).text((W / 2, CAPTION_CY), text, font=f, fill=CAPTION_FILL,
                            anchor="mm", stroke_width=stroke, stroke_fill=CAPTION_STROKE)
    im.save(path)


def compose(base, song, caps, end, work, out):
    args = ["ffmpeg", "-v", "error", "-y", "-i", base, "-i", song]
    fc, last = [], "0:v"
    for k, (text, t0, t1) in enumerate(caps):
        png = os.path.join(work, f"cap{k:02d}.png")
        caption_png(text, png)
        args += ["-loop", "1", "-t", f"{t1:.3f}", "-i", png]
        idx = k + 2
        fo = min(0.12, (t1 - t0) / 4)
        fc.append(f"[{idx}:v]format=rgba,fade=t=in:st={t0:.3f}:d=0.12:alpha=1,"
                  f"fade=t=out:st={t1 - fo:.3f}:d={fo:.3f}:alpha=1[c{k}]")
        fc.append(f"[{last}][c{k}]overlay=0:0:enable='between(t,{t0:.3f},{t1:.3f})'[v{k}]")
        last = f"v{k}"
    fc.append(f"[{last}]fade=t=out:st={end - 0.5:.3f}:d=0.5,format=yuv420p[vout]")
    fc.append(f"[1:a]atrim=0:{end:.3f},afade=t=out:st={end - 0.8:.3f}:d=0.8[aout]")
    run(args + ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
                "-t", f"{end:.3f}", "-r", str(FPS),
                "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-profile:v", "high",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    cfg_path, assets, out = sys.argv[1:4]
    placeholders = "--placeholders" in sys.argv
    with open(cfg_path) as fh:
        cfg = json.load(fh)
    work = out + ".work"
    os.makedirs(work, exist_ok=True)

    song = os.path.join(assets, cfg["song"])
    if not os.path.exists(song):
        if not placeholders:
            sys.exit(f"missing song: {song} (use --placeholders for a click track)")
        print("  song missing: using a click track")
        song = os.path.join(work, "click.mp3")
        placeholder_song(song, (cfg.get("end") or 64.0) + 1, cfg.get("bpm", 120))
    for i, s in enumerate(cfg["scenes"]):
        p = os.path.join(assets, s["clip"])
        if not os.path.exists(p):
            if not placeholders:
                sys.exit(f"missing clip: {p} (use --placeholders for test cards)")
            print(f"  scene {i + 1}: clip missing, using a test card")
            s["clip"] = os.path.abspath(os.path.join(work, f"placeholder{i + 1}.mp4"))
            placeholder_clip(s["clip"], i + 1)

    end, frames = plan(cfg, probe_duration(song))
    print("cuts (s):", " ".join(f"{f / FPS:.2f}" for f in frames))
    segs, dis = render_segments(cfg, assets, work, frames)
    base, total = assemble(segs, dis, work)
    assert total == frames[-1], (total, frames[-1])
    caps = captions(cfg, end)
    for text, t0, t1 in caps:
        print(f"  {t0:6.2f}-{t1:6.2f}  {text}")
    compose(base, song, caps, end, work, out)
    print("done", out, f"{end:.2f}s")


if __name__ == "__main__":
    main()
