"""Download the raw sources into data/raw. Standard library only.

Files are written only after they parse completely: BPBD's server often cuts
responses short, and a half file must never replace a good one.

    python pipeline/fetch.py          refresh recent data, fill in anything missing
    python pipeline/fetch.py --all    download everything again
"""

import concurrent.futures
import datetime as dt
import gzip
import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import build
import detect

RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"
BPBD = "https://gis-bpbd.jakarta.go.id/open-data-bpbd/"
# The request the public "Open Data Kebencanaan" page makes when you pick a year.
BPBD_YEAR = BPBD + "marker.php?1d5c13b13ec8a4fd335ff54c35ad1c6e5d230f27d03cde3037279c070b9e2739"
PETABENCANA = "https://data.petabencana.id/reports/archive?"
RAIN = "https://archive-api.open-meteo.com/v1/archive?"
FIRST_OFFICIAL_YEAR = 2018
FIRST_REPORT = dt.date(2017, 1, 1)
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; banjir-nggak/0.1)", "Accept-Encoding": "gzip"}


def get_json(url, form=None, timeout=240, tries=3):
    body = urllib.parse.urlencode(form).encode() if form else None
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, body, AGENT), timeout=timeout
            ) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
            return json.loads(data)
        except (OSError, EOFError, ValueError) as error:
            last = error
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{url.split('?')[0]}: {last}")


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text(json.dumps(value, separators=(",", ":")), encoding="utf-8")
    part.replace(path)


def fetch_borders():
    """False when BPBD cannot be reached. Its server refuses GitHub's computers."""
    for name in ("kel-dki", "kec-dki"):
        path = RAW / f"{name}.geojson"
        if path.exists():
            continue
        try:
            save(path, get_json(f"{BPBD}assets/layer/{name}.geojson"))
        except RuntimeError as error:
            print("::warning::BPBD cannot be reached, so its last counts are kept.", error)
            return False
        print("borders", name)
    return True


def fetch_official(everything, today):
    """Past years rarely change, so only the last two are refreshed each week."""
    for year in range(FIRST_OFFICIAL_YEAR, today.year + 1):
        path = RAW / "official" / f"{year}.json"
        if path.exists() and not everything and year < today.year - 1:
            continue
        form = {"thn[]": year, "jml_thn": 1, "jenis_bencana": "Banjir", "wil": "DKI Jakarta"}
        try:
            data = get_json(BPBD_YEAR, form)
        except RuntimeError as error:
            print("official", year, "kept old copy:" if path.exists() else "MISSING:", error)
            continue
        if data and data.get("feature"):
            save(path, data)
            print("official", year, len(data["feature"]), "areas")
        else:
            print("official", year, "not published yet")


def month_starts(first, last):
    day = first
    while day <= last:
        yield day
        day = (day.replace(day=1) + dt.timedelta(days=32)).replace(day=1)


def report_window(start, end):
    query = {
        "start": f"{start}T00:00:00+0700",
        "end": f"{end}T00:00:00+0700",
        "geoformat": "geojson",
    }
    data = get_json(PETABENCANA + urllib.parse.urlencode(query), timeout=40, tries=2)
    return data["result"]["features"]


def fetch_reports(everything, today):
    refresh_from = today - dt.timedelta(days=62)
    for start in month_starts(FIRST_REPORT, today):
        end = min((start + dt.timedelta(days=32)).replace(day=1), today + dt.timedelta(days=1))
        path = RAW / "reports" / f"{start:%Y-%m}.json"
        if path.exists() and not everything and end < refresh_from:
            continue
        try:
            found = report_window(start, end)
        except RuntimeError:
            # The archive fails on some long windows. Go day by day and keep what works.
            found, failed, day = [], [], start
            while day < end:
                try:
                    found += report_window(day, day + dt.timedelta(days=1))
                except RuntimeError:
                    failed.append(str(day))
                day += dt.timedelta(days=1)
            if failed:
                print("reports", path.stem, "days unavailable:", ", ".join(failed))
                if path.exists():
                    continue
        save(path, found)
        print("reports", path.stem, len(found))


def fetch_rain(today):
    """Daily rain for central Jakarta. The archive runs a few days behind."""
    query = {
        "latitude": -6.2,
        "longitude": 106.82,
        "start_date": "2016-12-30",
        "end_date": today - dt.timedelta(days=6),
        "daily": "precipitation_sum",
        "timezone": "Asia/Jakarta",
    }
    save(RAW / "rain.json", get_json(RAIN + urllib.parse.urlencode(query))["daily"])
    print("rain ok")


def fetch_regency_rain(today):
    """Rain since the satellite file ends, only for regencies outside Jakarta that have new
    reports.
    """
    old = build.load_gz(build.BASE / "rain.json.gz")
    start = dt.date.fromisoformat(old["start"]) + dt.timedelta(days=len(old["days"][0]))
    end = today - dt.timedelta(days=6)
    regencies = build.load_gz(build.BASE / "national.json.gz")["regencies"]
    find, needed = build.Finder([r["rings"] for r in regencies], build.NEAR), set()
    for file in (RAW / "reports").glob("*.json"):
        if file.stem >= f"{start:%Y-%m}":
            for r in detect.flood_reports(json.loads(file.read_text(encoding="utf-8"))):
                if not r["jakarta"] and r["when"].date() >= start:
                    needed.add(find.at(r["lat"], r["lon"]))
    needed = sorted(needed - {None})
    rain = {}
    for at in range(0, len(needed), 40):
        group = needed[at : at + 40]
        points = [regencies[i]["rainPoint"] for i in group]
        query = {
            "latitude": ",".join(str(p[0]) for p in points),
            "longitude": ",".join(str(p[1]) for p in points),
            "start_date": start,
            "end_date": end,
            "daily": "precipitation_sum",
            "timezone": "Asia/Jakarta",
        }
        answer = get_json(RAIN + urllib.parse.urlencode(query))
        for i, place in zip(group, answer if isinstance(answer, list) else [answer]):
            for day, mm in zip(place["daily"]["time"], place["daily"]["precipitation_sum"]):
                if mm is not None:
                    rain.setdefault(day, {})[i] = mm
    save(RAW / "rain-regencies.json", rain)
    print("rain for", len(needed), "regencies with new reports")


def fetch_dead_links():
    """Pages that are gone for good. A slow or failing site does not count as gone."""
    links = set()
    for file in (RAW / "reports").glob("*.json"):
        for feature in json.loads(file.read_text(encoding="utf-8")):
            url = feature["properties"].get("url") or ""
            if url.startswith("https://pasangmata.detik.com/"):
                links.add(url)

    def gone(url):
        try:
            urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=15).close()
        except urllib.error.HTTPError as error:
            return url if error.code in (404, 410) else None
        except OSError:
            pass
        return None

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        dead = sorted(filter(None, pool.map(gone, sorted(links))))
    save(RAW / "dead-links.json", dead)
    print("links", len(links), "checked,", len(dead), "gone")


if __name__ == "__main__":
    now, full = dt.date.today(), "--all" in sys.argv
    if fetch_borders():
        fetch_official(full, now)
    fetch_rain(now)
    fetch_reports(full, now)
    fetch_regency_rain(now)
    fetch_dead_links()
