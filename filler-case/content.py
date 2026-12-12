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
# The doctor's own text (2026-12-10), one line per phrase. "ka" is what you say;
# "en" is the subtitle under it. Captions show only on the talk segments.
LINES = {
    "hook": [
        ("სიბრმავე, რომელიც გლაბელას ზონაში ფილერის ინექციის შემდეგ განვითარდა.",
         "Blindness that developed after a filler injection in the glabella."),
        ("ეს ვიდეო არის უკვე განხილული თემის გაგრძელება, სადაც ერთ-ერთ გართულებულ ქეისს განვიხილავთ.",
         "This video continues a topic we've already covered, with one complicated case."),
    ],
    "case": [
        ("0.7 მლ ფილერის შეყვანის შემდეგ პაციენტს მალევე დაეწყო ცვლილებები "
         "მარცხენა თვალის მხედველობაზე და ფუნქციაზე.",
         "Soon after 0.7 ml of filler, the patient's left-eye vision and function began to change."),
    ],
    "day2": [
        ("მსგავსი ნიშნების გამოჩენისთანავე დერმატოლოგმა დაიწყო ჰიალურონიდაზას გამოყენება, "
         "ხოლო ოფთალმოლოგის მიერ დაინიშნა სტეროიდებით მკურნალობა.",
         "As soon as these signs appeared, a dermatologist started hyaluronidase "
         "and an ophthalmologist prescribed steroids."),
    ],
    "mri": [
        ("2.5 თვის შემდეგ პაციენტს მაინც აღენიშნება ცვლილებები მხედველობაზე, რაც გამოიხატება სიბრმავით.",
         "Two and a half months later, her vision is still affected: she is blind in that eye."),
    ],
    "lesson": [
        ("მსგავს სახიფათო ზონებში ფილერის ინექციების გართულებაზე უკვე ბევრი ექიმი საუბრობს, "
         "რომელიც განსაკუთრებულად რთულად შეიძლება დასრულდეს.",
         "Many doctors already talk about complications of filler injections in danger zones like this, "
         "which can end very badly."),
        ("არ აქვს მნიშვნელობა, კანულას გამოიყენებთ თუ ნემსს, "
         "მსგავსი გართულებების შანსი ყოველთვის არსებობს.",
         "Cannula or needle, the risk of such complications is always there."),
        ("ამიტომაც უმნიშვნელოვანესია, დროულად მოხდეს პირველადი დახმარების გაწევა "
         "და სწორი პროტოკოლით მკურნალობა.",
         "That's why early first aid and treatment with the right protocol matter most."),
    ],
}

SEGMENTS = [
    ("talk", "hook"),
    ("card", "case"),
    ("card", "day2"),
    ("card", "mri"),
    ("talk", "lesson"),
]

# Words drawn in red in the captions (prefix match, lower-case).
DANGER = ["სიბრმავ", "blind", "გართულებ", "complication"]

# ------------------------------------------------------------ full-screen cards
CARDS = {
    "case": {
        "photo": "eye",
        "kicker": ("ქეისი · CASE REPORT", "გერმანია · GERMANY"),
        "title": ("სისხლძარღვის", "დახშობა"),
        "title_en": "Vascular occlusion",
        "sub": ("გლაბელა → თვალის არტერია", "GLABELLAR HA FILLER → OPHTHALMIC ARTERY"),
        "tag": "მარცხენა თვალი · LEFT EYE",
        "tag_pos": "bl",
        "items": [
            ("0.7 მლ ფილერი გლაბელაში", "43-YEAR-OLD WOMAN · FIRST HA FILLER", False),
            ("ცვლილებები მხედველობაზე", "STARTED SOON AFTER THE INJECTION", False),
            ("მარცხენა თვალის ფუნქცია დაირღვა", "DROOPING LID · THE EYE COULD NOT MOVE", False),
            ("სიბრმავე მარცხენა თვალში", "NO LIGHT PERCEPTION", True),
        ],
    },
    "day2": {
        "photo": "day2",
        "anchor": 0.9,  # keep the closed left eye in frame
        "kicker": ("ქეისი · CASE REPORT", "მე-2 დღე · DAY 2"),
        "title": ("დროული", "მკურნალობა"),
        "title_en": "Immediate treatment",
        "sub": ("ჰიალურონიდაზა → სტეროიდები", "HYALURONIDASE → STEROIDS"),
        "tag": "მე-2 დღე · DAY 2",
        "tag_pos": "tl",
        "items": [
            ("ჰიალურონიდაზა", "STARTED BY THE DERMATOLOGIST", False),
            ("სტეროიდებით მკურნალობა", "PRESCRIBED BY THE OPHTHALMOLOGIST", False),
            ("შეშუპება, დაწეული ქუთუთო", "FOREHEAD, NOSE + LEFT UPPER LID", False),
            ("თვალი ისევ არ მოძრაობს", "COMPLETE OPHTHALMOPLEGIA", True),
        ],
    },
    "mri": {
        "photo": "mri",
        "kicker": ("ქეისი · CASE REPORT", "2.5 თვე · 2.5 MONTHS"),
        "title": ("2.5 თვის", "შემდეგ"),
        "title_en": "Two and a half months later",
        "sub": ("MRI → ინექციიდან 9 დღე", "MRI → 9 DAYS AFTER INJECTION"),
        "tag": "ისარი · COLLAPSED LEFT EYE",
        "tag_pos": "bl",
        "items": [
            ("თვალის არტერია დაიხშო", "FEEDS THE RETINA, EYE MUSCLES + LIDS", False),
            ("ქუთუთოს ფუნქცია აღდგა", "SWELLING, PTOSIS + LAGOPHTHALMOS RESOLVED", False),
            ("სიბრმავე დარჩა", "LEFT EYE: NO LIGHT PERCEPTION", True),
        ],
    },
}

# --------------------------------------------- labels over the talking head
# Same look as the "danger zones" reel. "at" = index of the phrase in LINES[key]
# the label appears with; it stays until the next label or the segment's end.
LABELS = {
    "hook": [{"kind": "hook", "at": 0,
              "ka": ["სისხლძარღვის დახშობის", "სწრაფი პროგრესირება"],
              "en_pre": "Case report:", "en_hot": "GERMANY"}],
    "lesson": [
        {"kind": "zone", "at": 0, "num": "!", "ka": "სახიფათო ზონები", "en": "Danger zones"},
        {"kind": "zone", "at": 1, "num": "?", "ka": "კანულა თუ ნემსი?", "en": "Cannula or needle?"},
        {"kind": "warn", "at": 2, "shown": 3, "title_ka": "მთავარია", "title_en": "What matters most",
         "items": [("დროული დიაგნოზი", "Early diagnosis"),
                   ("პირველადი დახმარება", "Immediate first aid"),
                   ("სწორი პროტოკოლი", "The right treatment protocol")]},
    ],
}

# ------------------------------------------------------------ end screen
# Not spoken: after the last line, the last frame freezes (blurred, dimmed) and
# the series' "save & share" card pops in. Set to None to leave it out.
END = {"dur": 2.6}
