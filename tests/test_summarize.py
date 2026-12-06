import os
from unittest.mock import MagicMock, patch

import pandas as pd
from ai import summarize as S

T = pd.Timestamp("2026-12-04 10:00", tz="UTC")


def sample():
    hours = pd.date_range(end=T, periods=30, freq="h")
    rows = []
    for city, temp, pm in [("Nagpur", 30, 60), ("Delhi", 20, 200)]:
        for h in hours:
            rows.append({"city": city, "ts": h, "temperature_c": temp, "humidity_pct": 50.0,
                         "wind_kmh": 5.0, "pm2_5": pm})
    obs = pd.DataFrame(rows)
    an = pd.DataFrame([{"city": "Delhi", "ts": T, "metric": "pm2_5", "value": 450.0, "zscore": 6.2}])
    return obs, an


def test_facts_and_template():
    obs, an = sample()
    facts = S.build_facts(obs, an)
    assert facts["pm25_ranking"][0]["city"] == "Delhi"
    assert facts["anomaly_total"] == 1
    text = S.template_summary(facts)
    assert "Nagpur was the warmest" in text and "Delhi had the highest" in text and "450.0" in text


def test_no_key_uses_template():
    obs, an = sample()
    with patch.dict(os.environ, {}, clear=True):
        text, source = S.summarize(S.build_facts(obs, an))
    assert source == "template" and text


def test_llm_success_and_fallback():
    obs, an = sample()
    facts = S.build_facts(obs, an)
    ok = MagicMock()
    ok.json.return_value = {"content": [{"type": "text", "text": "Delhi air was worst."}]}
    with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k", "SUMMARY_MODEL": "m"}), \
         patch("ai.summarize.requests.post", return_value=ok) as post:
        text, source = S.summarize(facts)
        assert (text, source) == ("Delhi air was worst.", "m")
        assert post.call_args.kwargs["headers"]["x-api-key"] == "k"
    with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}), \
         patch("ai.summarize.requests.post", side_effect=RuntimeError("boom")):
        text, source = S.summarize(facts)
        assert source == "template"
