# World Weather & Air Quality: Data Pipeline + Dashboard

A scheduled data pipeline that pulls hourly weather and air-quality data for six Indian
cities, stores it in SQL, flags anomalies, writes a daily AI summary, and serves it all
in a Streamlit dashboard. **No cloud account needed beyond GitHub.**

```
GitHub Actions cron (every 6h)
   └─ pipeline/run.py
        ├─ fetch   Open-Meteo weather + air-quality APIs (no key)
        ├─ clean   pandas: typed, range-validated, de-duplicated, forecast hours dropped
        ├─ store   SQLite (data/weather.db), idempotent upserts, committed back to the repo
        ├─ detect  rolling z-score anomalies per city and metric
        └─ summarise  Claude writes a briefing from verified facts (template fallback)
                   │
Streamlit Community Cloud ── dashboard/app.py reads the DB through named SQL queries
```

## Link
https://world-weather-pipeline-n2xwasntuwvs6vycjdewmc.streamlit.app/

## Quick start

```bash
pip install -r requirements-dev.txt

# 1. Preview with synthetic data (no network needed)
python -m pipeline.seed_demo
WEATHER_DB=data/demo.db streamlit run dashboard/app.py     # Windows: set WEATHER_DB=data/demo.db

# 2. Real data
python -m pipeline.run
streamlit run dashboard/app.py

# 3. Tests
pytest
```

Optional: `export ANTHROPIC_API_KEY=...` to get an LLM-written summary instead of the
template one (model configurable via `SUMMARY_MODEL`).

## Deploy (free)

1. Push this repo to GitHub (public or private).
2. *(Optional)* Repo → Settings → Secrets → Actions → add `ANTHROPIC_API_KEY`.
3. Actions tab → **ingest** → *Run workflow* once to create `data/weather.db`.
   After that it runs every 6 hours.
4. [share.streamlit.io](https://share.streamlit.io) → New app → pick the repo →
   main file `dashboard/app.py`. It redeploys when the Action pushes new data.

## Design decisions

- **Idempotent by design.** Every run re-fetches the last 2 days and upserts on
  `(city, ts)`. Reruns, overlaps, and missed schedules can't create duplicates or gaps.
- **Upserts never erase good data.** A later fetch missing a value (air-quality lag) keeps
  the existing one (`COALESCE`).
- **Forecast hours are discarded**, so predictions are never stored as observations.
- **Bad data degrades gracefully.** Out-of-range values become NULL; one failing city
  doesn't stop the others; if *everything* fails the job exits non-zero and Actions shows red.
- **The LLM never sees raw data and never does arithmetic.** It gets a small JSON of
  computed facts and is told to use only those numbers. If the API is down or no key is
  set, a deterministic template writes the summary, so the dashboard never breaks.
- **Anomaly detection is deliberately simple and explainable.** Each reading is compared
  with the previous 48h for that city and metric; a per-metric minimum std avoids flagging
  noise on very stable series.
- **SQL lives in `sql/queries.sql`** as named queries (window functions, `RANK()`, joins),
  shared by the dashboard and tests, and visible in the app's "SQL behind this" expander.
- **Retention.** Rows older than 120 days are pruned each run, so the committed SQLite file stays a few MB.
- **Why every 6 hours, not hourly?** The Action commits the SQLite file. Fewer commits
  keep the repo small, and nothing is lost because each run backfills 2 days.

## Layout

```
pipeline/   config, fetch, transform, db (SQLite), run (entrypoint), seed_demo
ai/         anomalies.py, summarize.py
sql/        schema.sql, queries.sql
dashboard/  app.py
tests/      transform, db, anomalies, summarize, end-to-end
.github/    workflows/ingest.yml
```

## Notes

- GitHub pauses scheduled workflows on repos with no activity for ~60 days; re-enable
  from the Actions tab if that happens.
- Add or remove cities in `pipeline/config.py` (name -> lat, lon); nothing else needs to change.
- To swap SQLite for Postgres (Supabase/Neon), only `pipeline/db.py` needs to change.
- Data: [Open-Meteo](https://open-meteo.com) (free for non-commercial use, attribution requested).
