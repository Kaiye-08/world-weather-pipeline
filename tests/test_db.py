import tempfile
from pathlib import Path

import pandas as pd
from pipeline import db

T = pd.Timestamp("2026-12-04 10:00", tz="UTC")


def obs(pm=30.0, temp=20.0):
    return pd.DataFrame({"city": ["Nagpur"], "ts": [T], "temperature_c": [temp],
                         "humidity_pct": [50.0], "wind_kmh": [5.0], "pm2_5": [pm], "ingested_at": [T]})


def test_upsert_is_idempotent_and_coalesces():
    with tempfile.TemporaryDirectory() as d:
        conn = db.connect(Path(d) / "t.db")
        db.upsert_observations(conn, obs())
        db.upsert_observations(conn, obs())  # same data again -> still 1 row
        assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 1
        # later fetch has missing pm2_5 and a corrected temp: keep old pm, take new temp
        db.upsert_observations(conn, obs(pm=float("nan"), temp=21.5))
        pm, temp = conn.execute("SELECT pm2_5, temperature_c FROM observations").fetchone()
        assert pm == 30.0 and temp == 21.5


def test_all_named_queries_parse():
    qs = db.load_queries()
    assert {"cities", "latest_by_city", "daily_avg", "pm25_ranking_24h",
            "pm25_rolling", "series", "recent_anomalies", "latest_summary"} <= set(qs)


def test_prune_old_keeps_recent_rows():
    with tempfile.TemporaryDirectory() as d:
        conn = db.connect(Path(d) / "t.db")
        rows = pd.DataFrame({"city": "Nagpur",
                             "ts": [T - pd.Timedelta(days=200), T - pd.Timedelta(days=10), T],
                             "temperature_c": 20.0, "humidity_pct": 50.0, "wind_kmh": 5.0,
                             "pm2_5": 30.0, "ingested_at": T})
        db.upsert_observations(conn, rows)
        assert db.prune_old(conn, 120) == 1
        assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 2
