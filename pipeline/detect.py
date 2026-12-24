"""Scores resident reports with the trained model. Standard library only.

ml/train.py writes model.json. The model is a logistic regression, so using it is one
weighted sum, and the weekly job needs no machine learning packages.
"""

import datetime as dt
import json
import math
import pathlib

import features

MODEL = pathlib.Path(__file__).with_name("model.json")


def flood_reports(raw_features):
    """Flood reports from the archive, in the shape features.describe() expects once build.py adds
    "wet".
    """
    found = {}
    for feature in raw_features:
        p = feature["properties"]
        if p.get("disaster_type") != "flood" or not feature.get("geometry"):
            continue
        lon, lat = feature["geometry"]["coordinates"][:2]
        found[str(p["pkey"])] = {
            "id": str(p["pkey"]),
            "text": p.get("text") or "",
            "lat": lat,
            "lon": lon,
            "source": p.get("source") or "unknown",
            "link": p.get("url") or "",
            "jakarta": (p.get("tags") or {}).get("instance_region_code") == "ID-JK",
            "when": dt.datetime.fromisoformat(p["created_at"].replace("Z", "+00:00")).astimezone(
                features.WIB
            ),
            "photo": p.get("image_url"),
            "depth": (p.get("report_data") or {}).get("flood_depth"),
        }
    return list(found.values())


def score(rows, model):
    """The chance, from 0 to 1, that each report describes a real flood."""
    if model["features"] != features.NAMES:
        raise ValueError("model.json was trained on other features. Run ml/train.py again.")
    result = []
    for row in rows:
        total = model["intercept"] + sum(
            (v - m) / s * w
            for v, m, s, w in zip(row, model["mean"], model["scale"], model["weights"])
        )
        result.append(1 / (1 + math.exp(-max(-60, min(60, total)))))
    return result


def false_reports(reports, areas, regencies):
    """Ids of PetaBencana reports that the model does not believe."""
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    result = set()
    for jakarta, places in (
        (True, features.place_names(areas)),
        (False, features.regency_names(regencies)),
    ):
        group = [r for r in reports if r["source"] == "grasp" and r["jakarta"] == jakarta]
        rows = features.describe(group, model["usual_words"], places, jakarta)
        result |= {
            r["id"] for r, chance in zip(group, score(rows, model)) if chance < model["threshold"]
        }
    return result
