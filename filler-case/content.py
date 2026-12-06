"""Script, card text and timeline for the filler-blindness case reel (standalone video).

Everything you might want to reword lives here. Times are in seconds of the
talking-head recording ("source"), except card durations.

SEGMENTS is the running order. Each entry is either
  ("talk",  key)   you on camera, with KA + EN captions and optional labels
  ("card",  key)   a full-screen case card; your voice keeps playing underneath
"""

HANDLE = "@dr.lukachigo"
CITATION = ("Davidova P, Müller M, Wenner Y, König C, Kenikstul N, Kohnen T. "
            "Am J Ophthalmol Case Rep. 2022;26:101407 · CC BY-NC-ND 4.0")

# ------------------------------------------------------------------ the script
# One line per phrase. "ka" is what you say; "en" is the subtitle under it.
LINES = {
    "hook": [
        ("ფილერმა გლაბელაში შეიძლება სიბრმავე გამოიწვიოს.",
         "Filler in the glabella can cause blindness."),
        ("აი, როგორ ხდება ეს რეალურად.",
         "Here's how it really happens."),
    ],
    "case": [
        ("გერმანია. 43 წლის ქალი, პირველი ფილერი გლაბელაში.",
         "Germany. A 43-year-old woman, her first filler in the glabella."),
        ("სულ 0.7 მილილიტრი, და არა ექიმის მიერ.",
         "Just 0.7 ml, and not done by a doctor."),
        ("ინექციის დროსვე მარცხენა თვალში დაუბნელდა.",
         "During the injection, her left eye went dark."),
    ],
    "hour": [
        ("ინექტორმა ზონა მოზილა და დაელოდა.",
         "The injector massaged the area and waited."),
        ("საავადმყოფოში ის მხოლოდ ერთი საათის შემდეგ მივიდა.",
         "She reached the hospital only an hour later."),
    ],
    "day2": [
        ("ორი დღის შემდეგ: შუბლზე და ცხვირზე წითელი, შეშუპებული, ჩალურჯებული კანი,",
         "Two days later: red, swollen, bruised skin on the forehead and nose,"),
        ("დაწეული ქუთუთო, და თვალი საერთოდ არ მოძრაობს.",
         "a drooping eyelid, and an eye that can't move at all."),
    ],
    "mri": [
        ("ფილერმა დახშო თვალის არტერია, რომელიც კვებავს ბადურას, თვალის კუნთებს და ქუთუთოებს.",
         "The filler blocked the ophthalmic artery, which feeds the retina, the eye muscles and the lids."),
        ("ქუთუთოები ორნახევარ თვეში აღდგა. მხედველობა — არა.",
         "The lids recovered within two and a half months. Her sight did not."),
    ],
    "ask": [
        ("ამიტომ ყოველთვის ჰკითხეთ: ვინ გიკეთებთ ინექციას,",
         "So always ask: who is injecting you,"),
        ("იცის თუ არა ანატომია, და აქვს თუ არა ხელთ ჰიალურონიდაზა.",
         "do they know the anatomy, and do they have hyaluronidase on hand."),
        ("თვალის შემთხვევაში დრო წუთებით ითვლება.",
         "When it's the eye, time is counted in minutes."),
    ],
    "cta": [
        ("შეინახეთ და გაუზიარეთ მას, ვინც ფილერს აპირებს.",
         "Save this and share it with someone planning filler."),
    ],
}

SEGMENTS = [
    ("talk", "hook"),
    ("card", "case"),
    ("talk", "hour"),
    ("card", "day2"),
    ("card", "mri"),
    ("talk", "ask"),
    ("talk", "cta"),
]

# Words drawn in red in the captions (prefix match, lower-case).
DANGER = ["სიბრმავ", "blind", "დაუბნელ", "დახშო", "ნეკროზ"]

# ------------------------------------------------------------ full-screen cards
CARDS = {
    "case": {
        "photo": "eye",
        "kicker": ("ქეისი · CASE REPORT", "გერმანია · GERMANY"),
        "title": ("სისხლძარღვის", "დახშობა"),
        "title_en": "Vascular occlusion",
        "sub": ("გლაბელა → თვალის არტერია", "GLABELLAR HA FILLER → OPHTHALMIC ARTERY"),
        "tag": "მარცხენა თვალი · LEFT EYE, 1 WEEK",
        "tag_pos": "bl",
        "items": [
            ("პირველი ფილერი გლაბელაში", "43-YEAR-OLD WOMAN · 0.7 ML · NON-MEDICAL INJECTOR", False),
            ("სიბრმავე ინექციისთანავე", "LEFT EYE · NO LIGHT PERCEPTION", False),
            ("ქუთუთო დაეშვა, თვალი არ მოძრაობს", "PTOSIS + COMPLETE OPHTHALMOPLEGIA", False),
            ("მხედველობა აღარ დაბრუნდა", "VISION NEVER RETURNED", True),
        ],
    },
    "day2": {
        "photo": "day2",
        "anchor": 0.9,  # keep the closed left eye in frame
        "kicker": ("ქეისი · CASE REPORT", "მე-2 დღე · DAY 2"),
        "title": ("ორი დღის", "შემდეგ"),
        "title_en": "Two days later",
        "sub": ("კანი → ქუთუთო → თვალი", "SKIN → EYELID → EYE"),
        "tag": "მე-2 დღე · DAY 2",
        "tag_pos": "tl",
        "items": [
            ("წითელი, შეშუპებული კანი", "FOREHEAD, NOSE AND UPPER LID", False),
            ("ქუთუთო დაწეულია", "THE LEFT EYE STAYS CLOSED", False),
            ("თვალი არ მოძრაობს", "COMPLETE OPHTHALMOPLEGIA", False),
            ("კანზე ნეკროზი დაიწყო", "EARLY NECROSIS BY DAY 4", True),
        ],
    },
    "mri": {
        "photo": "mri",
        "kicker": ("ქეისი · CASE REPORT", "მე-9 დღე · DAY 9"),
        "title": ("თვალბუდის", "შიგნით"),
        "title_en": "Inside the orbit",
        "sub": ("MRI → ინექციიდან 9 დღე", "MRI → 9 DAYS AFTER INJECTION"),
        "tag": "ისარი · COLLAPSED LEFT EYE",
        "tag_pos": "bl",
        "items": [
            ("თვალის არტერია დაიხშო", "FEEDS THE RETINA, EYE MUSCLES + LIDS", False),
            ("ქუთუთოები 2.5 თვეში აღდგა", "SWELLING, PTOSIS, LAGOPHTHALMOS RESOLVED", False),
            ("მხედველობა არ აღდგა", "NO LIGHT PERCEPTION AT 2.5 MONTHS", True),
        ],
    },
}

# --------------------------------------------- labels over the talking head
# Same look as the "danger zones" reel. "at" = index of the phrase in LINES[key]
# the label appears with; it stays until the end of that talk segment.
LABELS = {
    "hook": [{"kind": "hook", "at": 0,
              "ka": ["რეალური შემთხვევა:", "ფილერი → სიბრმავე"],
              "en_pre": "Real case:", "en_hot": "FILLER → BLINDNESS"}],
    "hour": [{"kind": "zone", "at": 1, "num": "1h",
              "ka": "ერთი საათი დაიკარგა", "en": "One hour lost"}],
    "ask": [{"kind": "warn", "at": 0, "shown": 1, "title_ka": "ჰკითხეთ ექიმს", "title_en": "Ask your injector",
             "items": [("ვინ გიკეთებთ ინექციას?", "Who is injecting you?"),
                       ("იცის სახის ანატომია?", "Do they know the anatomy?"),
                       ("აქვს ჰიალურონიდაზა?", "Is hyaluronidase on hand?")]},
            {"kind": "warn", "at": 1, "shown": 3, "title_ka": "ჰკითხეთ ექიმს", "title_en": "Ask your injector",
             "items": [("ვინ გიკეთებთ ინექციას?", "Who is injecting you?"),
                       ("იცის სახის ანატომია?", "Do they know the anatomy?"),
                       ("აქვს ჰიალურონიდაზა?", "Is hyaluronidase on hand?")]}],
    "cta": [{"kind": "end", "at": 0}],
}
