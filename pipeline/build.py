"""Turn data/raw into the small files the app uses. Standard library only.

    data/processed/dataset.json.gz   everything the API loads
    data/processed/map.bin           borders and yearly counts for the browser map

Nothing is written unless every check passes, so a bad week keeps last week's data.
"""

import collections
import datetime as dt
import gzip
import json
import pathlib
import re
import struct
import sys

import detect

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, BASE, OUT = (ROOT / "data" / folder for folder in ("raw", "base", "processed"))
# Floods to expect in a year: below the first number is low, from the second on is high.
# Kelurahan count BPBD events. Regencies are far larger and count days with a flood in the news.
LEVELS = {"kelurahan": (1, 4), "regency": (5, 20)}
WIB = dt.timezone(dt.timedelta(hours=7))
FIRST_YEAR = 2018
MIN_RAIN_MM = 5  # on the day or the day before
FIRST_NEWS = "2017-01-01"
NEAR = 3_000  # a point this far (about 3 km) from a coarse regency border still belongs to it
JAKARTA_CITIES = {
    "Kota Jakarta " + c for c in ("Barat", "Pusat", "Selatan", "Timur", "Utara")
}  # shown as kelurahan
MAX_DEPTH_CM = 300  # deeper values are typing mistakes
TOLERANCE = 5e-5  # border simplification, about 5 m
SCALE = 100_000  # 5 decimals, about 1 m


class BadData(Exception):
    pass


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------- geometry ----------


def rings_of(geometry):
    """Outer rings only, as integer points."""
    polygons = (
        [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    )
    rings = []
    for polygon in polygons:
        ring = []
        for x, y, *_ in polygon[0]:
            point = (round(x * SCALE), round(y * SCALE))
            if not ring or ring[-1] != point:
                ring.append(point)
        if len(ring) > 1 and ring[0] == ring[-1]:
            ring.pop()
        if len(ring) >= 3:
            rings.append(ring)
    return rings


def inside(x, y, rings):
    hit = False
    for ring in rings:
        xj, yj = ring[-1]
        for xi, yi in ring:
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                hit = not hit
            xj, yj = xi, yi
    return hit


def ring_area(ring):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))) / 2


def inner_point(rings):
    """A point that is certainly inside: middle of the widest slice at mid height."""
    ring = max(rings, key=ring_area)
    ys = [p[1] for p in ring]
    best = None
    for part in (0.5, 0.4, 0.6, 0.3, 0.7):
        y = min(ys) + (max(ys) - min(ys)) * part + 0.5
        cuts = sorted(
            (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]
            for a, b in zip(ring, ring[1:] + ring[:1])
            if (a[1] > y) != (b[1] > y)
        )
        for left, right in zip(cuts[::2], cuts[1::2]):
            if best is None or right - left > best[0]:
                best = (right - left, (left + right) / 2, y)
    return best[1], best[2]


def thin(points, tolerance):
    """Douglas-Peucker without recursion."""
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        lo, hi = stack.pop()
        (ax, ay), (bx, by) = points[lo], points[hi]
        length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        far, index = 0, 0
        for i in range(lo + 1, hi):
            x, y = points[i]
            d = (
                abs((by - ay) * x - (bx - ax) * y + bx * ay - by * ax) / length
                if length
                else ((x - ax) ** 2 + (y - ay) ** 2) ** 0.5
            )
            if d > far:
                far, index = d, i
        if far > tolerance:
            keep.add(index)
            stack += [(lo, index), (index, hi)]
    return [points[i] for i in sorted(keep)]


def simplify_together(areas, tolerance):
    """Simplify each shared border once, so neighbours still fit without gaps."""
    neighbours = collections.defaultdict(set)
    for rings in areas:
        for ring in rings:
            for a, b in zip(ring, ring[1:] + ring[:1]):
                neighbours[a].add(b)
                neighbours[b].add(a)
    done = []
    for rings in areas:
        new_rings = []
        for ring in rings:
            corners = [i for i, p in enumerate(ring) if len(neighbours[p]) != 2]
            if len(corners) < 2:
                first = ring.index(min(ring))
                far = max(
                    range(len(ring)),
                    key=lambda i: (
                        abs(ring[i][0] - ring[first][0]) + abs(ring[i][1] - ring[first][1]),
                        ring[i],
                    ),
                )
                corners = sorted({first, far})
            result = []
            for a, b in zip(corners, corners[1:] + [corners[0] + len(ring)]):
                line = [ring[i % len(ring)] for i in range(a, b + 1)]
                flipped = line[::-1] < line
                line = thin(line[::-1] if flipped else line, tolerance)
                result += (line[::-1] if flipped else line)[:-1]
            if len(result) >= 3:
                new_rings.append(result)
        done.append(new_rings)
    return done


# ---------- sources ----------


def title(text):
    return re.sub(r"\s+", " ", text).strip().title()


def read_areas():
    districts = [
        (title(f["properties"]["WADMKC"]), rings_of(f["geometry"]))
        for f in load(RAW / "kec-dki.geojson")["features"]
    ]
    areas = []
    for feature in load(RAW / "kel-dki.geojson")["features"]:
        rings = rings_of(feature["geometry"])
        x, y = inner_point(rings)
        district = next((name for name, shape in districts if inside(x, y, shape)), None)
        areas.append(
            {
                "name": title(feature["properties"]["WADMKD"]),
                "district": district,
                "lat": round(y / SCALE, 5),
                "lon": round(x / SCALE, 5),
                "rings": rings,
            }
        )
    areas.sort(key=lambda a: (a["district"] or "", a["name"]))
    if not 255 <= len(areas) <= 275:
        raise BadData(f"expected about 261 kelurahan, got {len(areas)}")
    return areas


def add_official(areas):
    """Match each yearly record to its border by position, because spellings differ."""
    files = sorted((RAW / "official").glob("*.json"))
    years = [int(f.stem) for f in files]
    if years != list(range(FIRST_YEAR, FIRST_YEAR + len(years))) or len(years) < 8:
        raise BadData(f"official years are incomplete: {years}")
    cities = collections.defaultdict(collections.Counter)
    for area in areas:
        area["years"] = [0] * len(years)
    for index, file in enumerate(files):
        used = set()
        for feature in load(file)["feature"]:
            p = feature["properties"]
            x, y = inner_point(rings_of(feature["geometry"]))
            match = next((i for i, a in enumerate(areas) if inside(x, y, a["rings"])), None)
            if match is None or match in used:
                raise BadData(f"{file.stem}: cannot place {p['nama_kelurahan']}")
            used.add(match)
            areas[match]["years"][index] = int(p["total_kejadian"] or 0)
            cities[areas[match]["district"]][title(p["nama_kota"].replace("KOTA ADM.", ""))] += 1
    for area in areas:
        if not area["district"] or not cities[area["district"]]:
            raise BadData(f"no district or city for {area['name']}")
        area["city"] = cities[area["district"]].most_common(1)[0][0]
    return years


def read_kelurahan():
    """The kelurahan with their official counts, and the years counted.

    Without BPBD's files, which its server does not give to GitHub, the last build has them.
    """
    if (RAW / "kel-dki.geojson").exists() and (RAW / "official").exists():
        areas = read_areas()
        years = add_official(areas)
        simple = simplify_together([a["rings"] for a in areas], TOLERANCE * SCALE)
        for area, rings in zip(areas, simple):
            if not rings:
                raise BadData(f"border lost for {area['name']}")
            area["simpleRings"] = rings
        return areas, years
    print("No files from BPBD, so the official counts of the last build are used.")
    last = load_gz(OUT / "dataset.json.gz")
    kept = ("name", "district", "city", "lat", "lon", "rings", "years")
    areas = [{k: a[k] for k in kept} for a in last["areas"] if a["kind"] == "kelurahan"]
    for area in areas:
        area["simpleRings"] = area["rings"]
    return areas, last["years"]


def load_gz(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def save_gz(path, value):
    path.write_bytes(
        gzip.compress(
            json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode(), mtime=0
        )
    )
    print(f"{path.name}: {path.stat().st_size / 1024:.0f} KB")


def per_year(counts, half_life):
    """Floods to expect in a year. counts: one list per area, oldest year first.

    Each year is turned into shares first, because years with more news have more recorded floods.
    A flood from one half-life ago counts half as much as one from the newest year.
    ml/risk.py chose the half-life.
    """
    totals = [max(sum(c[i] for c in counts), 1) for i in range(len(counts[0]))]
    weights = [0.5 ** ((len(totals) - 1 - i) / half_life) for i in range(len(totals))]
    return [
        totals[-1] * sum(w * n / t for w, n, t in zip(weights, c, totals)) / sum(weights)
        for c in counts
    ]


def level(area):
    """How much flooding to expect, compared with places of the same kind. Never call any level
    "safe".
    """
    if not sum(area["years"]):
        return 0
    low, high = LEVELS[area["kind"]]
    return 1 if area["perYear"] < low else 2 if area["perYear"] < high else 3


class Finder:
    """Which area holds a point. Regency borders are coarse, so a point just outside takes the
    nearest one.
    """

    def __init__(self, shapes, near=0):
        self.near, self.shapes = near, []
        for rings in shapes:
            xs, ys = [p[0] for r in rings for p in r], [p[1] for r in rings for p in r]
            self.shapes.append((min(xs), min(ys), max(xs), max(ys), rings))

    def at(self, lat, lon):
        x, y, near = lon * SCALE, lat * SCALE, self.near
        close = [
            (i, s[4])
            for i, s in enumerate(self.shapes)
            if s[0] - near <= x <= s[2] + near and s[1] - near <= y <= s[3] + near
        ]
        # A city can lie inside a regency, and borders are stored without holes, so the smallest
        # match wins.
        holding = [(sum(map(ring_area, rings)), i) for i, rings in close if inside(x, y, rings)]
        if holding:
            return min(holding)[1]
        gaps = [(gap(x, y, rings), i) for i, rings in close] if near else []
        return min(gaps)[1] if gaps and min(gaps)[0] <= near else None


def gap(x, y, rings):
    """Distance from a point to the nearest border."""
    best = float("inf")
    for ring in rings:
        ax, ay = ring[-1]
        for bx, by in ring:
            dx, dy = bx - ax, by - ay
            t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1)))
            best = min(best, ((x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2) ** 0.5)
            ax, ay = bx, by
    return best


def add_regencies(areas, years, national, risk):
    """Adds every regency outside mainland Jakarta, and the flood chance for all areas. Returns
    regency -> area id.
    """
    until = dt.date.fromisoformat(national["floodsUntil"])
    regencies = national["regencies"]
    dates = [set() for _ in regencies]
    for regency, day, *_ in national["floods"]:
        dates[regency].add(day)
    blocks = [[0] * 10 for _ in regencies]
    for counts, days in zip(blocks, dates):
        for day in days:
            ago = (until - dt.date.fromisoformat(day)).days // 365
            if 0 <= ago < 10:
                counts[9 - ago] += 1
    expected = per_year(blocks, risk["halfLife"])

    for area, value in zip(areas, per_year([a["years"] for a in areas], risk["halfLife"])):
        area.update(kind="kelurahan", perYear=round(value, 1), riskPlace="Kota " + area["city"])
    ids = {}
    for i, regency in enumerate(regencies):
        if regency["name"] in JAKARTA_CITIES:
            continue
        ids[i] = len(areas)
        x, y = inner_point([[tuple(p) for p in r] for r in regency["rings"]])
        areas.append(
            {
                "kind": "regency",
                "name": regency["name"],
                "district": None,
                "city": regency["province"],
                "lat": round(y / SCALE, 5),
                "lon": round(x / SCALE, 5),
                "rings": [[tuple(p) for p in r] for r in regency["rings"]],
                "years": [sum(d.startswith(str(y)) for d in dates[i]) for y in years],
                "perYear": round(expected[i], 1),
                "riskPlace": regency["name"],
            }
        )
    for area in areas:
        area["level"] = level(area)
        area["risk"] = risk["regencies"][area["riskPlace"]]
    return ids


def read_rain():
    """Rain in Jakarta by date."""
    file = load(RAW / "rain.json")
    return dict(zip(file["time"], file["precipitation_sum"]))


def read_regency_rain():
    """A function that gives the rain in one regency on one date, or None."""
    old = load_gz(BASE / "rain.json.gz")
    start, new_file = dt.date.fromisoformat(old["start"]), RAW / "rain-regencies.json"
    new = load(new_file) if new_file.exists() else {}

    def rain(regency, day):
        i = (day - start).days
        if 0 <= i < len(old["days"][regency]):
            return old["days"][regency][i] / 10
        return (new.get(str(day)) or {}).get(str(regency))

    return rain


def with_rain(reports, regencies):
    """Adds "regency" and "wet", the rain in mm on the day or the day before. None means not known
    yet.
    """
    jakarta, elsewhere = read_rain(), read_regency_rain()
    find = Finder([r["rings"] for r in regencies], NEAR)
    seen = {}
    for r in reports:
        day = r["when"].date()
        days = (day, day - dt.timedelta(days=1))
        if r["jakarta"]:
            values = [jakarta.get(str(d)) for d in days]
        else:
            spot = (r["lat"], r["lon"])  # drills repeat the same spot thousands of times
            if spot not in seen:
                seen[spot] = find.at(*spot)
            r["regency"] = seen[spot]
            values = (
                [elsewhere(r["regency"], d) for d in days] if r["regency"] is not None else [None]
            )
        known = [v for v in values if v is not None]
        r["wet"] = max(known) if known else None
    return reports


def read_reports(areas, regencies, ids):
    kelurahan = [a for a in areas if a["kind"] == "kelurahan"]
    raw = [feature for file in sorted((RAW / "reports").glob("*.json")) for feature in load(file)]
    everything = with_rain(detect.flood_reports(raw), regencies)
    not_believed = detect.false_reports(everything, kelurahan, regencies)
    find = Finder([a["rings"] for a in kelurahan])
    dead_file = RAW / "dead-links.json"
    dead = set(load(dead_file)) if dead_file.exists() else set()
    dropped, reports = collections.Counter(), []
    for r in everything:
        if r["id"] in not_believed:
            dropped["false report, says the model"] += 1
            continue
        area = (
            find.at(r["lat"], r["lon"])
            if r["jakarta"]
            else ids.get(r["regency"], find.at(r["lat"], r["lon"]))
        )
        if area is None:
            dropped["outside the map"] += 1
            continue
        if r["wet"] is None:
            dropped["rain not known yet"] += 1
            continue
        if r["wet"] < MIN_RAIN_MM:
            dropped["dry day"] += 1
            continue
        depth = (
            r["depth"]
            if isinstance(r["depth"], (int, float)) and 0 < r["depth"] <= MAX_DEPTH_CM
            else None
        )
        # Report text is left out on purpose: it can contain people's names.
        reports.append(
            {
                "id": r["id"],
                "date": str(r["when"].date()),
                "lat": round(r["lat"], 5),
                "lon": round(r["lon"], 5),
                "area": area,
                "depth": round(depth) if depth else None,
                "source": r["source"],
                "photo": r["photo"] if str(r["photo"] or "").startswith("https://") else None,
                "link": r["link"]
                if r["link"].startswith("https://pasangmata.detik.com/") and r["link"] not in dead
                else None,
            }
        )
    return sorted(reports, key=lambda r: (r["date"], r["id"])), dropped


def read_news(areas, national, ids):
    """Floods from the news as [date, lat, lon, radius of the named place, area, name]. In Jakarta
    they go to the kelurahan.
    """
    kelurahan = [a for a in areas if a["kind"] == "kelurahan"]
    find, news = Finder([a["rings"] for a in kelurahan], NEAR), []
    for regency, day, lat, lon, radius, name in national["floods"]:
        if day < FIRST_NEWS:
            continue
        area = ids[regency] if regency in ids else find.at(lat, lon)
        if area is not None:
            news.append([day, lat, lon, radius, area, name])
    return news


# ---------- output ----------


def pack_map(areas, years):
    """Little endian. See web/src/app/core/map-data.ts for the reader."""
    out = bytearray(b"BNM2") + struct.pack("<HHB", len(areas), years[0], len(years))
    for i, area in enumerate(areas):
        out += struct.pack("<HBB", i, area["kind"] == "regency", area["level"])
        for text in (area["name"], area["district"] or "", area["city"]):
            raw = text.encode()
            out += struct.pack("<B", len(raw)) + raw
        out += struct.pack(f"<{len(years)}H", *area["years"])
        out += struct.pack("<B", len(area["rings"]))
        for ring in area["rings"]:
            out += struct.pack("<H", len(ring))
            for x, y in ring:
                out += struct.pack("<ii", x, y)
    return bytes(out)


def compare_with_last(dataset):
    path = OUT / "dataset.json.gz"
    if not path.exists():
        return
    old = json.loads(gzip.decompress(path.read_bytes()))
    if len(dataset["years"]) < len(old["years"]):
        raise BadData("an official year disappeared")
    for i, year in enumerate(old["years"]):
        before, now = (
            sum(a["years"][i] for a in d["areas"] if a.get("kind") != "regency")
            for d in (old, dataset)
        )
        if now < before * 0.9:
            raise BadData(f"official events for {year} fell from {before} to {now}")
    if len(dataset["reports"]) < len(old["reports"]) * 0.95:
        raise BadData(f"crowd reports fell from {len(old['reports'])} to {len(dataset['reports'])}")


def main():
    national = load_gz(BASE / "national.json.gz")
    risk = load(pathlib.Path(__file__).with_name("risk.json"))
    areas, years = read_kelurahan()
    ids = add_regencies(areas, years, national, risk)
    reports, dropped = read_reports(areas, national["regencies"], ids)
    news = read_news(areas, national, ids)
    kelurahan = [a for a in areas if a["kind"] == "kelurahan"]
    for area in kelurahan:
        area["rings"] = area.pop("simpleRings")
    dataset = {
        "updated": str(dt.date.today()),
        "newsUntil": national["floodsUntil"],
        "years": years,
        "areas": areas,
        "reports": reports,
        "news": news,
    }
    compare_with_last(dataset)
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dataset, separators=(",", ":"), ensure_ascii=False).encode()
    for name, data in (
        ("dataset.json.gz", gzip.compress(text, mtime=0)),
        ("map.bin", pack_map(areas, years)),
    ):
        part = OUT / (name + ".part")
        part.write_bytes(data)
        part.replace(OUT / name)
        print(f"{name}: {len(data) / 1024:.0f} KB")
    events = sum(sum(a["years"]) for a in kelurahan)
    print(f"{len(kelurahan)} kelurahan, {events} official events {years[0]}-{years[-1]}")
    print(f"{len(areas) - len(kelurahan)} regencies, {len(news)} floods from the news")
    print(f"{len(reports)} reports kept, dropped {dict(dropped)}")
    for kind in LEVELS:
        print(
            kind,
            "areas by level",
            sorted(collections.Counter(a["level"] for a in areas if a["kind"] == kind).items()),
        )


if __name__ == "__main__":
    try:
        main()
    except BadData as problem:
        sys.exit(f"Data check failed, keeping the last good files. {problem}")
