"""Shot list, text, subtitles and blur for the Cadaver Course reel (v2: cut to the voiceover).

Voiceover timing: the mastered voice starts at VO_OFFSET in the video; subtitle chunk times come
from subs.json (voiceover time, made by align.py from vo_script.py).
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VO_OFFSET = 0.30
TOTAL = 53.5

# (clip, source start, duration, punch-in). Comments: what is being said at that moment.
SHOTS = [
    # ---- A "Cadaver courses give huge experience and knowledge to every student..."
    ("IMG_8039", 0.40, 1.00, False),     # face high in frame, title sits low
    ("IMG_7847", 0.30, 0.80, False),
    ("IMG_8040", 6.40, 0.70, False),
    ("IMG_8041", 1.00, 1.50, True),
    ("IMG_7833", 3.00, 1.00, False),     # "...every student,"
    ("IMG_8005", 3.00, 1.10, False),     # "resident"
    ("IMG_7832", 6.00, 1.80, False),     # "and early-career doctors"
    # ---- B "The knowledge and experience gained here help us with real patients..."
    ("IMG_7849", 0.50, 1.60, False),
    ("IMG_8048", 4.30, 1.20, False),
    ("IMG_8039", 8.50, 1.40, False),
    ("IMG_8048", 5.30, 1.00, False),
    ("IMG_7847", 2.00, 1.50, True),
    # ---- C "That's why, at Total Charm School, we held two cadaver courses..."
    ("IMG_7831", 0.40, 1.65, False),     # banner: Cadaver class at Total Charm School
    ("IMG_7833", 14.00, 1.90, False),    # + "organised by" logo
    ("IMG_7826", 5.50, 1.70, False),     # "we held two cadaver courses"
    ("IMG_7828", 5.00, 1.60, False),     # "in surgery and dentistry"
    ("IMG_7832", 10.00, 1.00, False),
    ("IMG_7995", 1.50, 1.20, False),
    # ---- D "During the course we covered anatomical structures... then cadaver material"
    ("IMG_7996", 2.00, 1.30, False),     # 01 THEORY
    ("IMG_8003", 0.30, 1.30, False),
    ("IMG_7831", 6.60, 1.75, True),      # "anatomical structures" - pointing at the skull
    ("IMG_7997", 8.30, 1.40, False),     # "various surgical"
    ("IMG_8001", 13.40, 1.90, True),     # "and non-surgical approaches"
    ("IMG_8004", 7.40, 1.10, False),     # "and then this knowledge"
    ("IMG_8040", 0.30, 1.60, False),     # 02 PRACTICE - "in the practical part"
    ("IMG_7846", 1.45, 1.75, False),     # "on cadaver material" - tissue blurred
    # ---- E "For me, as a doctor... special to see colleagues take their first steps"
    ("IMG_8039", 1.00, 2.00, True),      # instructor name
    ("IMG_8041", 3.00, 1.40, False),
    ("IMG_8048", 17.00, 1.20, False),
    ("IMG_7847", 3.80, 1.20, False),
    ("IMG_7849", 9.30, 1.40, False),     # "to see how colleagues..."
    ("IMG_8040", 7.40, 1.00, False),
    ("IMG_8048", 13.00, 0.90, False),
    ("IMG_8048", 21.00, 1.00, False),
    # ---- F "Through courses like these the right habits and safe approaches are formed"
    ("IMG_8048", 9.00, 1.20, False),
    ("IMG_8040", 4.50, 1.30, False),
    ("IMG_8048", 7.30, 1.55, False),
    # ---- OUTRO
    ("PHOTO", 0.0, None, False),         # fills to TOTAL
]

# Tissue becomes visible on the table in IMG_7846 from ~2.1 s, low in the frame,
# drifting right -> centre. Generous feathered box, held a little before/after.
BLUR = {
    "IMG_7846": [
        (1.90, 3.30, 560, 460, [(2.0, 1000, 1590), (2.4, 900, 1590), (2.6, 740, 1550),
                                (2.8, 790, 1530), (3.2, 790, 1550)]),
    ],
}


def setup(b):
    total = sum(s[2] for s in SHOTS if s[2])
    shots = [(c, ss, d if d else round(TOTAL - total, 3), p) for c, ss, d, p in SHOTS]
    b.SHOTS[:] = shots
    b.BLUR.update(BLUR)
    b.TOTAL = TOTAL
    starts, t = [], 0.0
    for s in shots:
        starts.append(round(t, 3))
        t += s[2]

    def at(i):
        return starts[i]

    O, F = b.OVERLAYS, b.FLASHES
    subs = json.load(open(os.path.join(HERE, "subs.json")))

    title_end = round(subs[3][0] + VO_OFFSET, 3)  # title holds until "...every student"
    O.append((b.title_hook(), at(1), title_end - 0.03, False))
    F.append(at(1))
    F.append(at(4))

    # subtitles (skipped while the title - which says the same thing - is up)
    for k, (s, e, ka, en) in enumerate(subs):
        s, e = s + VO_OFFSET, e + VO_OFFSET
        if s < title_end - 0.05:
            continue
        O.append((b.subtitle(ka, en, f"sub{k:02d}"), s, e - 0.02, False))

    O.append((b.school_tag(), at(13), at(14) - 0.03, False))
    F.append(at(12))
    O.append((b.chapter("01", "THEORY", "თეორია", "ch1"), at(18), at(19) + 0.6, True))
    F.append(at(18))
    O.append((b.chapter("02", "PRACTICE", "პრაქტიკა", "ch2"), at(24), at(25) - 0.03, True))
    F.append(at(24))
    O.append((b.label("INSTRUCTOR", 268, "l_instr"), at(26), at(27) + 0.8, True))
    for k, p in enumerate(b.tape([("en_s", "DR. LUKA CHIGOGIDZE"), ("ka", "ექიმი ლუკა ჩიგოგიძე")],
                                 312, "t_instr")):
        O.append((p, at(26) + 0.1 * (k + 1), at(27) + 0.8, True))
    # outro
    F.append(at(37))
    O.append((b.end_text(), at(37) + 0.25, TOTAL, True))
    return VO_OFFSET
