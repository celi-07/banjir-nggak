"""Numbers that describe one resident report, for the false-report model. Standard library only.

No names or raw words are kept as features. Words are only counted against short lists,
so nothing personal can end up in the published model.
"""

import collections
import datetime as dt
import math
import re

WIB = dt.timezone(dt.timedelta(hours=7))
FLOOD = re.compile(
    r"banjir|bnajir|genang|rendam|surut|luap|limpas|\bair\b|\bkali\b|sungai|hujan|got\b|drainase|pompa|tanggul|flood|water",
    re.I,
)
DRILL = re.compile(
    r"\btes|\btest|testing|\buji\b|simulasi|stimulasi|aimulasi|latih|tr[ae]i?ner|training|\bh[kb][bkn]p?|\bhkb|\bduta|dkrb|112|challen|challan"
    r"|gotongroyong|jojo|sar ?jepara|\bsmpn?\b|\bsman?\b|\bsmkn?\b|placeholder",
    re.I,
)
DEPTH = re.compile(
    r"\d+\s*(cm|m\b|meter|centi)|lutut|sedengkul|dengkul|betis|pinggang|paha|\bdada|"
    r"mata ?kaki|semata|trotoar|setinggi|sedalam|ketinggian",
    re.I,
)
PLACE = re.compile(
    r"\bjl|\bjln|jalan|\brt\b|\brw\b|\bgg\b|gang|komp|perum|kel\b|kelurahan|kec\b|kecamatan|depan|belakang|sebelah|kolong|\btol\b|pasar|rumah",
    re.I,
)
MADE_UP = re.compile(
    r"contoh|sample|\bfilm|beneran|tidak real|robot|capres|akan datang|"
    r"bencana alam yang|sering kali|ketampanan|jenggot|\bsalad",
    re.I,
)
ELSEWHERE = re.compile(
    r"\bdesa|\bds\b|\bdusun|\bkab\b|kabup|semarang|surabaya|sidoarjo|sumatera|jawa t|"
    r"kalimantan|gunungsitoli|makassar|samarinda|samrinda|cianjur|brebes"
    r"|\bpati\b|lombok|jepara|morowali|bireuen|seminyak|\bbali\b|bandung|malang",
    re.I,
)
OFFICE = re.compile(r"bpbd|\bdamkar|pemadam", re.I)
WORD = re.compile(r"[^\W\d_]{2,}")

NAMES = [
    "flood words",
    "drill words",
    "depth words",
    "place words",
    "words",
    "share of usual words",
    "no text",
    "code-like text",
    "same text elsewhere",
    "drill share that day",
    "reports that day",
    "close reports that day",
    "rain",
    "photo",
    "depth over 80 cm",
    "known place name",
    "place outside Jakarta",
    "says it is made up",
    "only names an office",
]


def plain(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def usual_words(texts, least=8):
    """Words that at least a few different Qlue or Detik reports use. Drill names are not among
    them.
    """
    counts = collections.Counter(w for t in texts for w in set(WORD.findall(plain(t))))
    return sorted(w for w, n in counts.items() if n >= least)


def known(names):
    return re.compile(
        r"\b(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")\b"
    )


def regency_names(regencies):
    """Regency, city and province names, for reports outside Jakarta."""
    names = {re.sub(r"^(kota|kabupaten) ", "", plain(r["name"])) for r in regencies} | {
        plain(r["province"]) for r in regencies
    }
    return known(n for n in names if len(n) > 3)


def place_names(areas):
    """Kelurahan, district and city names, plus well-known parts of the city that are not
    kelurahan.
    """
    names = {plain(a[k]) for a in areas for k in ("name", "district", "city")}
    names |= {
        "jakarta",
        "jaksel",
        "jakbar",
        "jakut",
        "jaktim",
        "jakpus",
        "kemang",
        "kelapa gading",
        "mampang",
        "tb simatupang",
        "sudirman",
        "kuningan",
        "blok m",
        "ciledug raya",
        "daan mogot",
        "seskoal",
        "fatmawati",
        "kampung pulo",
        "kapuk",
        "pesing",
        "green garden",
        "greenville",
        "cawang",
        "tendean",
    }
    return known(names)


def describe(reports, usual, places, jakarta=True):
    """Returns one list of numbers for each report.

    reports: dicts with text, when (WIB), lat, lon, photo, depth and wet, the rain in mm on that
    day or the day before. Jakarta and the rest of Indonesia are described separately.
    """
    usual = set(usual)
    by_day, by_text = collections.defaultdict(list), collections.Counter()
    for r in reports:
        by_day[r["when"].date()].append(r)
        by_text[plain(r["text"])] += 1
    drill_share = {}
    for day, group in by_day.items():
        # Neighbouring days count too: drills run for a week, and a small day says little by itself.
        near = [r for d in (-1, 0, 1) for r in by_day.get(day + dt.timedelta(days=d), [])]
        drill_share[day] = (sum(bool(DRILL.search(r["text"] or "")) for r in near) + 0.5) / (
            len(near) + 1
        )
    rows = []
    for r in reports:
        text, day = r["text"] or "", r["when"].date()
        words = WORD.findall(plain(text))
        close = sum(
            1
            for o in by_day[day]
            if o is not r and abs(o["lat"] - r["lat"]) < 0.02 and abs(o["lon"] - r["lon"]) < 0.02
        )
        rows.append(
            [
                min(len(FLOOD.findall(text)), 3),
                min(len(DRILL.findall(text)), 2),
                min(len(DEPTH.findall(text)), 2),
                min(len(PLACE.findall(text)), 3),
                math.log1p(len(words)),
                sum(w in usual for w in words) / len(words) if words else 0.0,
                float(not plain(text)),
                float(bool(re.search(r"#\w+|_|\w-\w", text)) and not FLOOD.search(text)),
                math.log1p(by_text[plain(text)] - 1) if plain(text) else 0.0,
                drill_share[day],
                math.log1p(len(by_day[day])),
                math.log1p(close),
                math.log1p(r["wet"] or 0),
                float(bool(r["photo"])),
                float((r["depth"] or 0) > 80),
                float(bool(places.search(plain(text)))),
                float(jakarta and bool(ELSEWHERE.search(text))),
                float(bool(MADE_UP.search(text))),
                float(bool(OFFICE.search(text)) and not FLOOD.search(text)),
            ]
        )
    return rows
