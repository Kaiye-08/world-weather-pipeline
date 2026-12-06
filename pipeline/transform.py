"""Turn raw API JSON into one clean, typed DataFrame."""
import pandas as pd

COLUMNS = ["city", "ts", "temperature_c", "humidity_pct", "wind_kmh", "pm2_5", "ingested_at"]

# Physically plausible ranges; anything outside becomes NaN, not a crash.
VALID_RANGES = {
    "temperature_c": (-90, 60),
    "humidity_pct": (0, 100),
    "wind_kmh": (0, 400),
    "pm2_5": (0, 2000),
}


def city_frame(city: str, weather: dict, air: dict) -> pd.DataFrame:
    w = pd.DataFrame(weather["hourly"]).rename(columns={
        "time": "ts",
        "temperature_2m": "temperature_c",
        "relative_humidity_2m": "humidity_pct",
        "wind_speed_10m": "wind_kmh",
    })
    a = pd.DataFrame(air["hourly"]).rename(columns={"time": "ts"})
    df = w.merge(a, on="ts", how="left")
    df.insert(0, "city", city)
    return df


def clean(frames: list[pd.DataFrame], now: pd.Timestamp) -> pd.DataFrame:
    """Combine city frames, drop forecast hours, validate, dedupe."""
    if not frames:
        return pd.DataFrame(columns=COLUMNS)

    df = pd.concat(frames, ignore_index=True)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)

    # Past/current hours only: the API also returns forecast hours today.
    df = df[df["ts"] <= now.floor("h")].copy()

    for col, (lo, hi) in VALID_RANGES.items():
        s = pd.to_numeric(df[col], errors="coerce").astype("float64")
        df[col] = s.where(s.between(lo, hi))

    df = df.drop_duplicates(subset=["city", "ts"], keep="last")
    df["ingested_at"] = now
    return df.sort_values(["city", "ts"]).reset_index(drop=True)[COLUMNS]
