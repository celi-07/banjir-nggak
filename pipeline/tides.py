"""Calculates the highest tide of each day, at the coast near each regency. Runs after
national.py.

    pip install -r ml/requirements.txt
    python pipeline/tides.py        (about 15 minutes the first time, because the free service
                                    is used slowly)

Open-Meteo has sea levels only from 2026. Tides repeat with the moon and the sun, so one year is
enough to find the strength of twelve known cycles at each coast, and those give the tide on any
date. On hours the fit had not seen, it agreed with the real sea level (correlation 0.92 to
0.99).

Writes data/base/tides.json.gz: for each stretch of coast, the 25 numbers of the fit and its
regencies. A stretch that is already in the file keeps its fit, because the cycles of a coast do not
change. Delete the file to calculate everything again.

Sea levels: Open-Meteo Marine API (CC BY 4.0), from Copernicus Marine / Meteo-France.
"""

import collections
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request

import build
import numpy as np

RAW, FILE = build.RAW / "tides", build.BASE / "tides.json.gz"
SEA_LEVEL = (
    "https://marine-api.open-meteo.com/v1/marine?latitude={:.4f}&longitude={:.4f}&hourly=sea_level_height_msl"
    "&start_date={}&end_date={}&cell_selection=sea&timezone=GMT"
)
FIRST, LAST = "2026-01-01", "2026-12-20"
NEAR_SEA_KM = 30
# Land borders with Malaysia, Papua New Guinea and Timor-Leste. They lie up to a few km from the
# borders in national.json.gz, so points this close to them are not coast.
LAND_BORDERS = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/"
    "ne_10m_admin_0_boundary_lines_land.geojson"
)
SAME_BORDER_KM = 5
START = dt.datetime(2015, 1, 1)  # hours are counted from here, in GMT
WIB = 7
# Degrees an hour. The last two are the seasons, the two before them the moon's month and half
# month.
SPEEDS = {
    "M2": 28.9841042,
    "S2": 30.0,
    "N2": 28.4397295,
    "K2": 30.0821373,
    "K1": 15.0410686,
    "O1": 13.9430356,
    "P1": 14.9589314,
    "Q1": 13.3986609,
    "Mf": 1.0980331,
    "Mm": 0.5443747,
    "Sa": 0.0410686,
    "Ssa": 0.0821373,
}


def cycles(hours):
    """One column for the mean and two for each cycle. The moon's path tilts over 18.6 years, which
    makes some cycles stronger or weaker: that is what size and shift correct.
    """
    centuries = (hours / 24 + (START - dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400) / 36525
    node = np.radians(125.0445 - 1934.136261 * centuries)
    c, s = np.cos(node), np.sin(node)
    size = {
        "O1": 1.009 + 0.187 * c,
        "Q1": 1.009 + 0.187 * c,
        "K1": 1.006 + 0.115 * c,
        "M2": 1 - 0.037 * c,
        "N2": 1 - 0.037 * c,
        "K2": 1.024 + 0.286 * c,
        "Mf": 1.043 + 0.414 * c,
        "Mm": 1 - 0.13 * c,
    }
    shift = {
        "O1": 10.8 * s,
        "Q1": 10.8 * s,
        "K1": -8.9 * s,
        "M2": -2.1 * s,
        "N2": -2.1 * s,
        "K2": -17.7 * s,
        "Mf": -23.7 * s,
    }
    columns = [np.ones_like(hours)]
    for name, speed in SPEEDS.items():
        angle = np.radians(speed * hours + shift.get(name, 0))
        columns += [size.get(name, 1) * np.cos(angle), size.get(name, 1) * np.sin(angle)]
    return np.stack(columns, 1)


def fit(levels, first_hour):
    levels = np.array([np.nan if v is None else v for v in levels], float)
    known = ~np.isnan(levels)
    hours = first_hour + np.arange(len(levels), dtype=float)
    return np.linalg.lstsq(cycles(hours[known]), levels[known], rcond=None)[0]


def daily_high(count, days):
    """For each regency and day from 1 January 2015: how unusual the day's highest tide is, in
    standard deviations. Also gives the distance from the usual flood spots to the sea.
    Regencies without a coast get zeros and infinity.
    """
    table, km = np.zeros((count, days), np.float32), np.full(count, np.inf)
    columns = cycles(np.arange(days * 24, dtype=float) - WIB)
    for coast in build.load_gz(FILE)["coasts"]:
        high = (columns @ np.array(coast["fit"])).reshape(-1, 24).max(1)
        table[coast["regencies"]] = (high - high.mean()) / high.std()
        km[coast["regencies"]] = coast["km"]
    return table, km


def land_borders():
    path = build.RAW / "land-borders.geojson"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(LAND_BORDERS, timeout=60) as r:
            path.write_bytes(r.read())
    return [
        f["geometry"]
        for f in build.load(path)["features"]
        if "IDN" in (f["properties"]["ADM0_A3_L"], f["properties"]["ADM0_A3_R"])
    ]


def coasts(regencies, borders):
    """Groups regencies by the nearest stretch of coast: the outer edge of all regencies joined
    together. A city inside a regency, like Kota Malang, and lakes, like Toba, are not on that
    edge, so they do not count as sea. Neither do land borders with
    other countries.
    """
    import shapely  # only needed here, so ml/risk.py and the tests run without it

    def joined(rings):
        whole = shapely.union_all([shapely.make_valid(shapely.Polygon(r)) for r in rings])
        return [p.exterior.coords for p in shapely.get_parts(whole) if p.geom_type == "Polygon"]

    # Joined twice: the first time leaves lakes as holes, and the second fills them, together with
    # islands in them, like Samosir.
    outlines = joined(joined([ring for r in regencies for ring in r["rings"]]))
    edge = {point for outline in outlines for point in outline}
    abroad = shapely.union_all([shapely.from_geojson(json.dumps(b)) for b in borders])
    abroad = shapely.buffer(abroad, SAME_BORDER_KM / 111)
    shapely.prepare(abroad)
    shore = [
        (y / build.SCALE, x / build.SCALE)
        for r in regencies
        for ring in r["rings"]
        for x, y in ring
        if (x, y) in edge and not shapely.contains_xy(abroad, x / build.SCALE, y / build.SCALE)
    ]
    groups = collections.defaultdict(list)
    for index, r in enumerate(regencies):
        lat, lon = r["rainPoint"]
        point = min(shore, key=lambda p: (p[0] - lat) ** 2 + (p[1] - lon) ** 2)
        km = ((point[0] - lat) ** 2 + (point[1] - lon) ** 2) ** 0.5 * 111
        if km < NEAR_SEA_KM:
            groups[round(point[0] * 4) / 4, round(point[1] * 4) / 4].append(
                (index, point, round(km, 1))
            )
    return groups


def fetch(groups):  # only the stretches of coast that have no fit yet
    RAW.mkdir(parents=True, exist_ok=True)
    started, used = time.time(), 0

    def levels(lat, lon, first, last):
        with urllib.request.urlopen(SEA_LEVEL.format(lat, lon, first, last), timeout=60) as r:
            return json.load(r)["hourly"]["sea_level_height_msl"]

    for (lat, lon), members in groups.items():
        path = RAW / f"{lat}_{lon}.json"
        if path.exists():
            continue
        found, (y, x) = None, members[0][1]
        # The sea model has no water right at some shores, so look a little further out.
        for dy, dx in (
            (0, 0),
            (0.12, 0),
            (-0.12, 0),
            (0, 0.12),
            (0, -0.12),
            (0.2, 0.2),
            (-0.2, -0.2),
            (0.2, -0.2),
            (-0.2, 0.2),
        ):
            used += 1
            if any(v is not None for v in levels(y + dy, x + dx, FIRST, FIRST)):
                found = levels(y + dy, x + dx, FIRST, LAST)
                used += 26
                break
        path.write_text(json.dumps({"v": found}))
        time.sleep(
            max(0, used / 500 * 60 - (time.time() - started))
        )  # the free limit is 600 a minute


def main():
    groups = coasts(build.load_gz(build.BASE / "national.json.gz")["regencies"], land_borders())
    last = build.load_gz(FILE)["coasts"] if FILE.exists() else []
    fits = {tuple(c["cell"]): c["fit"] for c in last if "cell" in c}
    fetch({cell: members for cell, members in groups.items() if cell not in fits})
    first_hour = (dt.datetime.fromisoformat(FIRST) - START).total_seconds() / 3600
    result = []
    for cell, members in sorted(groups.items()):
        if cell not in fits:
            levels = build.load(RAW / f"{cell[0]}_{cell[1]}.json")["v"]
            fits[cell] = fit(levels, first_hour).round(5).tolist() if levels else None
        if fits[cell]:
            result.append(
                {
                    "cell": cell,
                    "regencies": [m[0] for m in members],
                    "km": [m[2] for m in members],
                    "fit": fits[cell],
                }
            )
    if len(result) < 200:
        sys.exit(f"Only {len(result)} coasts have data, so nothing was saved.")
    build.save_gz(FILE, {"coasts": result})
    print(len(result), "coasts for", sum(len(c["regencies"]) for c in result), "regencies")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as error:
        sys.exit(
            f"The sea level service refused: {error.code}. "
            "Files so far are kept. Run this again in an hour."
        )
