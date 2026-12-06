-- Timestamps are stored as UTC text 'YYYY-MM-DD HH:MM:SS' so SQLite's
-- date()/datetime() functions work on them directly.

CREATE TABLE IF NOT EXISTS observations (
    city          TEXT NOT NULL,
    ts            TEXT NOT NULL,
    temperature_c REAL,
    humidity_pct  REAL,
    wind_kmh      REAL,
    pm2_5         REAL,
    ingested_at   TEXT,
    PRIMARY KEY (city, ts)
);

CREATE TABLE IF NOT EXISTS anomalies (
    city   TEXT NOT NULL,
    ts     TEXT NOT NULL,
    metric TEXT NOT NULL,
    value  REAL,
    zscore REAL,
    PRIMARY KEY (city, ts, metric)
);

CREATE TABLE IF NOT EXISTS summaries (
    day          TEXT PRIMARY KEY,
    text         TEXT NOT NULL,
    source       TEXT NOT NULL,   -- model name, or 'template' for the fallback
    generated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_obs_ts ON observations (ts);
