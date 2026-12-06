"""Ingest -> upsert to SQLite -> detect anomalies -> write daily summary.

    python -m pipeline.run [--db data/weather.db] [--skip-summary]
"""
import argparse
import logging
import os
import sys

import pandas as pd

from ai.anomalies import detect
from ai.summarize import build_facts, summarize
from . import db
from .config import CITIES, RETENTION_DAYS
from .fetch import fetch_city
from .transform import city_frame, clean

log = logging.getLogger("pipeline")


def ingest(now: pd.Timestamp) -> tuple[pd.DataFrame, list[str]]:
    frames, failed = [], []
    for city, (lat, lon) in CITIES.items():
        try:
            weather, air = fetch_city(lat, lon)
            frames.append(city_frame(city, weather, air))
        except Exception:
            log.exception("Failed city: %s", city)  # one bad city shouldn't sink the run
            failed.append(city)
    return clean(frames, now), failed


def post_process(conn, skip_summary: bool = False) -> dict:
    """Anomaly detection + summary over what's in the DB. Shared with seed_demo."""
    obs = db.read_observations(conn, days=14)
    an = detect(obs)
    db.upsert_anomalies(conn, an)
    result = {"anomalies": len(an), "summary_source": None}
    if not skip_summary and not obs.empty:
        facts = build_facts(obs, an)
        text, source = summarize(facts)
        db.upsert_summary(conn, facts["as_of"][:10], text, source,
                          pd.Timestamp.now(tz="UTC").strftime(db.TS_FMT))
        result["summary_source"] = source
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("WEATHER_DB", str(db.ROOT / "data" / "weather.db")))
    ap.add_argument("--skip-summary", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    now = pd.Timestamp.now(tz="UTC")
    df, failed = ingest(now)
    if df.empty:
        log.error("No data ingested (failed: %s)", failed)
        return 1  # non-zero exit makes the GitHub Actions run show as failed

    conn = db.connect(args.db)
    n = db.upsert_observations(conn, df)
    pruned = db.prune_old(conn, RETENTION_DAYS)
    result = post_process(conn, args.skip_summary)
    result["pruned_rows"] = pruned
    log.info("Done: %d rows upserted, failed cities: %s, %s", n, failed or "none", result)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
