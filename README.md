# Banjir nggak?

**Live site: [banjir-nggak.whiteeorangee.com](https://banjir-nggak.whiteeorangee.com)**

[![Watch the 72-second tour](docs/film.jpg)](https://celi-07.github.io/portfolio/#/item/banjir-nggak)

[Watch the 72-second tour](https://celi-07.github.io/portfolio/#/item/banjir-nggak)

Search any address in Indonesia. See how often flooding has been recorded there, and how likely a flood is when it rains.

- **Floods in the news:** 122,352 across 509 regencies and cities plus Jakarta, January 2017 to July 2026, from Google's Groundsource.
- **Official record:** 3,812 flood events per kelurahan and year in Jakarta, 2018–2025, from BPBD DKI Jakarta.
- **Resident reports:** about 9,800 exact spots, depths, photos and posts from PetaBencana.id, Qlue and Detik.
- **Posts from visitors:** shown as evidence after a check. They never change the flood count.

| Folder | What it does | Built with |
|---|---|---|
| `pipeline/` | Downloads, cleans and checks the data | Python, no packages needed |
| `ml/` | Trains and tests the false-report model and the flood-risk model | Python, scikit-learn |
| `api/` | Search, flood history, evidence, posts | Java 17, Spring Boot, PostgreSQL |
| `web/` | Map and pages in Indonesian and English | Angular, TypeScript, Leaflet |

## Run it

You need Java 17 and Node 24. Use two terminals. In the first:

```powershell
cd api; .\mvnw.cmd spring-boot:run
```

In the second:

```powershell
cd web; npm install; npm start
```

Open http://localhost:4200. The API stores its data in `api/.local`, so no database setup is needed. If the API will not start after being closed by force, delete that folder. It is rebuilt from the dataset, but posts sent to your local copy are lost. To use PostgreSQL instead, run `docker compose up --build`.

To review posts, set `ADMIN_TOKEN` before starting the API, then open http://localhost:4200/review.

## Test it

```powershell
cd api; .\mvnw.cmd test
```
```powershell
cd web; npx ng test --watch=false
```
```powershell
cd pipeline; python -m unittest
```
```powershell
cd ml; python -m unittest
```

The API tests run on both H2 and a real PostgreSQL.

## Format it

```powershell
cd api; .\mvnw.cmd spotless:apply
```
```powershell
cd web; npx prettier --write src worker.js
```
```powershell
pip install ruff; ruff format; ruff check
```

## Update the data

`.github/workflows/weekly-data.yml` does this every Monday. By hand:

```powershell
python pipeline/fetch.py; if ($?) { python pipeline/build.py }
```

BPBD's server refuses connections from GitHub, so the weekly job keeps the last official counts and refreshes the rest. To refresh those counts too, run `fetch.py` and `build.py` on your own computer and commit `data/processed`.

The server also often cuts downloads short, so a file is saved only if it is complete. `build.py` then refuses to replace the data if a year disappears, official events for a year drop by more than 10%, or reports drop by more than 5%.

The raw files take about 100 MB in `data/raw` and are not committed. The app only needs `data/processed`, which is about 4 MB.

## National data

The news floods, regency borders and NASA rain are prepared by `pipeline/national.py`, and the sea tides by `pipeline/tides.py`. They write three small files to `data/base`.

**The weekly job looks for a new version of Groundsource.** Google publishes one only now and then (February and November 2026 so far), so in most weeks nothing changes here. When the file is new, the job prepares the floods again, retrains with `ml/risk.py` and builds the site's data from the result.

Nobody watches that run, so it stops if something looks wrong:

- The download is damaged, a year lost more than 20% of its floods, or the floods end earlier than before.
- The new model is clearly worse (AUC down by more than 0.02), or what it predicts for a rain band is more than twice, or less than half, of what happened.
- A chance for any city moves by more than 25 percentage points.

The site then keeps the last model, the resident reports are still updated, and GitHub sends an email. It tries again the next week.

**A large change by Google is meant to stop here.** From February to November 2026 it renamed columns and removed about 60% of the floods, which moved chances by up to 23 points. If you have looked at such a version and want it, start **Weekly data** in GitHub Actions and tick *accept*. Renamed columns need a change in `national.py`.

To retrain without a new version, start **Weekly data** in GitHub Actions and tick *retrain*. By hand, with `--force` after `national.py` and `risk.py` to accept a refused version:

```powershell
pip install -r ml/requirements.txt
```
```powershell
python pipeline/national.py; if ($?) { python pipeline/tides.py }; if ($?) { python ml/risk.py }; if ($?) { python pipeline/build.py }
```

It downloads about 470 MB to `data/raw/national`, which you can delete afterwards. Tides are only fetched for stretches of coast that are not in `data/base/tides.json.gz` yet. On Windows, keep the project in a short path, because the packages it needs fail to load from very long ones.

Housing estates and landmarks for the search come from `pipeline/places.py`, also run by hand (`pip install duckdb`). It keeps about 30,000 of Overture's 2.3 million Indonesian places: names that several records confirm or that clearly say they are a housing estate, without people's own homes and businesses.

BNPB's national database (DIBI) is not used. Its site says its content may not be used to train AI models.

## How the data is cleaned

PetaBencana's archive contains many drills and tests. These reports are left out:

- **Reports the model does not believe.** It is a small machine learning model, described in [ml/README.md](ml/README.md).
- **Reports from dry days** in that area, with under 5 mm of rain that day and the day before.
- **Reports outside Indonesia's land.**

Report text is never published, because it can contain names.

## Settings for the API

| Variable | Meaning |
|---|---|
| `DATABASE_URL`, `DATABASE_USER`, `DATABASE_PASSWORD` | PostgreSQL. Without them, a local H2 file is used |
| `DATA_DIR` | Folder with `dataset.json.gz` and `map.bin` |
| `ADMIN_TOKEN` | Password for `/review`. Empty turns reviewing off |
| `ALLOWED_ORIGINS` | Only needed if the site calls the API from another domain |
| `DATABASE_SCHEMA` | PostgreSQL schema for the tables. Use one that is not `public` on Supabase |
| `VISITOR_HEADER` | Header in which the proxy puts the visitor's address, for rate limits. `web/worker.js` sends `X-Visitor` |

## Deploying

The site runs on Cloudflare Workers and the API on Vercel, both on free plans.

1. **API:** in Vercel, import this repository. It finds the `Dockerfile` in the project root. Set `PORT=8080`, `VISITOR_HEADER=X-Visitor` and a long random `ADMIN_TOKEN`.
2. **Site:** check `API_ORIGIN` in `web/wrangler.jsonc`, then run this in `web`:

```powershell
npx ng build; if ($?) { npx wrangler deploy }
```

Vercel stops the API after 5 quiet minutes. The image holds a filled database and an archive of loaded classes, so it starts again in about 4 seconds, and opening the site wakes it.

**Posts from visitors need a real database.** Without `DATABASE_URL` the API uses its built-in one, which is lost whenever it stops, so the site says that sending posts is closed. On Supabase, use the *session pooler* (`jdbc:postgresql://HOST:5432/postgres?sslmode=require`) and `DATABASE_SCHEMA=banjir`.

The weekly data commit makes Vercel build the API again.

## Limits

- Outside Jakarta, a count is the number of days with flood news anywhere in the regency. Places with more news coverage look worse.
- News floods were extracted by AI, so places and dates can be wrong. They have no link to the article, so the site offers a news search instead.
- The flood chance is for news of a flood anywhere in the regency or city, not for one home. It is not an early warning.
- Official counts cover a whole kelurahan and a whole year, not a street or a date.
- No reports does not mean no floods. The site never calls a place safe.
- BPBD's licence is not stated. Ask through its [data request form](https://bpbd.jakarta.go.id/permohonan-data) before a public launch.
- Groundsource is CC BY 4.0 and the regency borders are CC BY 3.0 IGO. Both need credit, and so do the tides (Open-Meteo, CC BY 4.0, from Copernicus Marine). The land borders with other countries are from Natural Earth (public domain).
- PetaBencana's data is CC BY-NC 4.0: credit it, and do not use it commercially.
- Address search uses the public Nominatim and Photon servers, which suit light use only.
- Housing estates come from [Overture Maps](https://overturemaps.org/) (CDLA Permissive 2.0 and Apache 2.0). People placed many of them by hand, so a pin can be wrong.

Not affiliated with BPBD, PetaBencana, Google, NASA or any government.
