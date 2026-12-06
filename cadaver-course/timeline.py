"""Shot list, text and blur for the Cadaver Course reel (draft v1, 45 s, cut for voiceover)."""

# (clip, source start, duration, punch-in)
SHOTS = [
    # ---- HOOK: fast lab flashes, then the title
    ("IMG_7847", 0.30, 0.67, False),
    ("IMG_8039", 0.40, 0.63, False),
    ("IMG_8040", 6.40, 0.70, False),
    ("IMG_7846", 0.20, 1.30, False),     # title in
    ("IMG_8041", 1.00, 1.60, True),
    # ---- organised by
    ("IMG_7833", 3.00, 2.10, False),
    # ---- 01 THEORY
    ("IMG_7832", 1.50, 1.50, False),
    ("IMG_7826", 5.50, 1.40, False),
    ("IMG_7831", 6.60, 1.60, True),      # pointing at the skull
    ("IMG_7833", 9.50, 1.00, False),
    ("IMG_7997", 8.30, 1.30, False),
    ("IMG_7996", 2.00, 1.00, False),
    ("IMG_8005", 3.00, 1.10, False),
    ("IMG_8001", 13.40, 1.30, True),
    ("IMG_8004", 7.40, 1.00, False),
    ("IMG_7995", 7.20, 1.20, False),
    ("IMG_8003", 0.30, 1.00, False),
    # ---- 02 PRACTICE
    ("IMG_7849", 0.50, 1.50, False),
    ("IMG_8039", 1.00, 1.50, True),      # instructor
    ("IMG_7847", 2.00, 1.20, False),
    ("IMG_8048", 4.30, 1.20, False),
    ("IMG_8048", 5.30, 1.00, False),
    ("IMG_8040", 0.30, 1.30, False),
    ("IMG_7846", 1.45, 1.70, False),     # dissection table - tissue blurred
    ("IMG_8040", 7.40, 1.00, False),
    ("IMG_7849", 9.30, 1.10, False),
    ("IMG_8048", 17.00, 1.20, False),
    ("IMG_8048", 13.00, 1.00, False),
    ("IMG_8041", 3.00, 1.30, True),
    ("IMG_8048", 21.00, 1.00, False),
    ("IMG_8039", 8.50, 1.10, False),
    ("IMG_8048", 9.00, 0.90, False),
    # ---- OUTRO
    ("PHOTO", 0.0, None, False),         # fills to 45.0 s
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
    shots = [(c, ss, d if d else round(45.0 - total, 3), p) for c, ss, d, p in SHOTS]
    b.SHOTS[:] = shots
    b.BLUR.update(BLUR)

    starts, t = [], 0.0
    for s in shots:
        starts.append(round(t, 3))
        t += s[2]

    def at(i):
        return starts[i]

    O, F = b.OVERLAYS, b.FLASHES
    # hook title
    O.append((b.title_hook(), at(3), at(5) - 0.03, False))
    F.append(at(3))
    # organised by
    O.append((b.school_tag(), at(5), at(6) - 0.03, False))
    F.append(at(5))
    # chapter 01
    O.append((b.chapter("01", "THEORY", "თეორია", "ch1"), at(6), at(7) - 0.03, False))
    F.append(at(6))
    for k, p in enumerate(b.tape([("en", "FACIAL ANATOMY"), ("ka", "სახის ანატომია")],
                                 1180, "t_anat")):
        O.append((p, at(8) + 0.1 * k, at(10) - 0.03, True))
    for k, p in enumerate(b.tape([("en_s", "EVERY LAYER."), ("en_s", "EVERY STRUCTURE."),
                                  ("ka", "ყველა შრე. ყველა სტრუქტურა.")], 1120, "t_layer")):
        O.append((p, at(11) + 0.1 * k, at(14) - 0.03, True))
    # chapter 02
    O.append((b.chapter("02", "PRACTICE", "პრაქტიკა", "ch2"), at(17), at(18) - 0.03, False))
    F.append(at(17))
    O.append((b.label("INSTRUCTOR", 1110, "l_instr"), at(18), at(19) - 0.03, True))
    for k, p in enumerate(b.tape([("en_s", "DR. LUKA CHIGOGIDZE"), ("ka", "ექიმი ლუკა ჩიგოგიძე")],
                                 1160, "t_instr")):
        O.append((p, at(18) + 0.1 * (k + 1), at(19) + 1.2, True))
    # IMG_8048 already carries its own lower caption, so no text on those shots
    for k, p in enumerate(b.tape([("en_s", "ON REAL ANATOMY"), ("ka", "რეალურ ანატომიაზე")],
                                 1160, "t_real")):
        O.append((p, at(22) + 0.1 * k, at(24) - 0.03, True))
    for k, p in enumerate(b.tape([("en_s", "HANDS-ON."), ("en_s", "STEP BY STEP."),
                                  ("ka", "პრაქტიკა ნაბიჯ-ნაბიჯ")], 1120, "t_hands")):
        O.append((p, at(28) + 0.1 * k, at(29) - 0.03, True))
    # outro
    F.append(at(32))
    O.append((b.end_text(), at(32) + 0.25, 45.0, True))
