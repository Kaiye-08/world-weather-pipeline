import tempfile
from pathlib import Path

import pandas as pd
from pipeline import db
from pipeline.config import CITIES
from pipeline.run import post_process
from pipeline.seed_demo import make_demo


def test_seed_pipeline_and_every_query():
    now = pd.Timestamp("2026-12-04 10:30", tz="UTC")
    with tempfile.TemporaryDirectory() as d:
        conn = db.connect(Path(d) / "demo.db")
        db.upsert_observations(conn, make_demo(now))
        result = post_process(conn)
        assert result["summary_source"] == "template"
        assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == len(CITIES) * 168

        an = db.query(conn, "recent_anomalies")
        found = set(zip(an.city, an.metric))
        assert ("Delhi", "pm2_5") in found and ("Mumbai", "wind_kmh") in found

        params = {"series": {"city": "Delhi", "days": 3}, "pm25_rolling": {"city": "Delhi"}}
        for name in db.load_queries():
            df = db.query(conn, name, **params.get(name, {}))
            assert len(df) > 0, name

        rank = db.query(conn, "pm25_ranking_24h")
        assert rank.iloc[0].city == "Delhi" and rank.iloc[0]["rank"] == 1
        print(db.query(conn, "latest_summary").iloc[0].text)
