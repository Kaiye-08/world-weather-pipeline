"""Generate synthetic data so you can preview the dashboard before the first real run.

    python -m pipeline.seed_demo            # writes data/demo.db
    WEATHER_DB=data/demo.db streamlit run dashboard/app.py
"""
import argparse
import logging

import numpy as np
import pandas as pd

from . import db
from .config import CITIES
from .run import post_process

# city: (mean temp C, mean humidity %, mean PM2.5)
PROFILES = {
    "Nagpur": (27, 45, 70), "Delhi": (22, 60, 180), "Mumbai": (29, 70, 60),
    "Bengaluru": (24, 65, 35), "Chennai": (28, 75, 40), "Kolkata": (25, 72, 110),
}


def make_demo(now: pd.Timestamp, days: int = 7, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    hours = pd.date_range(end=now.floor("h"), periods=days * 24, freq="h", tz="UTC")
    h = hours.hour.to_numpy()
    n = len(hours)
    frames = []
    for city in CITIES:
        lat = CITIES[city][0]
        t, hum, pm = PROFILES.get(city, (30 - 0.45 * abs(lat), 60, 25))
        temp = t + 5 * np.sin(2 * np.pi * (h - 9) / 24) + rng.normal(0, 0.4, n)
        humid = np.clip(hum - 15 * np.sin(2 * np.pi * (h - 9) / 24) + rng.normal(0, 1.5, n), 5, 100)
        wind = np.abs(8 + 3 * np.sin(2 * np.pi * h / 24) + rng.normal(0, 1.5, n))
        pm25 = np.clip(pm * (1 + 0.3 * np.cos(2 * np.pi * (h - 8) / 24)) + rng.normal(0, pm * 0.05, n), 3, None)
        # injected events, all inside the last 24h
        if city == "Delhi":
            pm25[-8:-4] *= 3
        if city == "Mumbai":
            wind[-3] += 35
        if city == "Chennai":
            temp[-10] -= 9
        frames.append(pd.DataFrame({
            "city": city, "ts": hours, "temperature_c": temp.round(1), "humidity_pct": humid.round(0),
            "wind_kmh": wind.round(1), "pm2_5": pm25.round(1), "ingested_at": now,
        }))
    return pd.concat(frames, ignore_index=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(db.ROOT / "data" / "demo.db"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    from pathlib import Path
    Path(args.db).unlink(missing_ok=True)
    conn = db.connect(args.db)
    db.upsert_observations(conn, make_demo(pd.Timestamp.now(tz="UTC")))
    print(post_process(conn), "->", args.db)


if __name__ == "__main__":
    main()
