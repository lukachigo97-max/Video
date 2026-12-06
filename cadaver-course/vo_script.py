"""Voiceover script (Georgian, as recorded) split into subtitle chunks, with English.

PHRASES: one entry per pause-delimited phrase; the subtitle chunks spoken inside it as
(Georgian, English). The (start, end) written with each phrase is for take 1; TAKES holds the
phrase times and measured chunk-start anchors (seconds in that recording) for every take.
"""

PHRASES = [
    ((0.70, 7.46), [
        ("კადავერ კურსები", "Cadaver courses"),
        ("ძალიან დიდი გამოცდილების", "give huge experience"),
        ("და ცოდნის მომცემია", "and knowledge"),
        ("ყველა სტუდენტისთვის,", "to every student,"),
        ("რეზიდენტისთვის", "resident"),
        ("და დამწყები ექიმებისთვის", "and early-career doctor"),
    ]),
    ((7.87, 14.16), [
        ("აქ მიღებული ცოდნა და გამოცდილება", "The knowledge and experience gained here"),
        ("გვეხმარება რეალურ პაციენტებთან", "help us with real patients"),
        ("უფრო თავისუფლად", "to work more freely"),
        ("და თავდაჯერებულად ვიმუშაოთ", "and confidently"),
    ]),
    ((14.32, 23.23), [
        ("ზუსტად ამ მიზეზის გამო", "That is exactly why"),
        ("ტოტალ შარმ სქულის ფარგლებში", "at Total Charm School"),
        ("ჩავატარეთ ორი კადავერ კურსი", "we held two cadaver courses"),
        ("ქირურგიით და სტომატოლოგიით", "in surgery and dentistry"),
        ("დაინტერესებული მონაწილეებისთვის", "for interested participants"),
    ]),
    ((24.24, 34.86), [
        ("კურსის ფარგლებში განვიხილეთ", "During the course we covered"),
        ("ანატომიური სტრუქტურები,", "anatomical structures,"),
        ("სხვადასხვა ქირურგიული", "various surgical"),
        ("და არაქირურგიული მიდგომები,", "and non-surgical approaches,"),
        ("ხოლო შემდეგ ეს ცოდნა", "and then this knowledge"),
        ("პრაქტიკულ ნაწილში გავიარეთ", "we put into practice"),
        ("კადავერ მასალაზე", "on cadaver material"),
    ]),
    ((35.52, 36.26), [
        ("ჩემთვის,", "For me,"),
    ]),
    ((36.59, 45.20), [
        ("როგორც სამედიცინო სფეროში", "as a doctor"),
        ("მომუშავე ექიმისთვის,", "working in medicine,"),
        ("ყოველთვის განსაკუთრებულია", "it is always special"),
        ("იმის დანახვა თუ როგორ", "to see how"),
        ("დგამენ კოლეგები", "colleagues take"),
        ("პირველ, გააზრებულ ნაბიჯებს.", "their first, thoughtful steps."),
    ]),
    ((45.61, 49.51), [
        ("სწორედ ასეთი კურსებით", "It is through courses like these"),
        ("ყალიბდება სწორი ჩვევები", "that the right habits"),
        ("და უსაფრთხო მიდგომები", "and safe approaches are formed"),
    ]),
]


TAKES = {
    # first recording (50.1 s), used for v2
    "take1": {
        "phrases": [p[0] for p in PHRASES],
        "anchors": {
            "ქირურგიით და სტომატოლოგიით": 19.75,
            "სხვადასხვა ქირურგიული": 27.47,
            "ყოველთვის განსაკუთრებულია": 39.63,
        },
    },
    # second recording (45.5 s), used from v3 on; pauses and anchors measured from the audio
    # energy and a chunked speech-recognition pass
    "take2": {
        "phrases": [(1.22, 7.67), (8.12, 14.06), (14.44, 22.65), (23.01, 32.52),
                    (32.55, 33.04), (33.04, 40.88), (41.14, 45.47)],
        "anchors": {
            "ყველა სტუდენტისთვის,": 4.69,
            "ქირურგიით და სტომატოლოგიით": 19.30,
            "დაინტერესებული მონაწილეებისთვის": 20.58,
            "სხვადასხვა ქირურგიული": 25.58,
            "კადავერ მასალაზე": 31.50,
            "მომუშავე ექიმისთვის,": 34.70,
            "ყოველთვის განსაკუთრებულია": 35.95,
            "დგამენ კოლეგები": 38.51,
        },
    },
}
