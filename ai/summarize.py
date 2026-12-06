"""Daily plain-English summary.

1. build_facts(): reduce the data to a small JSON of verified numbers.
2. summarize(): ask Claude to write the briefing from ONLY those facts
   (if ANTHROPIC_API_KEY is set), otherwise / on any failure use a
   deterministic template. The dashboard never breaks because an API did.
"""
import json
import logging
import os

import pandas as pd
import requests

log = logging.getLogger(__name__)

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-sonnet-5-5"  # override with SUMMARY_MODEL

LABELS = {
    "temperature_c": ("temperature", "°C"),
    "humidity_pct": ("humidity", "%"),
    "wind_kmh": ("wind speed", "km/h"),
    "pm2_5": ("PM2.5", "µg/m³"),
}
METRICS = list(LABELS)

SYSTEM_PROMPT = (
    "You write a short daily briefing on weather and air quality for a set of cities around the world. "
    "Use ONLY the numbers in the JSON the user provides; never invent or estimate values. "
    "Write 3-5 plain sentences: the main highlights (warmest and coolest city, most polluted city), "
    "then any anomalies, explaining in plain words that they are statistical outliers "
    "versus each city's recent readings. Do not speculate about causes. No headings or bullets."
)


def _r(x):
    return None if pd.isna(x) else round(float(x), 1)


def _last_valid(s: pd.Series):
    s = s.dropna()
    return _r(s.iloc[-1]) if len(s) else None


def build_facts(obs: pd.DataFrame, anomalies: pd.DataFrame, window_hours: int = 24) -> dict:
    if obs.empty:
        return {"cities": []}
    last_ts = obs["ts"].max()
    cutoff = last_ts - pd.Timedelta(hours=window_hours)
    win = obs[obs["ts"] > cutoff]

    cities = []
    for city, g in win.sort_values("ts").groupby("city"):
        cities.append({
            "city": city,
            "latest": {m: _last_valid(g[m]) for m in METRICS},
            "avg_24h": {m: _r(g[m].mean()) for m in METRICS},
            "temp_range_24h": [_r(g["temperature_c"].min()), _r(g["temperature_c"].max())],
            "peak_pm2_5_24h": _r(g["pm2_5"].max()),
        })

    ranking = sorted(
        ({"city": c["city"], "avg_pm2_5": c["avg_24h"]["pm2_5"]} for c in cities
         if c["avg_24h"]["pm2_5"] is not None),
        key=lambda x: x["avg_pm2_5"], reverse=True)

    an = anomalies[anomalies["ts"] > cutoff] if not anomalies.empty else anomalies
    top = []
    if not an.empty:
        an = an.assign(abs_z=an["zscore"].abs()).sort_values("abs_z", ascending=False)
        top = [{"city": r.city, "time_utc": r.ts.strftime("%d %b %H:%M"), "metric": r.metric,
                "value": _r(r.value), "zscore": _r(r.zscore)} for r in an.head(15).itertuples()]

    return {
        "as_of": last_ts.strftime("%Y-%m-%d %H:%M:%S"),
        "window_hours": window_hours,
        "cities": cities,
        "pm25_ranking": ranking,
        "anomaly_total": int(len(an)),
        "anomalies": top,
    }


def template_summary(facts: dict) -> str:
    cities = facts.get("cities", [])
    if not cities:
        return "No data is available yet."
    parts = []
    temps = [c for c in cities if c["avg_24h"]["temperature_c"] is not None]
    if temps:
        hot = max(temps, key=lambda c: c["avg_24h"]["temperature_c"])
        cold = min(temps, key=lambda c: c["avg_24h"]["temperature_c"])
        msg = (f"Over the last {facts['window_hours']} hours, {hot['city']} was the warmest city "
               f"at an average of {hot['avg_24h']['temperature_c']} °C")
        if cold["city"] != hot["city"]:
            msg += f", while {cold['city']} was the coolest at {cold['avg_24h']['temperature_c']} °C"
        parts.append(msg + ".")
    rank = facts.get("pm25_ranking", [])
    if rank:
        s = f"{rank[0]['city']} had the highest average PM2.5 ({rank[0]['avg_pm2_5']} µg/m³)"
        if len(rank) > 1:
            s += f", while {rank[-1]['city']} had the lowest ({rank[-1]['avg_pm2_5']} µg/m³)"
        parts.append(s + ".")
    n = facts.get("anomaly_total", 0)
    if n == 0:
        parts.append("No statistical anomalies were detected.")
    else:
        a = facts["anomalies"][0]
        label, unit = LABELS[a["metric"]]
        parts.append(f"{n} anomalous reading{'s' if n != 1 else ''} {'were' if n != 1 else 'was'} flagged; "
                     f"the strongest was {label} in {a['city']} at {a['value']} {unit} "
                     f"({a['zscore']:+.1f} standard deviations from its recent baseline, {a['time_utc']} UTC).")
    return " ".join(parts)


def llm_summary(facts: dict, api_key: str, model: str) -> str:
    r = requests.post(
        API_URL,
        headers={"x-api-key": api_key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={"model": model, "max_tokens": 400, "system": SYSTEM_PROMPT,
              "messages": [{"role": "user", "content": json.dumps(facts)}]},
        timeout=30,
    )
    r.raise_for_status()
    text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text").strip()
    if not text:
        raise ValueError("Empty LLM response")
    return text


def summarize(facts: dict) -> tuple[str, str]:
    """Return (text, source). source is the model name or 'template'."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key and facts.get("cities"):
        model = os.environ.get("SUMMARY_MODEL", DEFAULT_MODEL)
        try:
            return llm_summary(facts, key, model), model
        except Exception as e:  # network, auth, quota, bad response...
            log.warning("LLM summary failed (%s); using template", e)
    return template_summary(facts), "template"
