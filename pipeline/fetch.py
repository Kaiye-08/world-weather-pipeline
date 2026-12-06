"""Fetch raw hourly data from Open-Meteo (no API key needed)."""
import time

import requests

from .config import AIR_URL, AIR_VARS, PAST_DAYS, WEATHER_URL, WEATHER_VARS


def _get(url: str, params: dict, retries: int = 3) -> dict:
    last_err = None
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, timeout=20)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            last_err = e
            time.sleep(2 ** attempt)  # 1s, 2s, 4s
    raise RuntimeError(f"Request failed after {retries} tries: {url}") from last_err


def fetch_city(lat: float, lon: float) -> tuple[dict, dict]:
    """Return (weather_json, air_quality_json) for one location."""
    base = {
        "latitude": lat,
        "longitude": lon,
        "timezone": "UTC",
        "past_days": PAST_DAYS,
        "forecast_days": 1,
    }
    weather = _get(WEATHER_URL, {**base, "hourly": WEATHER_VARS})
    air = _get(AIR_URL, {**base, "hourly": AIR_VARS})
    return weather, air
