"""Edit decisions for the fillers reel. All times are SOURCE seconds.

Edit the text here and re-run build.py: captions/overlays are remapped onto the
cut timeline automatically.
"""

# ---------------------------------------------------------------- cuts
# Kept pieces of the source. Pauses >= 0.25 s are removed (leaving ~0.18 s),
# including the mid-sentence hesitations at 54.0-54.9 and 87.5-88.0.
CUTS = [
    (0.0, 6.08), (6.58, 12.38), (12.7, 14.14), (14.58, 16.6), (17.4, 24.96),
    (25.52, 30.68), (31.1, 38.04), (38.4, 39.38), (39.98, 45.42), (45.76, 50.66),
    (51.02, 54.04), (54.94, 57.64), (57.94, 61.44), (61.9, 68.62), (68.96, 71.76),
    (72.64, 75.58), (75.96, 80.44), (80.76, 81.66), (82.0, 87.5), (88.02, 90.84),
    (91.12, 94.68), (95.22, 99.24), (99.54, 101.96), (102.54, 108.56),
    (108.94, 111.54), (111.9, 119.88),
]

# Quiet stretches inside speech (used to time words only over voiced audio).
QUIET = [
    (5.26, 5.62), (5.96, 6.64), (12.26, 12.76), (14.02, 14.64), (16.48, 17.46),
    (24.84, 25.58), (30.56, 31.16), (33.36, 33.76), (37.92, 38.46), (39.26, 40.04),
    (45.3, 45.82), (50.54, 51.08), (53.92, 55.0), (57.52, 58.0), (59.62, 60.02),
    (61.32, 61.96), (65.96, 66.34), (68.5, 69.02), (71.64, 72.7), (75.46, 76.02),
    (80.32, 80.82), (81.54, 82.06), (87.38, 88.08), (90.72, 91.18), (94.56, 95.28),
    (99.12, 99.6), (101.84, 102.6), (104.12, 104.48), (107.6, 107.92),
    (108.44, 109.0), (111.42, 111.96), (113.28, 113.58), (116.22, 116.64),
]

# ---------------------------------------------------------------- spoken text
# (start, end, Georgian as spoken -- with slips corrected, English translation)
# Slips corrected in the captions (audio unchanged):
#   15.1  "მოხდა"  -> "მოხვდა"
#   31.2  "ერთი დაიხრჩო" -> "ერთ-ერთი დაიხშო"
#   49.5  "მოხვედრილმა ფილერმა სულ მცირე რაოდენობამ" -> "მოხვედრილი ფილერის სულ მცირე რაოდენობამაც კი"
PHRASES = [
    (0.00, 2.85, "ფილერის ინექცია შეიძლება სიბრმავით დასრულდეს.",
     "A filler injection can end in blindness."),
    (2.85, 5.26, "ცხვირი, გლაბელა და ცხვირ-ტუჩის ნაოჭი.",
     "The nose, the glabella and the nasolabial fold."),
    (5.62, 5.98, "რატომ?", "Why?"),
    (6.64, 14.02, "სახეზე სისხლძარღვების მდიდარი ქსელია და ზოგიერთი მათგანი პირდაპირ უკავშირდება თვალის მკვებავ არტერიას.",
     "The face has a rich network of vessels, and some connect directly to the artery that feeds the eye."),
    (14.64, 16.48, "თუ ფილერი მოხვდა სისხლძარღვში",
     "If filler gets into a vessel"),
    (17.46, 20.28, "ან მას დააწვა, სისხლის მომარაგება წყდება,",
     "or presses on it, the blood supply is cut off,"),
    (20.28, 24.84, "და ამის შემდეგ შეიძლება იყოს ქსოვილის კვდომა, ანუ ნეკროზი, ან უეცარი სიბრმავე.",
     "which can cause tissue death, necrosis, or sudden blindness."),
    (25.58, 30.56, "ცხვირი, მაგალითად, პატარა არტერიებით იკვებება და სარეზერვო მომარაგება არ გააჩნია.",
     "The nose is fed by small arteries with no backup supply."),
    (31.16, 33.36, "თუ ერთ-ერთი დაიხშო, მაგ შემთხვევაში",
     "If one of them gets blocked,"),
    (33.76, 37.92, "ცხვირის წვერის ან ფრთის მომარაგება შეიძლება დაირღვეს, შეიზღუდოს",
     "the supply to the tip or side of the nose can be cut off"),
    (38.46, 39.26, "და დაიწყოს ნეკროზი.",
     "and necrosis begins."),
    (40.04, 45.30, "გლაბელა ეს ის ზონაა, რომელიც ფილერით გამოწვეულ სიბრმავეს ყველაზე ხშირად უკავშირდება.",
     "The glabella is the zone most often linked to blindness from filler."),
    (45.82, 50.54, "მისი არტერიები პირდაპირ თვალის მთავარ არტერიამდე მიდის, და არასწორ ადგილას მოხვედრილი",
     "Its arteries run straight to the eye's main artery, and even a tiny amount"),
    (51.08, 55.80, "ფილერის სულ მცირე რაოდენობამაც კი შეიძლება გამოიწვიოს ძალიან ცუდი შედეგი.",
     "of misplaced filler can cause a very bad outcome."),
    (55.95, 57.52, "ცხვირ-ტუჩის ნაოჭი.", "The nasolabial fold."),
    (58.00, 61.32, "პაციენტები ამ ზონაზე ხშირად თხოვენ ფილერს,",
     "Patients often ask for filler here,"),
    (61.96, 65.96, "მაგრამ უნდა გავითვალისწინოთ, რომ ანატომიურად აქ გადის სახის არტერია,",
     "but the facial artery runs right through this area,"),
    (66.34, 68.50, "და გართულების რისკი ძალიან მაღალია.",
     "so the risk of complications is very high."),
    (69.02, 71.64, "ინექციის დროს ყურადღება უნდა მიაქციოთ მთავარ",
     "During an injection, watch for the main"),
    (72.70, 75.46, "ნიშნებს: ეს არის კანის გათეთრება ან ფერის ცვლილება,",
     "warning signs: skin turning white or changing colour,"),
    (76.02, 80.32, "ტკივილი, რომელიც მოსალოდნელზე უფრო ძლიერია, მხედველობის დაბინდვა.",
     "pain worse than expected, blurred vision."),
    (80.82, 87.38, "და ამ შემთხვევაში, თუ ეს ნიშნები გაქვთ, ეს უკვე გადაუდებელი მდგომარეობაა და აუცილებლად მიმართეთ ექიმს.",
     "If you have these signs, it's an emergency: see a doctor immediately."),
    (88.08, 90.72, "თუ ჰიალურონის მჟავის პროდუქტია გამოყენებული,",
     "If hyaluronic acid filler was used,"),
    (91.18, 94.56, "ექიმს შეუძლია მისი დაშლა ჰიალურონიდაზას საშუალებით.",
     "a doctor can dissolve it with hyaluronidase."),
    (95.28, 101.84, "თვალს შედარებით ნაკლები დრო აქვს, კანისთვის კი ეს რამდენიმე საათი შეიძლება იყოს.",
     "The eye has far less time. For the skin, it can be a few hours."),
    (102.60, 108.44, "და თუ ფილერი დროულად არ დაიშალა, შეიძლება მივიღოთ შეუქცევადი შედეგი.",
     "If the filler isn't dissolved in time, the damage can be irreversible."),
    (109.00, 111.42, "ნებისმიერი ინექციის დროს ჰკითხეთ ექიმს,",
     "Before any injection, ask your doctor"),
    (111.96, 116.22, "რა პრეპარატს იყენებს, შესაძლებელია თუ არა მისი მარტივად დაშლა",
     "what product they use, whether it can be easily dissolved,"),
    (116.64, 118.98, "და გართულების შემთხვევაში როგორ იმოქმედებს.",
     "and what they will do if there is a complication."),
]

# Word stems shown in red wherever they appear in captions.
DANGER = ["სიბრმავ", "ნეკროზ", "კვდომა", "გადაუდებელ", "შეუქცევად"]
HIGHLIGHT = []  # reserved

# ---------------------------------------------------------------- overlays
WARN_TITLE = ("საგანგაშო ნიშნები", "Warning signs")
WARN_ITEMS = [
    ("კანის გათეთრება ან ფერის ცვლილება", "Skin turning white or changing colour"),
    ("მოსალოდნელზე ძლიერი ტკივილი", "Pain worse than expected"),
    ("მხედველობის დაბინდვა", "Blurred vision"),
]

OVERLAYS = [
    dict(kind="hook", start=0.0, end=5.26,
         ka=["ფილერი აქ შეიძლება", "სიბრმავით დასრულდეს"],
         en_pre="Filler here can cause", en_hot="BLINDNESS"),
    dict(kind="zone", start=25.58, end=39.26, num=1, ka="ცხვირი", en="Nose"),
    dict(kind="zone", start=40.04, end=55.80, num=2, ka="გლაბელა",
         en="Glabella · between the brows"),
    dict(kind="zone", start=55.95, end=68.50, num=3, ka="ცხვირ-ტუჩის ნაოჭი",
         en="Nasolabial fold · smile lines"),
    # warning list builds up item by item (no fade between steps)
    dict(kind="warn", start=73.45, end=76.02, shown=1, fade="in",
         title_ka=WARN_TITLE[0], title_en=WARN_TITLE[1], items=WARN_ITEMS),
    dict(kind="warn", start=76.02, end=78.60, shown=2, fade=False,
         title_ka=WARN_TITLE[0], title_en=WARN_TITLE[1], items=WARN_ITEMS),
    dict(kind="warn", start=78.60, end=87.38, shown=3, fade="out",
         title_ka=WARN_TITLE[0], title_en=WARN_TITLE[1], items=WARN_ITEMS),
    dict(kind="end", start=116.64, end=None, handle="@dr.lukachigo"),
]


# ---------------------------------------------------------------- derived
def _voiced_span(s, e):
    """Voiced sub-intervals of [s, e] (QUIET removed)."""
    spans, cur = [], s
    for qs, qe in QUIET:
        if qe <= cur or qs >= e:
            continue
        if qs > cur:
            spans.append((cur, qs))
        cur = max(cur, qe)
    if cur < e:
        spans.append((cur, e))
    return spans


def _time_at(spans, frac):
    total = sum(b - a for a, b in spans)
    t = frac * total
    for a, b in spans:
        if t <= b - a:
            return a + t
        t -= b - a
    return spans[-1][1]


def _chunks(words, max_chars=19, max_words=3):
    out, cur = [], []
    for w in words:
        if cur and (len(" ".join(cur + [w])) > max_chars or len(cur) >= max_words):
            out.append(cur)
            cur = []
        cur.append(w)
        if w[-1] in ",.?!:" and len(cur) >= 1:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    # merge a dangling single short word into the previous chunk
    merged = []
    for c in out:
        if merged and len(c) == 1 and len(c[0]) <= 3 and c[0][-1] not in ",.?!:":
            merged[-1] = merged[-1] + c
        else:
            merged.append(c)
    return merged


def _build_captions():
    caps, en = [], []
    for s, e, ka, eng in PHRASES:
        spans = _voiced_span(s, e)
        words = ka.split()
        weights = [len(w) + 2 for w in words]
        tot = sum(weights)
        starts, acc = [], 0
        for wt in weights:
            starts.append(_time_at(spans, acc / tot))
            acc += wt
        i = 0
        for c in _chunks(words):
            ws = [(w, starts[i + k]) for k, w in enumerate(c)]
            i += len(c)
            end = starts[i] if i < len(words) else e + 0.12
            caps.append({"words": ws, "end": end})
        en.append([s, e + 0.12, eng])
    # never let a caption overlap the next one
    for i in range(len(caps) - 1):
        caps[i]["end"] = min(caps[i]["end"], caps[i + 1]["words"][0][1])
    for i in range(len(en) - 1):
        en[i][1] = min(en[i][1], en[i + 1][0])
    return caps, [tuple(x) for x in en]


CAPTIONS, EN_LINES = _build_captions()
