"""Trains the false-report model and writes pipeline/model.json.

    pip install -r ml/requirements.txt
    python pipeline/fetch.py          (once, for the report texts)
    python ml/train.py

ml/labels.csv holds only report ids and labels. The texts stay in data/raw, because they contain
names. Reports marked "unclear" are not used. Reports marked "test" or "indonesia-test" are never
trained on.
"""

import csv
import json
import pathlib
import re
import sys

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import build  # noqa: E402
import detect  # noqa: E402
import features  # noqa: E402

THRESHOLD = 0.5
# What the site used before the model: keep a report if it mentions a flood at all.
OLD_RULE = re.compile(
    r"banjir|genang|terendam|rendam|surut|hujan|\bair\b|\bcm\b|\bmeter\b|flood|lutut|pinggang|betis",
    re.I,
)


def new_model():
    return make_pipeline(StandardScaler(), LogisticRegression(alpha=2, max_iter=3000))


def groups_of(reports):
    """Same day or same text means same group, so near-copies never sit in both training and
    checking.
    """
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            a = parent[a]
        return a

    for r in reports:
        parent[find(r["when"].date())] = find(features.plain(r["text"]) or r["id"])
    names = [find(r["when"].date()) for r in reports]
    order = {name: i for i, name in enumerate(dict.fromkeys(names))}
    return np.array([order[n] for n in names])


def measure(kept, real):
    both = int((kept & real).sum())
    return {
        "reports": len(real),
        "kept_that_are_real": round(both / max(int(kept.sum()), 1), 3),
        "real_ones_found": round(both / max(int(real.sum()), 1), 3),
        "mistakes": int((kept != real).sum()),
    }


def main():
    raw = [f for file in sorted((build.RAW / "reports").glob("*.json")) for f in build.load(file)]
    national = build.load_gz(build.BASE / "national.json.gz")["regencies"]
    areas = [
        a
        for a in build.load_gz(build.OUT / "dataset.json.gz")["areas"]
        if a.get("kind", "kelurahan") == "kelurahan"
    ]
    everything = build.with_rain(detect.flood_reports(raw), national)
    usual = features.usual_words(
        [r["text"] for r in everything if r["source"] != "grasp" and r["jakarta"]]
    )
    reports, table = [], []
    for jakarta, places in (
        (True, features.place_names(areas)),
        (False, features.regency_names(national)),
    ):
        group = [r for r in everything if r["source"] == "grasp" and r["jakarta"] == jakarta]
        table += features.describe(group, usual, places, jakarta)
        reports += group
    table = np.array(table)
    row_of = {r["id"]: i for i, r in enumerate(reports)}

    with open(ROOT / "ml" / "labels.csv", encoding="utf-8") as f:
        labels = [
            row
            for row in csv.DictReader(f)
            if row["label"] != "unclear" and row["report_id"] in row_of
        ]

    def part(*uses):
        chosen = [row for row in labels if row["use"] in uses]
        index = [row_of[row["report_id"]] for row in chosen]
        return index, np.array([row["label"] == "real" for row in chosen])

    train, real = part("train", "indonesia-train")
    test, test_real = part("test")
    outside, outside_real = part("indonesia-test")
    rule = np.array([bool(OLD_RULE.search(r["text"])) for r in reports])
    recent = np.array([reports[i]["when"].year >= 2023 for i in train])

    chance = np.zeros(len(train))
    groups = groups_of([reports[i] for i in train])
    for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(
        table[train], real, groups
    ):
        chance[b] = new_model().fit(table[train][a], real[a]).predict_proba(table[train][b])[:, 1]
    kept = chance >= THRESHOLD

    model = new_model().fit(table[train], real)
    test_kept = model.predict_proba(table[test])[:, 1] >= THRESHOLD
    outside_kept = model.predict_proba(table[outside])[:, 1] >= THRESHOLD
    report = {
        "fresh_test_outside_jakarta": {
            "old_rule": measure(rule[outside], outside_real),
            "model": measure(outside_kept, outside_real),
        },
        "fresh_test": {
            "old_rule": measure(rule[test], test_real),
            "model": measure(test_kept, test_real),
        },
        "cross_validated": {"old_rule": measure(rule[train], real), "model": measure(kept, real)},
        "cross_validated_2023_on": {
            "old_rule": measure(rule[train][recent], real[recent]),
            "model": measure(kept[recent], real[recent]),
        },
    }
    scaler, line = model[0], model[-1]
    detect.MODEL.write_text(
        json.dumps(
            {
                "threshold": THRESHOLD,
                "features": features.NAMES,
                "mean": scaler.mean_.round(6).tolist(),
                "scale": scaler.scale_.round(6).tolist(),
                "weights": line.coef_[0].round(6).tolist(),
                "intercept": round(float(line.intercept_[0]), 6),
                "usual_words": usual,
                "results": report,
            },
            indent=1,
        ),
        encoding="utf-8",
    )

    # The weekly job does its own arithmetic, so make sure it agrees with scikit-learn.
    ours = detect.score(table.tolist(), json.loads(detect.MODEL.read_text(encoding="utf-8")))
    assert np.allclose(ours, model.predict_proba(table)[:, 1], atol=1e-4)
    print(json.dumps(report, indent=1))
    for weight, name in sorted(zip(line.coef_[0], features.NAMES), key=lambda x: -abs(x[0])):
        print(f"{weight:+.2f}  {name}")


if __name__ == "__main__":
    main()
