"""Graphics for the case reel: animated full-screen case cards + talking-head labels."""
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
PHOTOS = os.path.join(HERE, "photos")
W, H, FPS = 1080, 1920, 30

F_KA_BLACK = os.path.join(FONTS, "NotoSansGeorgian-Black.ttf")
F_KA_XB = os.path.join(FONTS, "NotoSansGeorgian-ExtraBold.ttf")
F_KA_SB = os.path.join(FONTS, "NotoSansGeorgian-SemiBold.ttf")
F_KA_SERIF = os.path.join(FONTS, "NotoSerifGeorgian[wdth,wght].ttf")
F_EN_ITAL = os.path.join(FONTS, "PlayfairDisplay-Italic[wght].ttf")
F_EN_BLACK = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
F_EN_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F_EN_SB = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
F_EN_MED = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

# same palette as the "danger zones" reel
RED = (255, 59, 48)
YELLOW = (255, 214, 10)
WHITE = (255, 255, 255)
CARD = (12, 18, 30, 205)
# editorial card palette
INK = (236, 236, 240)
MUTED = (150, 160, 184)
CORAL = (240, 78, 60)  # slightly warmer red that sits well on navy
LINE = (255, 255, 255, 30)


def font(p, s, wght=None):
    f = ImageFont.truetype(p, s)
    if wght is not None:
        axes = f.get_variation_axes()
        vals = [wght if a["name"] == b"Weight" else a["default"] for a in axes]
        f.set_variation_by_axes(vals)
    return f


def is_ka(ch):
    return 0x10A0 <= ord(ch) <= 0x10FF or 0x1C90 <= ord(ch) <= 0x1CBF


def mtavruli(s):
    """Georgian capitals (Mtavruli) for small-caps style lines."""
    return "".join(chr(ord(c) - 0x10D0 + 0x1C90) if 0x10D0 <= ord(c) <= 0x10FA else c for c in s)


def runs(text):
    out = []
    for ch in text:
        k = is_ka(ch) or (out and out[-1][0] and ch in " ·")
        if out and out[-1][0] == k:
            out[-1][1] += ch
        else:
            out.append([k, ch])
    return out


def tracked(d, x, y, text, fka, fen, fill, track=0.0, anchor_y="m", measure=False):
    """Draw mixed KA/Latin text char by char with letter-spacing; returns width."""
    x0 = x
    for k, chunk in runs(text):
        f = fka if k else fen
        for ch in chunk:
            if not measure:
                col = fill(ch) if callable(fill) else fill
                d.text((x, y), ch, font=f, fill=col, anchor="l" + anchor_y)
            x += d.textlength(ch, font=f) + track
    return x - x0 - track


def caps_line(d, x, y, text, size, fill, track_em=0.16, arrow=CORAL, measure=False):
    fka = font(F_KA_SB, int(size * 1.02))
    fen = font(F_EN_SB, size)
    txt = mtavruli(text) if any(is_ka(c) for c in text) else text.upper()
    colf = (lambda ch: arrow if ch == "→" else fill)
    return tracked(d, x, y, txt, fka, fen, colf, size * track_em, measure=measure)


def shadowed(img, radius=18, alpha=150):
    a = img.split()[3].point(lambda v: min(alpha, v))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(radius)))
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 8))
    out.alpha_composite(img)
    return out


def rounded(img, r):
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, img.width - 1, img.height - 1), r, fill=255)
    out = img.convert("RGBA")
    out.putalpha(m)
    return out


# ================================================================ case cards
MX = 64            # side margin
PHOTO_W = W - 2 * MX


def background():
    bg = Image.new("RGB", (W, H))
    top, bot = (20, 30, 58), (6, 10, 22)
    px = bg.load()
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        for x in range(W):
            px[x, y] = c
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((W - 520, -420, W + 380, 420), fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    red = Image.new("RGB", (W, H), (120, 36, 40))
    bg = Image.composite(red, bg, glow)
    return bg.convert("RGBA")


def layer(size):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def card_layers(c):
    """Pre-render each animated element of a card: list of (name, img, (x, y))."""
    L = []
    y = 118
    # kicker
    img, d = layer((W, 60))
    caps_line(d, MX, 30, c["kicker"][0], 23, MUTED)
    wr = caps_line(d, 0, 30, c["kicker"][1], 23, CORAL, measure=True)
    caps_line(d, W - MX - wr, 30, c["kicker"][1], 23, CORAL)
    L.append(("kicker", img, (0, y - 30)))
    y += 50

    # title: KA serif line + coral line (slanted) + EN italic
    f1 = font(F_KA_SERIF, 98, wght=500)
    f2 = font(F_KA_SERIF, 98, wght=700)
    img, d = layer((W, 150))
    d.text((MX - 4, 120), c["title"][0], font=f1, fill=INK, anchor="ls")
    L.append(("title1", img, (0, y)))
    y += 116
    img, d = layer((W + 200, 150))
    d.text((MX - 2, 120), c["title"][1], font=f2, fill=CORAL, anchor="ls")
    img = img.transform(img.size, Image.AFFINE, (1, 0.16, -20, 0, 1, 0), Image.BICUBIC)
    L.append(("title2", img.crop((0, 0, W, 150)), (0, y)))
    y += 140
    fe = font(F_EN_ITAL, 52, wght=500)
    img, d = layer((W, 80))
    d.text((MX, 56), c["title_en"], font=fe, fill=(196, 202, 218), anchor="ls")
    L.append(("title_en", img, (0, y)))
    y += 86

    # sub line (KA caps / EN caps), arrows in coral
    img, d = layer((W, 84))
    caps_line(d, MX, 20, c["sub"][0], 24, (205, 210, 225))
    caps_line(d, MX, 60, c["sub"][1], 21, MUTED, track_em=0.2)
    L.append(("sub", img, (0, y)))
    y += 100

    # photo
    ph = Image.open(os.path.join(PHOTOS, c["photo"] + ".png")).convert("RGB")
    ph_h = int(PHOTO_W * ph.height / ph.width)
    ph_h = min(ph_h, 560)
    L.append(("photo", ph, (MX, y, PHOTO_W, ph_h, c.get("anchor", 0.5))))
    # tag pill
    img, d = layer((W, 70))
    tw = caps_line(d, 0, 0, c["tag"], 20, WHITE, track_em=0.14, measure=True)
    pw, phh = int(tw + 44), 46
    d.rounded_rectangle((0, 0, pw, phh), 23, fill=CORAL + (235,))
    caps_line(d, 22, phh // 2 + 1, c["tag"], 20, WHITE, track_em=0.14)
    tag = img.crop((0, 0, pw + 1, phh + 1))
    if c["tag_pos"] == "tl":
        tpos = (MX + 22, y + 22)
    else:
        tpos = (MX + 22, y + ph_h - phh - 22)
    L.append(("tag", tag, tpos))
    y += ph_h + 26

    # numbered items
    fn = font(F_EN_ITAL, 50, wght=600)
    fk = font(F_KA_XB, 40)
    n = len(c["items"])
    row = 96 if n >= 4 else 110
    for i, (ka, en, hot) in enumerate(c["items"]):
        img, d = layer((W, row))
        d.text((MX, 44), str(i + 1), font=fn, fill=CORAL, anchor="ls")
        d.text((MX + 56, 40), ka, font=fk, fill=WHITE, anchor="ls")
        caps_line(d, MX + 58, 68, en, 19, CORAL if hot else MUTED, track_em=0.15)
        if i < n - 1:
            d.line((MX, row - 8, W - MX, row - 8), fill=LINE, width=2)
        L.append((f"item{i}", img, (0, y)))
        y += row

    # citation, two lines
    img, d = layer((W, 70))
    fc = font(F_EN_MED, 16)
    cite = c.get("citation", "")
    cut = cite.find("Am J")
    for j, part in enumerate((cite[:cut].strip(), cite[cut:].strip()) if cut > 0 else (cite,)):
        d.text((MX, 20 + 24 * j), part, font=fc, fill=(112, 122, 146), anchor="lm")
    L.append(("cite", img, (0, y + 4)))
    return L


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def render_card(c, dur, out_path, citation):
    """Render one card to an H.264 clip of `dur` seconds."""
    c = dict(c, citation=citation)
    bg = background()
    layers = card_layers(c)
    n = int(round(dur * FPS))
    # when each element starts animating (s)
    start = {"kicker": 0.0, "title1": 0.04, "title2": 0.12, "title_en": 0.2, "sub": 0.26,
             "photo": 0.1, "tag": 0.55, "cite": 0.6}
    item_t0 = 0.7
    items = [nm for nm, *_ in layers if nm.startswith("item")]
    gap = min(0.55, max(0.3, (dur - 2.0) / max(1, len(items))))
    for i, nm in enumerate(items):
        start[nm] = item_t0 + i * gap

    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-colorspace", "bt709", out_path], stdin=subprocess.PIPE)
    for f in range(n):
        t = f / FPS
        fr = bg.copy()
        for nm, img, pos in layers:
            p = ease((t - start[nm]) / 0.42)
            if p <= 0:
                continue
            if nm == "photo":
                x, y, pw, ph_h, anc = pos
                # slow push-in across the whole card + quick settle at the start
                z = 1.0 + 0.06 * (t / dur) + 0.04 * (1 - p)
                src = img
                cw, ch = src.width / z, src.width / z * ph_h / pw
                ch = min(ch, src.height)
                cx = src.width / 2
                cy = ch / 2 + (src.height - ch) * anc
                crop = src.crop((cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))
                tile = rounded(crop.resize((pw, ph_h), Image.LANCZOS), 26)
                if p < 1:
                    a = tile.split()[3].point(lambda v, p=p: int(v * p))
                    tile.putalpha(a)
                fr.alpha_composite(tile, (x, int(y + 24 * (1 - p))))
                continue
            im = img
            if p < 1:
                im = img.copy()
                im.putalpha(img.split()[3].point(lambda v, p=p: int(v * p)))
            dx = int(-36 * (1 - p)) if nm.startswith(("item", "title")) else 0
            dy = int(18 * (1 - p)) if nm in ("kicker", "sub", "tag", "cite") else 0
            fr.alpha_composite(im, (pos[0] + dx, pos[1] + dy))
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    proc.wait()


# ===================================================== talking-head labels
# Same design as the "danger zones" reel so the two episodes match.
DANGER_WORDS = ["სიბრმავ"]


def centered(d, y, text, f, fill, anchor="mm"):
    d.text((W // 2, y), text, font=f, fill=fill, anchor=anchor)


def hook_card(path, ka, en_pre, en_hot):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fk = font(F_KA_BLACK, 64)
    fe = font(F_EN_BLACK, 54)
    pad, gap, lh = 44, 14, 86
    widths = [d.textlength(t, font=fk) for t in ka]
    en_w = d.textlength(en_pre + " ", font=fe) + d.textlength(en_hot, font=fe)
    bw = int(max(widths + [en_w]) + pad * 2)
    bh = pad * 2 + lh * len(ka) + 70 + gap
    x0, y0 = (W - bw) // 2, 180
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 34, fill=CARD)
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + 12), 6, fill=RED)
    y = y0 + pad + lh // 2 + 6
    fa = font(F_EN_BLACK, 60)
    for t in ka:
        xs = W // 2 - (sum(d.textlength(c, font=(fa if c == "→" else fk)) for c in t)) / 2
        for chunk in t.split(" "):
            col = RED if any(chunk.startswith(w) for w in DANGER_WORDS) else WHITE
            for ch in chunk:
                f = fa if ch == "→" else fk
                d.text((xs, y), ch, font=f, fill=RED if ch == "→" else col, anchor="lm")
                xs += d.textlength(ch, font=f)
            xs += d.textlength(" ", font=fk)
        y += lh
    y += gap + 20
    xs = W // 2 - en_w / 2
    d.text((xs, y), en_pre + " ", font=fe, fill=(225, 230, 238), anchor="lm")
    xs += d.textlength(en_pre + " ", font=fe)
    d.text((xs, y), en_hot, font=fe, fill=RED, anchor="lm")
    shadowed(img).save(path)


def zone_label(path, num, ka, en):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fn = font(F_EN_BLACK, 40 if len(str(num)) == 1 else 32)
    fk = font(F_KA_BLACK, 54)
    fe = font(F_EN_SB, 34)
    badge = 84
    tw = max(d.textlength(ka, font=fk), d.textlength(en, font=fe))
    bw, bh = int(badge + 30 + tw + 50), 128
    x0, y0 = (W - bw) // 2, 200
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 30, fill=CARD)
    cx, cy = x0 + 22 + badge // 2, y0 + bh // 2
    d.ellipse((cx - badge // 2, cy - badge // 2, cx + badge // 2, cy + badge // 2), fill=RED)
    d.text((cx, cy + 1), str(num), font=fn, fill=WHITE, anchor="mm")
    tx = x0 + 22 + badge + 26
    d.text((tx, y0 + 50), ka, font=fk, fill=WHITE, anchor="lm")
    d.text((tx, y0 + 100), en, font=fe, fill=(200, 208, 220), anchor="lm")
    shadowed(img).save(path)


def warning_card(path, title_ka, title_en, items, shown):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ft, fte = font(F_KA_BLACK, 46), font(F_EN_BOLD, 28)
    fk, fe = font(F_KA_XB, 38), font(F_EN_SB, 27)
    pad, bw, row = 32, 900, 80
    bh = pad + 58 + 40 + 14 + row * len(items) + pad - 10
    x0, y0 = (W - bw) // 2, 150
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 32, fill=CARD)
    d.rounded_rectangle((x0, y0, x0 + 12, y0 + bh), 6, fill=RED)
    tx = x0 + pad + 14
    d.text((tx, y0 + pad + 24), title_ka, font=ft, fill=RED, anchor="lm")
    d.text((tx, y0 + pad + 72), title_en, font=fte, fill=(200, 208, 220), anchor="lm")
    y = y0 + pad + 58 + 40 + 14 + 30
    for i, (ka, en) in enumerate(items[:shown]):
        d.ellipse((tx, y - 9, tx + 18, y + 9), fill=RED)
        d.text((tx + 36, y), ka, font=fk, fill=WHITE, anchor="lm")
        d.text((tx + 36, y + 34), en, font=fe, fill=(190, 198, 210), anchor="lm")
        y += row
    shadowed(img).save(path)


def end_card(path, handle):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fk, fe, fh = font(F_KA_BLACK, 52), font(F_EN_SB, 34), font(F_EN_BLACK, 66)
    bw, bh = 860, 330
    x0, y0 = (W - bw) // 2, 250
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 36, fill=CARD)
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + 12), 6, fill=RED)
    centered(d, y0 + 82, "შეინახე და გაუზიარე", fk, WHITE)
    centered(d, y0 + 136, "Save & share with someone booking fillers", fe, (200, 208, 220))
    centered(d, y0 + 240, handle, fh, YELLOW)
    shadowed(img).save(path)


def label_png(path, lab, handle):
    k = lab["kind"]
    if k == "hook":
        hook_card(path, lab["ka"], lab["en_pre"], lab["en_hot"])
    elif k == "zone":
        zone_label(path, lab["num"], lab["ka"], lab["en"])
    elif k == "warn":
        warning_card(path, lab["title_ka"], lab["title_en"], lab["items"], lab["shown"])
    elif k == "end":
        end_card(path, handle)


def render_end(frame_png, handle, dur, out_path):
    """End screen: last frame of the talk, softly blurred and dimmed, slow push-in,
    with the series' 'save & share' card popping in."""
    base = Image.open(frame_png).convert("RGB").resize((W, H))
    base = base.filter(ImageFilter.GaussianBlur(10))
    base = Image.blend(base, Image.new("RGB", (W, H), (0, 0, 0)), 0.35)
    card_path = out_path + ".card.png"
    end_card(card_path, handle)
    card = Image.open(card_path)
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-colorspace", "bt709", out_path], stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    for f in range(n):
        t = f / FPS
        z = 1.0 + 0.03 * t / dur
        cw, ch = W / z, H / z
        bg = base.crop(((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2)).resize((W, H), Image.BILINEAR)
        fr = bg.convert("RGBA")
        p = ease((t - 0.1) / 0.35)
        if p > 0:
            s = 0.9 + 0.1 * p
            cimg = card.resize((int(W * s), int(H * s)), Image.BILINEAR)
            cimg.putalpha(cimg.split()[3].point(lambda v, p=p: int(v * p)))
            # end_card draws at y=250..580; centre it on the screen (~y 795)
            fr.alpha_composite(cimg, (int((W - cimg.width) / 2), int(545 + 250 * (1 - s) + 415 * (1 - s))))
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    proc.wait()
