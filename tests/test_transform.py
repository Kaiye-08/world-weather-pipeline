import pandas as pd
from pipeline.transform import COLUMNS, city_frame, clean

NOW = pd.Timestamp("2026-12-04 10:30", tz="UTC")


def payloads(hours, temps, hums, winds, pms):
    w = {"hourly": {"time": hours, "temperature_2m": temps,
                    "relative_humidity_2m": hums, "wind_speed_10m": winds}}
    a = {"hourly": {"time": hours, "pm2_5": pms}}
    return w, a


def test_drops_forecast_hours_and_keeps_schema():
    hours = ["2026-12-04T09:00", "2026-12-04T10:00", "2026-12-04T11:00"]
    w, a = payloads(hours, [20, 21, 22], [50, 51, 52], [5, 6, 7], [30, 31, 32])
    df = clean([city_frame("Nagpur", w, a)], NOW)
    assert list(df.columns) == COLUMNS
    assert len(df) == 2  # 11:00 is in the future
    assert df["ts"].max() == pd.Timestamp("2026-12-04 10:00", tz="UTC")


def test_invalid_values_become_null():
    hours = ["2026-12-04T08:00", "2026-12-04T09:00"]
    w, a = payloads(hours, [20, 999], [50, 150], [5, -3], [30, None])
    df = clean([city_frame("Delhi", w, a)], NOW)
    bad = df.iloc[1]
    assert pd.isna(bad.temperature_c) and pd.isna(bad.humidity_pct)
    assert pd.isna(bad.wind_kmh) and pd.isna(bad.pm2_5)
    assert df.iloc[0].temperature_c == 20


def test_dedupes_city_ts():
    hours = ["2026-12-04T08:00", "2026-12-04T08:00"]
    w, a = payloads(hours, [20, 21], [50, 51], [5, 6], [30, 31])
    df = clean([city_frame("Mumbai", w, a)], NOW)
    assert len(df) == 1


def test_empty_input():
    assert clean([], NOW).empty
