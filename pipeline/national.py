"""Prepares everything outside Jakarta. The weekly job runs this when Groundsource publishes a new
version. By hand:

    pip install -r ml/requirements.txt
    python pipeline/national.py    add --force to accept a version that lost floods

Downloads about 470 MB to data/raw/national, always the newest Groundsource, and writes two small
files that are kept in Git:

    data/base/national.json.gz   514 regencies and cities, and the floods in the news since 2017
    data/base/rain.json.gz       daily rain for each of them since 2015, in tenths of a millimetre

In other weeks the job only reads those two files, so it needs none of the packages used here.
"""

import collections
import concurrent.futures
import datetime as dt
import hashlib
import json
import shutil
import sys
import time
import urllib.request

import build
import groundsource
import numpy as np
import openpyxl
import pyarrow.parquet
import shapely

RAW, BASE = build.RAW / "national", build.ROOT / "data" / "base"
SOURCES = {
    # CC BY 3.0 IGO, BPS / OCHA through geoBoundaries
    "borders.geojson": "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/IDN/ADM2/geoBoundaries-IDN-ADM2_simplified.geojson",
    "names.xlsx": "https://data.humdata.org/dataset/84a1d98a-790b-4d66-9d14-bbfa48500802/resource/f9c15e2b-125b-4d95-b058-5e2b514c00b1/download/idn_admin_boundaries.xlsx",
}
# NASA's satellite rain (IMERG) through the POWER API. Its "corrected" rain is not used: near
# Singapore it climbs from 6 mm a day in 2020 to 128 mm a day in 2026, which made the risk model
# wrong for Batam.
RAIN = (
    "https://power.larc.nasa.gov/api/temporal/daily/point?parameters=IMERG_PRECTOT&community=AG&time-standard=UTC"
    "&latitude={:.4f}&longitude={:.4f}&start=20150101&end={}&format=JSON"
)
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; banjir-nggak/0.1)"}
RAIN_START = dt.date(2015, 1, 1)
FIRST_FLOOD = "2015-01-01"
NOT_REGENCIES = {"Danau", "Danau Toba", "Hutan", "Waduk Cirata", "Wadung Kedungombo"}
TOLERANCE = 4e-3  # border simplification, about 400 m
LARGE_ISLAND = 1_500_000  # about 2 km2, in squared units of 0.00001 degrees
SMALLEST_ISLAND = 1_000  # about 0.001 km2, in the same units
KEEP = 0.8  # a new version has to keep at least this share of each year's floods


def md5(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "md5").hexdigest()


def fetch_file(url, path, tries=4):
    part = path.with_suffix(".part")
    for attempt in range(tries):
        try:
            # Some of these sites refuse Python's default name.
            request = urllib.request.Request(url, headers=AGENT)
            with urllib.request.urlopen(request, timeout=120) as r, open(part, "wb") as f:
                shutil.copyfileobj(r, f)
            part.replace(path)
            return
        except OSError as error:
            last = error
            time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"{path.name}: {last}")


def download(version):
    """version: the newest Groundsource (CC BY 4.0, Google Research)."""
    RAW.mkdir(parents=True, exist_ok=True)
    floods = RAW / groundsource.FILE
    if floods.exists() and md5(floods) != version["md5"]:
        floods.unlink()  # an older version
    for name, url in (SOURCES | {groundsource.FILE: version["url"]}).items():
        path = RAW / name
        if not path.exists():
            fetch_file(url, path)
    if md5(floods) != version["md5"]:
        floods.unlink()
        raise build.BadData("the Groundsource download is damaged")


def far_islands(whole, kept):
    """Small islands too far from any stored border to be found by build.NEAR. Without them, a
    search on Pulau Tidung would say it is outside Indonesia.
    """
    limit = build.NEAR * 0.7
    near = build.Finder([[r] for r in kept], limit)
    added = []
    for ring in sorted(whole, key=build.ring_area, reverse=True):
        if build.ring_area(ring) < SMALLEST_ISLAND:
            break
        x, y = ring[0]
        if near.at(y / build.SCALE, x / build.SCALE) is None:
            xs, ys = [p[0] for p in ring], [p[1] for p in ring]
            line = build.thin(ring + ring[:1], max(max(xs) - min(xs), max(ys) - min(ys)) * 0.06)[
                :-1
            ]
            added.append(line if len(line) >= 3 else ring)
            near.shapes += build.Finder([[added[-1]]]).shapes
    return added


def read_regencies():
    features = json.loads((RAW / "borders.geojson").read_text(encoding="utf-8"))["features"]
    features = [f for f in features if f["properties"]["shapeName"] not in NOT_REGENCIES]
    rows = openpyxl.load_workbook(RAW / "names.xlsx", read_only=True)["idn_admin2"].iter_rows(
        values_only=True
    )
    head = next(rows)
    provinces = {r[head.index("adm2_name")]: r[head.index("adm1_name")] for r in rows}
    names = [f["properties"]["shapeName"] for f in features]
    shapes = shapely.make_valid(shapely.from_geojson([json.dumps(f["geometry"]) for f in features]))
    if len(names) != 514 or any(n not in provinces for n in names):
        raise build.BadData(f"expected 514 regencies with a province, got {len(names)}")
    # Whole numbers keep shared borders identical, so neighbours still fit after simplifying.
    rings = [
        [[(x // 10 * 10, y // 10 * 10) for x, y in ring] for ring in build.rings_of(f["geometry"])]
        for f in features
    ]
    small = []
    for whole, area in zip(rings, build.simplify_together(rings, TOLERANCE * build.SCALE)):
        area.sort(key=build.ring_area, reverse=True)
        kept = area[:1] + [r for r in area[1:] if build.ring_area(r) > LARGE_ISLAND]
        small.append((kept or [max(whole, key=build.ring_area)]) + far_islands(whole, kept))
        if len(small[-1]) > 255:
            raise build.BadData("map.bin can hold 255 islands for each area")
    return [
        {
            "name": n if n.startswith("Kota ") else "Kabupaten " + n,
            "province": provinces[n],
            "rings": r,
        }
        for n, r in zip(names, small)
    ], shapes


def read_floods(shapes):
    """Every flood whose location lies in Indonesia, as [regency, date, lat, lon, radius in metres,
    name].
    """
    tree, floods = shapely.STRtree(shapes), []
    for batch in pyarrow.parquet.ParquetFile(RAW / "groundsource.parquet").iter_batches(20_000):
        shape = shapely.from_wkb(batch.column("geometry").to_pylist())
        box = shapely.bounds(shape)
        near = np.flatnonzero(
            (box[:, 0] > 94.5) & (box[:, 2] < 141.6) & (box[:, 1] > -11.5) & (box[:, 3] < 6.5)
        )
        points = shapely.point_on_surface(shape[near])
        found, regency = tree.query(points, predicate="within")
        for i, area in zip(found, regency):
            row = int(near[i])
            day = batch.column("flood_start_date")[row].as_py()
            if day >= FIRST_FLOOD:
                km2 = batch.column("area_km2")[row].as_py()
                floods.append(
                    [
                        int(area),
                        day,
                        round(points[i].y, 4),
                        round(points[i].x, 4),
                        max(100, round((km2 / 3.1416) ** 0.5 * 1000)),
                        batch.column("english_location_name")[row].as_py()[:80],
                    ]
                )
    # Some places are named twice on the same day. One is enough.
    unique = {(f[0], f[1], f[2], f[3]): f for f in floods}
    return sorted(unique.values(), key=lambda f: (f[1], f[0], f[5]))


def rain_points(shapes, floods):
    """Where floods usually happen in each regency. Only floods before 2024, so the later test
    stays fair.
    """
    points = []
    for i, shape in enumerate(shapes):
        places = np.array([f[2:4] for f in floods if f[0] == i and f[1] < "2024"])
        if len(places) >= 5:
            points.append(places[((places - np.median(places, 0)) ** 2).sum(1).argmin()].tolist())
        else:
            inner = shapely.point_on_surface(shape)
            points.append([round(inner.y, 4), round(inner.x, 4)])
    return points


def fetch_rain(points, record):
    folder, end = RAW / f"rain-{record}", dt.date.today() - dt.timedelta(days=9)
    folder.mkdir(exist_ok=True)

    def one(job):
        index, (lat, lon) = job
        path = folder / f"{index}.json"
        if not path.exists():
            for attempt in range(5):
                try:
                    with urllib.request.urlopen(
                        urllib.request.Request(
                            RAIN.format(lat, lon, f"{end:%Y%m%d}"), headers=AGENT
                        ),
                        timeout=60,
                    ) as r:
                        path.write_text(
                            json.dumps(
                                list(
                                    json.load(r)["properties"]["parameter"][
                                        "IMERG_PRECTOT"
                                    ].values()
                                )
                            )
                        )
                    break
                except (OSError, ValueError, KeyError):
                    time.sleep(3 * (attempt + 1))
        return json.loads(path.read_text())

    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        rain = np.array(list(pool.map(one, enumerate(points))))
    rain = rain[
        :, : int((rain >= 0).all(0).cumprod().sum())
    ]  # the newest months are not published yet
    if rain.shape[1] < 4000 or rain.mean(1).max() > 25:
        raise build.BadData(
            f"rain looks wrong: {rain.shape[1]} days, "
            f"wettest area {rain.mean(1).max():.0f} mm a day"
        )
    return np.round(rain * 10).astype(int).tolist()


def save(name, value):
    BASE.mkdir(parents=True, exist_ok=True)
    build.save_gz(BASE / name, value)


def compare_with_last(new):
    """Stops if a new version lost data, so the old one stays in use."""
    path = BASE / "national.json.gz"
    if not path.exists():
        return
    old = build.load_gz(path)
    if [r["name"] for r in new["regencies"]] != [r["name"] for r in old["regencies"]]:
        raise build.BadData("the list of regencies changed")
    if new["floodsUntil"] < old["floodsUntil"]:
        raise build.BadData(f"floods end earlier: {new['floodsUntil']}, not {old['floodsUntil']}")
    before, now = (collections.Counter(f[1][:4] for f in d["floods"]) for d in (old, new))
    for year, count in before.items():
        if now[year] < count * KEEP:
            raise build.BadData(f"news floods for {year} fell from {count} to {now[year]}")


def main():
    version = groundsource.latest()
    download(version)
    regencies, shapes = read_regencies()
    floods = read_floods(shapes)
    points = rain_points(shapes, floods)
    for regency, point in zip(regencies, points):
        regency["rainPoint"] = point
    rain = fetch_rain(points, version["record"])
    # The last month in the source is only partly filled, so counting stops at the end of the
    # month before it.
    last = dt.date.fromisoformat(max(f[1] for f in floods)).replace(day=1) - dt.timedelta(days=1)
    national = {
        "groundsource": {"record": version["record"], "md5": version["md5"]},
        "floodsUntil": str(last),
        "regencies": regencies,
        "floods": [f for f in floods if f[1] <= str(last)],
    }
    if "--force" not in sys.argv:
        compare_with_last(national)
    save("national.json.gz", national)
    save("rain.json.gz", {"start": str(RAIN_START), "days": rain})
    print(
        f"{len(regencies)} regencies, {len(floods)} floods until {last}, "
        f"{len(rain[0])} days of rain, "
        f"{sum(len(r) for g in regencies for r in g['rings'])} border points"
    )


if __name__ == "__main__":
    main()
