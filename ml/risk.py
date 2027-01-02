"""Chooses how much older floods count, tests the flood-risk model and writes pipeline/risk.json.

    pip install -r ml/requirements.txt
    python ml/risk.py            add --force to save a model that fails the checks

Question 1: how fast should an old flood lose weight?
    weight = 0.5 ^ (years ago / half-life). Each half-life is judged by how well the years before
    predict the next year, once on news floods and once on BPBD's own record.
Question 2: how likely is flood news in this regency on a day with this much rain and this tide?
    Trained on 2019-2024, tested once more on January 2025 to July 2026.
"""

import datetime as dt
import gzip
import json
import pathlib
import sys

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import build  # noqa: E402
import tides  # noqa: E402

HALF_LIVES = [
    0.5,
    0.75,
    1,
    1.25,
    1.5,
    1.75,
    2,
    2.5,
    3,
    4,
    5,
    7,
    1e9,
]  # 1e9: every year counts the same
YEARS_BACK = 10
EVEN = 0.05  # a little weight for places without any record, so nothing gets a chance of zero
BANDS = [0, 5, 20, 50, 1e9]  # mm a day, BMKG's classes: light, moderate, heavy
HIGH_TIDE = 1.5  # standard deviations above the usual daily high: about one day in twelve
# The site mentions the tide only this close to the sea, and only if it clearly raises the chance.
SHOW_TIDE_KM = 10
DAY0 = dt.date(2015, 1, 1)
# A retrained model replaces the last one only within these limits. See problems().
WORSE_AUC = 0.02
WRONG_BY = 2  # times too high or too low, for all days in a rain band together
BIGGEST_MOVE = 0.25  # of any chance on the site


def day(year, month=1, date=1):
    return (dt.date(year, month, date) - DAY0).days


# ---------- how much older floods count ----------


def weighted_share(counts, half_life):
    """counts: areas x years, oldest first. Every year is first turned into shares, because a year
    with more news coverage has more recorded floods, not necessarily more water."""
    counts = counts[:, -YEARS_BACK:]
    weights = 0.5 ** (np.arange(counts.shape[1])[::-1] / half_life)
    share = counts / np.maximum(counts.sum(0), 1) @ weights / weights.sum()
    return (1 - EVEN) * share + EVEN / len(share)


def unexplained(counts, target, half_life):
    """For each area, the part of next year's differences that the weighted past does not explain
    (Poisson deviance).
    """
    actual = counts[:, target].astype(float)

    def deviance(expected):
        return 2 * (
            np.where(actual > 0, actual * np.log(np.where(actual > 0, actual, 1) / expected), 0)
            - (actual - expected)
        )

    past = deviance(weighted_share(counts[:, :target], half_life) * actual.sum())
    return past / deviance(np.full(len(actual), actual.mean())).sum()


def choose_half_life(counts, first_year, choose_on, check_on):
    def loss(years):
        return np.array(
            [
                np.mean([unexplained(counts, y - first_year, h) for y in years], 0)
                for h in HALF_LIVES
            ]
        )

    choosing, checking, both = loss(choose_on), loss(check_on), loss(choose_on + check_on)
    picks = np.random.default_rng(0).integers(0, len(counts), (1000, len(counts)))
    repeated = [HALF_LIVES[both[:, p].sum(1).argmin()] for p in picks]
    best = int(choosing.sum(1).argmin())
    return HALF_LIVES[best], {
        "chosen_on": choose_on,
        "half_life": HALF_LIVES[best],
        "range_90": np.percentile(repeated, [5, 95]).tolist(),
        "unexplained_all": {
            ("equal" if h > 100 else str(h)): round(float(v), 3)
            for h, v in zip(HALF_LIVES, both.sum(1))
        },
        "later_years": check_on,
        "later_chosen": round(float(checking[best].sum()), 3),
        "later_equal": round(float(checking[-1].sum()), 3),
    }


# ---------- the daily model ----------


class Days:
    """One row for each regency and day."""

    def __init__(self, floods, rain, tide):
        self.floods, self.rain, self.tide = floods, rain, tide
        self.total = np.cumsum(np.pad(rain, ((0, 0), (1, 0))), 1)
        self.climate = np.log(rain[:, day(2017) : day(2024)].mean(1))

    def last(self, days, wait=0):
        end = np.arange(self.rain.shape[1]) + 1 - wait
        return self.total[:, np.maximum(end, 0)] - self.total[:, np.maximum(end - days, 0)]

    def history(self, end, half_life):
        """Weighted share of floods in the twelve-month blocks before a day."""
        blocks = [
            self.floods[:, end - 365 * (n + 1) : end - 365 * n].sum(1)
            for n in range(min(YEARS_BACK, end // 365))
        ]
        return weighted_share(np.stack(blocks[::-1], 1), half_life)

    def table(self, start, stop, half_life, fixed=None):
        t = np.arange(start, stop)
        past = np.zeros((len(self.rain), len(t)))
        for year in range(DAY0.year + 2, DAY0.year + 40):
            inside = (t >= day(year)) & (t < day(year + 1))
            if inside.any():
                # Only floods from before that year, as if we stood on 1 January.
                history = self.history(day(year), half_life) if fixed is None else fixed
                past[:, inside] = history[:, None]
        columns = [
            np.log1p(self.rain[:, t]),
            np.log1p(self.rain[:, t - 1]),
            np.log1p(self.last(3)[:, t]),
            np.log1p(self.last(7, 1)[:, t]),
            np.log1p(self.last(30, 1)[:, t]),
            np.log(past),
            np.repeat(self.climate[:, None], len(t), 1),
            np.maximum(np.log1p(self.rain[:, t]) - np.log1p(20), 0),
            np.maximum(self.tide[:, t] - 1, 0),
        ]
        x = np.stack([c.ravel() for c in columns], 1).astype(np.float32)
        return x, self.floods[:, t].ravel()


FEATURES = [
    "rain today",
    "rain yesterday",
    "rain in 3 days",
    "rain in the week before",
    "rain in the month before",
    "weighted flood history",
    "usual rain here",
    "rain above 20 mm",
    "unusually high tide",
]
RAIN, HISTORY = [0, 1, 2, 3, 4, 7], [5]


def fit(x, y):
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(x, y)


def move(chance, by):
    return 1 / (1 + np.exp(-np.log(chance / (1 - chance)) - by))


def shift_to(chance, rate):
    """News coverage grows each year, so the average is matched to the newest twelve months."""
    low, high = -5.0, 5.0
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if move(chance, middle).mean() < rate else (low, middle)
    return low


def score(actual, chance):
    return {
        "auc": round(roc_auc_score(actual, chance), 3),
        "average_precision": round(average_precision_score(actual, chance), 3),
        "log_loss": round(log_loss(actual, chance), 4),
    }


def test(days, end, half_life, sea):
    x, y = days.table(day(2019), day(2025), half_life)
    recent, recent_y = days.table(day(2024), day(2025), half_life)
    new, new_y = days.table(day(2025), end, half_life)
    result, everything = {}, list(range(len(FEATURES)))
    for name, use in (
        ("history only", HISTORY),
        ("rain only", RAIN),
        ("without tide and heavy rain", everything[:7]),
        ("everything", everything),
    ):
        model = fit(x[:, use], y)
        by = shift_to(model.predict_proba(recent[:, use])[:, 1], recent_y.mean())
        chance = move(model.predict_proba(new[:, use])[:, 1], by)
        result[name] = score(new_y, chance)
    result["flood_days_tested"] = int(new_y.sum())
    result["rows_tested"] = len(new_y)
    result["usual_rate"] = round(float(new_y.mean()), 4)
    edges = np.quantile(chance, [0, 0.5, 0.75, 0.9, 0.95, 0.99, 1])
    groups = [(chance >= a) & (chance <= b) for a, b in zip(edges, edges[1:])]
    result["predicted_and_happened"] = [
        [round(float(chance[g].mean()), 3), round(float(new_y[g].mean()), 3)] for g in groups
    ]
    today = np.expm1(new[:, 0])
    bands = [(today >= a) & (today < b) for a, b in zip(BANDS, BANDS[1:])]
    result["by_rain_band"] = [
        [round(float(chance[g].mean()), 3), round(float(new_y[g].mean()), 3), int(g.sum())]
        for g in bands
    ]
    # Floods on dry days at the coast, from low to high tide. This is what the tide was added for.
    height = days.tide[:, day(2025) : end].ravel()
    dry = (
        np.repeat(sea[:, None], end - day(2025), 1).ravel()
        & (today < 5)
        & (np.expm1(new[:, 1]) < 5)
    )
    groups = [
        dry & (height >= a) & (height < b)
        for a, b in ((-9, -0.5), (-0.5, 0.5), (0.5, HIGH_TIDE), (HIGH_TIDE, 9))
    ]
    result["dry_coast_by_tide"] = [
        [round(float(chance[g].mean()), 4), round(float(new_y[g].mean()), 4), int(g.sum())]
        for g in groups
    ]
    return result


def chances(days, end, half_life, sea):
    """What the site shows: the average chance on days in each rain band, with today's flood
    history.
    """
    x, y = days.table(day(2019), end, half_life)
    model = fit(x, y)
    now = days.history(end, half_life)
    shown, _ = days.table(day(2019), end, half_life, fixed=now)
    raw = model.predict_proba(shown)[:, 1].reshape(len(now), -1)
    chance = move(raw, shift_to(raw[:, -365:], days.floods[:, end - 365 : end].mean()))
    rain = days.rain[:, day(2019) : end]
    table = []
    for a, b in zip(BANDS, BANDS[1:]):
        inside = (rain >= a) & (rain < b)
        enough = inside.sum(1) >= 5
        table.append(
            np.where(enough, (chance * inside).sum(1) / np.maximum(inside.sum(1), 1), np.nan)
        )
    # At the coast: dry days on which the sea is unusually high.
    high = (rain < BANDS[1]) & (days.tide[:, day(2019) : end] >= HIGH_TIDE) & sea[:, None]
    tide_chance = np.where(sea, (chance * high).sum(1) / np.maximum(high.sum(1), 1), np.nan)
    a_year = [
        ((rain >= a) & (rain < b)).sum(1) / rain.shape[1] * 365 for a, b in zip(BANDS, BANDS[1:])
    ]
    weights = dict(zip(FEATURES, [round(float(c), 2) for c in model[-1].coef_[0]]))
    return (
        np.stack(table, 1),
        np.stack(a_year, 1),
        tide_chance,
        high.sum(1) / rain.shape[1] * 365,
        weights,
    )


def problems(old, new):
    """Reasons not to trust a retrained model. The weekly job trains without anyone watching."""
    found = []
    before, now = (r["results"]["test"]["everything"]["auc"] for r in (old, new))
    if now < before - WORSE_AUC:
        found.append(f"AUC fell from {before} to {now}")
    for start, (predicted, happened, _) in zip(BANDS, new["results"]["test"]["by_rain_band"]):
        if not happened / WRONG_BY <= predicted <= happened * WRONG_BY:
            found.append(
                f"from {start} mm it predicts {predicted:.1%}, but {happened:.1%} happened"
            )
    for name, place in new["regencies"].items():
        pairs = zip(old["regencies"][name]["chance"], place["chance"])
        move = max((abs(a - b) for a, b in pairs if a is not None and b is not None), default=0)
        if move > BIGGEST_MOVE:
            found.append(f"a chance for {name} moved by {move:.0%}")
    return found


def main():
    national = json.loads(gzip.decompress((ROOT / "data/base/national.json.gz").read_bytes()))
    tenths = json.loads(gzip.decompress((ROOT / "data/base/rain.json.gz").read_bytes()))["days"]
    rain = np.array(tenths, np.float32) / 10
    end = min((dt.date.fromisoformat(national["floodsUntil"]) - DAY0).days + 1, rain.shape[1])
    rain = rain[:, :end]
    floods = np.zeros(rain.shape, bool)
    for area, date, *_ in national["floods"]:
        at = (dt.date.fromisoformat(date) - DAY0).days
        if at < end:
            floods[area, at] = True
    years = range(DAY0.year, (DAY0 + dt.timedelta(end)).year)
    news = np.stack([floods[:, day(y) : day(y + 1)].sum(1) for y in years], 1)
    areas, official_years = build.read_kelurahan()
    first = official_years[0]
    official = np.array([a["years"] for a in areas])

    half_life, on_news = choose_half_life(news, DAY0.year, [2020, 2021, 2022, 2023], [2024, 2025])
    _, on_official = choose_half_life(official, first, [2021, 2022, 2023], [2024, 2025])
    tide, km = tides.daily_high(len(rain), end)
    sea = np.isfinite(km)
    days = Days(floods, rain, tide)
    tested = test(days, end, half_life, sea)
    chance, a_year, tide_chance, tide_days, weights = chances(days, end, half_life, sea)
    report = {
        "half_life_news": on_news,
        "half_life_bpbd": on_official,
        "test": tested,
        "weights": weights,
        "rows_trained": int(len(floods) * (end - day(2019))),
    }
    new = {
        "halfLife": half_life,
        "bands": BANDS[:-1],
        "regencies": {
            r["name"]: {
                "chance": [None if np.isnan(v) else round(float(v), 3) for v in chance[i]],
                "days": [round(float(v), 1) for v in a_year[i]],
                "highTide": {
                    "chance": round(float(tide_chance[i]), 3),
                    "days": round(float(tide_days[i]), 1),
                }
                if km[i] <= SHOW_TIDE_KM and tide_chance[i] > 1.1 * chance[i][0]
                else None,
            }
            for i, r in enumerate(national["regencies"])
        },
        "results": report,
    }
    print(json.dumps(report, indent=1))
    file = ROOT / "pipeline" / "risk.json"
    if file.exists() and "--force" not in sys.argv:
        found = problems(json.loads(file.read_text(encoding="utf-8")), new)
        if found:
            sys.exit(
                "The new model was not saved. Use --force to save it anyway.\n" + "\n".join(found)
            )
    file.write_text(json.dumps(new, indent=1, ensure_ascii=False), encoding="utf-8")
    print(
        "median chance by band",
        np.nanmedian(chance, 0).round(3),
        "highest",
        np.nanmax(chance, 0).round(3),
    )


if __name__ == "__main__":
    main()
