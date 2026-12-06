"""Rolling z-score anomaly detection.

Each reading is compared with the preceding `window` hours of the same city
and metric (the reading itself is excluded from its own baseline via shift).
A per-metric minimum std stops tiny wiggles on very stable series from being
flagged as extreme.
"""
import pandas as pd

METRICS = ["temperature_c", "humidity_pct", "wind_kmh", "pm2_5"]
MIN_STD = {"temperature_c": 0.5, "humidity_pct": 2.0, "wind_kmh": 1.0, "pm2_5": 2.0}
OUT_COLS = ["city", "ts", "metric", "value", "zscore"]


def detect(df: pd.DataFrame, window: int = 48, min_periods: int = 12,
           threshold: float = 3.0) -> pd.DataFrame:
    out = []
    for city, g in df.sort_values("ts").groupby("city"):
        g = g.drop_duplicates("ts").set_index("ts")
        for metric in METRICS:
            s = g[metric].astype("float64")
            base = s.shift(1).rolling(window, min_periods=min_periods)
            std = base.std().clip(lower=MIN_STD[metric])  # NaN stays NaN -> skipped
            z = (s - base.mean()) / std
            for ts, zv in z[z.abs() >= threshold].dropna().items():
                out.append({"city": city, "ts": ts, "metric": metric,
                            "value": float(s[ts]), "zscore": float(zv)})
    res = pd.DataFrame(out, columns=OUT_COLS)
    return res.sort_values(["ts", "city", "metric"]).reset_index(drop=True) if not res.empty else res
