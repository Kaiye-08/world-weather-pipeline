import pandas as pd
from ai.anomalies import detect


def frame(n=60, spike_at=None, spike_val=40.0):
    ts = pd.date_range("2026-12-01", periods=n, freq="h", tz="UTC")
    temp = [20.0 + (0.1 if i % 2 else -0.1) for i in range(n)]
    if spike_at is not None:
        temp[spike_at] = spike_val
    return pd.DataFrame({"city": "Nagpur", "ts": ts, "temperature_c": temp,
                         "humidity_pct": 50.0, "wind_kmh": 8.0, "pm2_5": 40.0})


def test_spike_is_flagged():
    res = detect(frame(spike_at=50))
    assert len(res) == 1
    r = res.iloc[0]
    assert r.metric == "temperature_c" and r.value == 40.0 and r.zscore > 3


def test_flat_series_has_no_anomalies():
    assert detect(frame()).empty


def test_too_little_history_is_skipped():
    assert detect(frame(n=8, spike_at=6)).empty
