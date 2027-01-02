"""Asks Zenodo which version of Groundsource is the newest. Standard library only.

    python pipeline/groundsource.py    prints new=true if data/base was made from another version

The weekly job uses this to decide whether to prepare the news floods again and retrain.
"""

import json
import time
import urllib.request

import build

# This address always leads to the newest version.
LATEST = "https://zenodo.org/api/records/18647053/versions/latest"
FILE = "groundsource.parquet"
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; banjir-nggak/0.1)"}


def describe(record):
    """What is needed from Zenodo's answer: the version, the address of the file and its MD5."""
    file = next(f for f in record["files"] if f["key"] == FILE)
    return {
        "record": record["id"],
        "url": file["links"]["self"],
        "md5": file["checksum"].removeprefix("md5:"),
    }


def latest(tries=4):
    for attempt in range(tries):
        try:
            request = urllib.request.Request(LATEST, headers=AGENT)
            with urllib.request.urlopen(request, timeout=60) as r:
                return describe(json.load(r))
        except (OSError, ValueError) as error:
            last = error
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Zenodo does not answer: {last}")


def is_new(version, national):
    """Compares the file itself, so a new record with the same file changes nothing."""
    return version["md5"] != national.get("groundsource", {}).get("md5")


if __name__ == "__main__":
    answer = is_new(latest(), build.load_gz(build.BASE / "national.json.gz"))
    print(f"new={str(answer).lower()}")
