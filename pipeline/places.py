"""Lists housing estates and landmarks that OpenStreetMap does not have. Run by hand.

    pip install duckdb
    python pipeline/places.py        (about 5 minutes and 90 MB the first time)

Writes data/processed/places.tsv.gz: name, area, latitude, longitude, and how many records
confirm it.
Source: Overture Maps places (CDLA Permissive 2.0 and Apache 2.0), mostly from Meta,
Foursquare and Microsoft.
"""

import collections
import gzip
import re
import statistics
import sys
import urllib.request

import build

RAW, FILE = build.RAW / "places" / "indonesia.parquet", build.OUT / "places.tsv.gz"
BUCKET = "overturemaps-us-west-2"

ESTATE = re.compile(
    r"\b(perumahan|perum|perumnas|komplek|kompleks|cluster|residences?|residential|regency|regensi|estate|griya|graha|"
    r"gardens?|permai|asri|indah|village|ville|town ?house|apartemen|apartments?|"
    r"rusun|rusunawa|permata|citra|bumi|taman|kota|"
    r"pondok|villa|vila|bukit|puri|metland|summarecon|kavling|city|land|mansion|hills?|park|lestari|jaya|raya|baru|"
    r"kampung|harapan|nusa|mutiara|grand|green|royal|sutera|bsd|pik)\b"
)
# People add their own home, rooms to rent and small businesses to these maps. None of them
# belong in a public list.
PRIVATE = re.compile(
    r"\b(rumah(?! (sakit|susun))|kos|kost|kosan|kostan|kontrakan|home|house|homestay|"
    r"blok|block|blk|no|nomor|rt|rw|jl|jln|jalan|gang|gg|"
    r"jual|sewa|disewakan|dijual|property|properti|agent|agen|marketing|kantor|office|pt|cv|toko|warung|resto|cafe|hotel|"
    r"guest|guesthouse|losmen|wisma|penginapan|bedroom|br|studio|room|unit|tower|lantai|by|dekat|near|depan|belakang|"
    r"makam|tpu|pemakaman|keluarga|family|studio|salon|laundry|masjid|gereja|musholla|mushola)\b"
)
ESTATE_KINDS = {
    None,
    "historic_site",
    "lodging",
    "real_estate_service",
    "park",
    "private_lodging",
    "housing_or_property_service",
    "geographic_entities",
    "community_and_government",
    "apartment",
    "building_or_construction_service",
}
LANDMARKS = {
    "hospital",
    "shopping_mall",
    "train_station",
    "airport",
    "college_university",
    "stadium_arena",
    "farmers_market",
}
GENERIC = {"perumahan", "perum", "komplek", "kompleks", "komp", "cluster", "the"}
ROMAN = {
    "i": "1",
    "ii": "2",
    "iii": "3",
    "iv": "4",
    "v": "5",
    "vi": "6",
    "vii": "7",
    "viii": "8",
    "ix": "9",
    "x": "10",
}
NEAR = 0.05  # degrees, about 5 km


def words(text):
    return [
        ROMAN.get(w, w) if at else w
        for at, w in enumerate(re.findall(r"[a-z]+|\d+", (text or "").lower()))
    ]


def tidy(name):
    """The estate in a name, or nothing when it is a home, a business or not a name at all."""
    name = re.split(r"\s*[,(|/]| - ", name.strip())[0].strip(" .-")
    low = name.lower()
    if (
        not 4 <= len(name) <= 48
        or not re.fullmatch(r"[\w\s.&'’-]+", name)
        or not name.isascii()
        or "_" in name
        or "." in name.rstrip(".")
    ):
        return None
    if (
        PRIVATE.search(low)
        or len(low.split()) < 2
        or re.search(r"\d{3,}|\d+[a-z]\b|\b[a-z]\d", low)
    ):
        return None
    return " ".join(
        w
        if w.isupper() and len(w) <= 4
        else w[:1].upper() + w[1:].lower()
        if w.isupper() or w.islower()
        else w
        for w in name.split()
    )


def key_of(name):
    found = words(name)
    kept = [w for w in found if w not in GENERIC]
    return " ".join(kept if len(kept) > 1 else found)


def group(points):
    """Splits points with the same name into places at least about 5 km apart."""
    groups = []
    for lat, lon in points:
        for g in groups:
            if abs(g[0][0] - lat) < NEAR and abs(g[0][1] - lon) < NEAR:
                g.append((lat, lon))
                break
        else:
            groups.append([(lat, lon)])
    return groups


def middle(points):
    """The record closest to the middle, so the answer is always a real position and one wrong
    record cannot move it.
    """
    lat, lon = statistics.median(p[0] for p in points), statistics.median(p[1] for p in points)
    return min(points, key=lambda p: (p[0] - lat) ** 2 + (p[1] - lon) ** 2)


def choose(rows):
    """rows: name, kind, confidence, address, lat, lon."""
    names, points = collections.defaultdict(collections.Counter), collections.defaultdict(list)
    for name, kind, sure, _, lat, lon in rows:
        landmark = kind in LANDMARKS and sure >= 0.75
        if not landmark and not (
            kind in ESTATE_KINDS and sure >= 0.3 and ESTATE.search((name or "").lower())
        ):
            continue
        name = tidy(name)
        if name:
            key = key_of(name)
            names[key][name] += 1
            points[key].append((lat, lon))
    # Shops and schools mention the estate they are in. They confirm that it exists and where it is.
    mentions, longest = collections.defaultdict(list), 6
    for name, _, _, address, lat, lon in rows:
        seen = set()
        for text in (name, address):
            found = [w for w in words(text) if w not in GENERIC]
            for size in range(2, longest + 1):
                for at in range(len(found) - size + 1):
                    key = " ".join(found[at : at + size])
                    # "citra garden 3" is not a mention of "citra garden"
                    following = found[at + size] if at + size < len(found) else ""
                    if key in points and key not in seen and not following.isdigit():
                        seen.add(key)
                        mentions[key].append((lat, lon))
    chosen = []
    for key, own in points.items():
        name = max(names[key].items(), key=lambda n: (n[1], -len(n[0])))[0]
        found = []
        for g in group(own):
            lat, lon = g[0]
            found.append(
                [p for p in mentions[key] if abs(p[0] - lat) < NEAR and abs(p[1] - lon) < NEAR] or g
            )
        most = max(map(len, found))
        for around in found:
            if len(around) < most * 0.03 or (len(around) <= 2 and most >= 4 * len(around)):
                continue  # a wrong pin of a place that is really elsewhere
            says_so = re.match(r"(perum|komplek|cluster|apartemen|apartment|rusun)", name.lower())
            if len(around) >= 2 or says_so:
                chosen.append((name, *middle(around), len(around)))
    return chosen


def download():
    import duckdb

    listing = (
        urllib.request.urlopen(
            f"https://{BUCKET}.s3.amazonaws.com/?list-type=2&prefix=release/&delimiter=/",
            timeout=60,
        )
        .read()
        .decode()
    )
    release = max(re.findall(r"release/(20[\d.-]+)/", listing))
    print("Downloading Indonesia from Overture", release)
    RAW.parent.mkdir(parents=True, exist_ok=True)
    part = RAW.with_suffix(".part")
    db = duckdb.connect()
    db.execute("INSTALL httpfs; LOAD httpfs; SET s3_region = 'us-west-2'")
    db.execute(f"""
        COPY (
            SELECT
                names.primary AS n,
                bbox.xmin AS x,
                bbox.ymin AS y,
                basic_category AS cat,
                round(confidence, 2) AS conf,
                addresses[1].freeform AS addr
            FROM read_parquet('s3://{BUCKET}/release/{release}/theme=places/type=place/*')
            WHERE bbox.xmin BETWEEN 95 AND 141.1
              AND bbox.ymin BETWEEN -11.1 AND 6.1
              AND addresses[1].country = 'ID'
        ) TO '{part.as_posix()}' (FORMAT parquet)
    """)
    part.replace(RAW)


def main():
    import duckdb

    if not RAW.exists():
        download()
    rows = (
        duckdb.connect()
        .execute(
            f"SELECT n, cat, coalesce(conf, 0), addr, y, x FROM '{RAW.as_posix()}' "
            "WHERE n IS NOT NULL ORDER BY n, y, x"
        )
        .fetchall()
    )
    areas = build.load_gz(build.OUT / "dataset.json.gz")["areas"]
    find = build.Finder([a["rings"] for a in areas]).at
    # "Perumahan Jakarta Barat" is not the name of anything
    regions = GENERIC | {"city", "kota", "baru"} | {w for a in areas for w in words(a["city"])}
    lines = []
    for name, lat, lon, records in choose(rows):
        at = find(lat, lon)
        if at is not None and not regions.issuperset(words(name)):
            a = areas[at]
            area = ", ".join(filter(None, (a["name"], a["district"], a["city"])))
            lines.append(f"{name}\t{area}\t{lat:.4f}\t{lon:.4f}\t{records}\n")
    if len(lines) < 10_000:
        sys.exit("Too few places. The source may have changed, so the old list is kept.")
    FILE.write_bytes(gzip.compress("".join(sorted(lines)).encode(), 9, mtime=0))
    print(f"{len(lines)} places, {FILE.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
