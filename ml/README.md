# The two models

1. [Flood-risk model](#flood-risk-model): how likely is flood news on a day with this much rain?
2. [False-report model](#false-report-model): is this resident report a real flood, or a drill?

# Flood-risk model

`python ml/risk.py` runs every test below and writes `pipeline/risk.json`. The weekly job runs it when Groundsource has a new version, and a model that fails the checks in the [main README](../README.md#national-data) is not saved. The numbers below are from Groundsource of November 2026.

## Why older floods count less, and why a 1.5-year half-life

    weight = 0.5 ^ (years ago / 1.5)

| Years before the newest | 0 | 1 | 2 | 3 | 5 | 9 |
|---|---|---|---|---|---|---|
| Weight | 100% | 63% | 40% | 25% | 10% | 2% |

The half-life was not a guess. For 13 candidates, from half a year to "all years equal", the script uses past years to predict where next year's floods happen. The best candidate leaves the least unexplained:

| Half-life | News floods, 514 regencies | BPBD, 261 kelurahan |
|---|---|---|
| 0.5 years | 0.491 | 0.319 |
| 1 year | 0.438 | **0.311** |
| **1.5 years (used)** | **0.429** | 0.319 |
| 3 years | 0.442 | 0.336 |
| 5 years | 0.460 | 0.347 |
| All years equal | 0.507 | 0.367 |

- **Chosen on 2020–2023, then checked on 2024–2025:** 0.337 against 0.436 for equal weights.
- **It is stable:** in 1,000 repeats with resampled regencies, 90% of the answers were between 1.5 and 1.75 years.
- **BPBD's record agrees that newer floods matter more,** but prefers 0.75 to 1 year. 1.5 is used for both because it costs BPBD little (0.319 against 0.311) and one rule is easier to explain.
- **Each year is turned into shares first.** News floods grew from about 3,800 in 2017 to 26,700 in 2025, largely because more news is online. Without this step, that growth would look like more water.
- **Up to ten years count.** By then a flood weighs about 2%, so going further back changes almost nothing.

## The daily model

A logistic regression on 9 numbers: rain today, rain above 20 mm today, yesterday, over 3 days, over the week and month before, the usual rain there, the weighted flood history, and how unusually high the tide is. Trained on 2019–2024 and tested on January 2025 to July 2026: 296,578 regency-days, 11,273 of them with a flood.

| | AUC (0.5 is guessing, 1 is perfect) | Average precision (0.038 is guessing) |
|---|---|---|
| Flood history only | 0.730 | 0.103 |
| Rain only | 0.751 | 0.132 |
| Rain and history (first version) | 0.827 | 0.216 |
| **With tide and very heavy rain** | **0.832** | **0.220** |

Its percentages can be taken at face value for most days:

| Rain that day | Predicted | Happened | First version |
|---|---|---|---|
| Under 5 mm | 1.5% | 2.0% | 1.3% |
| 5–20 mm | 4.1% | 4.6% | 4.7% |
| 20–50 mm | 8.9% | 8.9% | 9.0% |
| 50 mm or more | **21.6%** | **21.1%** | 15.1% |

The version on the site is then trained again on all the data.

### Tides

Many coastal places flood on dry days when the sea is high (*rob*). From 2015 to July 2026, flood news on dry days near the coast was about 6 times as common at the highest tides (about 2% of days) as at the lowest (0.3%).

- **The full moon is not enough.** Around Jakarta Utara and Medan, dry-day floods came near full and new moon. In Semarang and Demak they did not, because the tide there follows another rhythm.
- **So the tide is calculated for each coast.** Sea levels were available only for 2026. `pipeline/tides.py` finds the strength of twelve known tidal cycles in that year, and they give the tide on any date. On nine coasts checked with months it had not seen, it matched the real sea level (correlation 0.92 to 0.99).
- **It is still too low on dry coastal days:** at the highest tides it predicted 1.5%, and 2.7% happened. Storm waves, broken dikes and sinking land are not in the model.
- **The coast is the outer edge of all regencies joined together.** The first version counted every border that no neighbour shared. Cities inside a regency, like Kota Malang, and places around lakes, like Toba, then looked coastal. Fixing it took the tide away from 20 regencies, corrected the distance for others and changed no chance by more than 1.3 percentage points. Land borders with Malaysia, Papua New Guinea and Timor-Leste are left out too, using Natural Earth.
- **The site mentions the tide only** within 10 km of the sea, and only where it raises the chance.

The two additions were chosen on 2024, not on the test period.

Boosted trees were not better in an early comparison on 2024, so the simpler model won.

**A data fault found on the way:** NASA's "corrected" rain climbs from 6 mm a day in 2020 to 128 mm a day in 2026 near Singapore. It made the model predict 63% for days when only 11% flooded, mostly around Batam. Plain satellite rain (IMERG) replaced it.

## Limits

- **It learns from news, not water.** A flood nobody wrote about counts as no flood. Groundsource was extracted by AI and has errors.
- **It covers a whole regency.** It cannot tell one street from another.
- **The test period was looked at more than once,** because the rain fault was found there.
- **It uses the rain that fell that day.** It answers "if it rains this much", and does not forecast.

# False-report model

PetaBencana's archive mixes real flood reports with drills, tests and jokes. In 2023–2024, only 1 of 150 randomly chosen Jakarta reports clearly described a real flood. Outside Jakarta, the model rejects over 9 in 10. It decides which PetaBencana reports the site can show. Qlue and Detik reports are not screened by it.

## Results

| | Old keyword rule | Model |
|---|---|---|
| **Fresh random test in Jakarta, 212 reports:** mistakes | 28 | **5** |
| Kept reports that are real | 75% | **97%** |
| Real reports found | 80% | **95%** |
| **Fresh test outside Jakarta, 86 borderline reports:** mistakes | 18 | **8** |
| Kept reports that are real | 85% | **92%** |
| Real reports found | 85% | **95%** |
| **2023 onwards, 590 harder reports, cross-validated:** mistakes | 101 | **51** |
| Kept reports that are real | 67% | **83%** |
| Real reports found | 95% | 93% |
| **Match with BPBD's record, 2018–2025** (rank correlation, first version, Jakarta) | 0.38 | **0.49** |

The test outside Jakarta was drawn only from reports an earlier version gave a chance of at least 20%. The rest, over 9 in 10, were spot-checked with 70 random reports, and nearly all were clearly drills.

BPBD's record was never used to train or choose the model, so the last row is an independent check.

## How it works

A logistic regression on 19 numbers. The strongest clues against a report are many drill-like reports that day, drill words such as "HKB" or "trainer", and many reports from the same spot. The strongest clues for it are everyday words that Qlue and Detik reports also use, rain, and a known place name. Entries with only an office and a name, such as "BPBD Kota Bontang", count against it.

- **Boosted trees were not clearly better,** so the simpler model won. It is one weighted sum, and the weekly job runs it with no extra packages.
- **Names stay out.** The model stores no report text and no names. `labels.csv` holds only report ids and labels.
- **Near-copies stay together.** Reports from the same day or with the same text never sit in both training and checking.

## Train it again

```powershell
pip install -r ml/requirements.txt
```
```powershell
python ml/train.py; if ($?) { python pipeline/build.py }
```

## Limits

- **One labeller.** Claude labelled all 1,390 reports from their text, date and rainfall. Nobody has checked them yet. 202 were too vague and are not used.
- **The fresh test was scored more than once.** The first version made 3 mistakes, the second 5, and this one, trained on reports from all of Indonesia, 4 or 5.
- **Results move by about one mistake.** Training always repeats exactly on the same files, but `fetch.py` downloads the rain history again each week, and small revisions shift borderline reports. No test report was ever used for training.
- **The fresh test has few recent floods:** five from 2023 onwards. The 2023 row is the better guide for new reports.
- **The 2023 row can be optimistic.** Some word lists were written after reading those reports.
- **New kinds of drill can slip through.** Label a new sample about once a year.
