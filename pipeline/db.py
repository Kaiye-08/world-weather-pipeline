"""SQLite access: schema, idempotent upserts, named-query loader."""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "sql" / "schema.sql"
QUERIES_PATH = ROOT / "sql" / "queries.sql"
TS_FMT = "%Y-%m-%d %H:%M:%S"

OBS_COLS = ["city", "ts", "temperature_c", "humidity_pct", "wind_kmh", "pm2_5", "ingested_at"]
VALUE_COLS = ["temperature_c", "humidity_pct", "wind_kmh", "pm2_5"]


def connect(path) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA_PATH.read_text())
    return conn


def _clean(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    return float(v) if not isinstance(v, str) else v


def _rows(df: pd.DataFrame, cols: list[str]) -> list[tuple]:
    return [tuple(_clean(v) for v in r) for r in df[cols].itertuples(index=False, name=None)]


def upsert_observations(conn, df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    d = df.copy()
    d["ts"] = d["ts"].dt.strftime(TS_FMT)
    d["ingested_at"] = d["ingested_at"].dt.strftime(TS_FMT)
    # COALESCE: a later fetch with a missing value (e.g. air-quality lag)
    # must not wipe out a value we already have.
    sets = ", ".join(f"{c} = COALESCE(excluded.{c}, observations.{c})" for c in VALUE_COLS)
    conn.executemany(
        f"""INSERT INTO observations ({", ".join(OBS_COLS)}) VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(city, ts) DO UPDATE SET {sets}, ingested_at = excluded.ingested_at""",
        _rows(d, OBS_COLS),
    )
    conn.commit()
    return len(d)


def upsert_anomalies(conn, df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    d = df.copy()
    d["ts"] = d["ts"].dt.strftime(TS_FMT)
    conn.executemany(
        """INSERT INTO anomalies (city, ts, metric, value, zscore) VALUES (?,?,?,?,?)
           ON CONFLICT(city, ts, metric) DO UPDATE SET value = excluded.value, zscore = excluded.zscore""",
        _rows(d, ["city", "ts", "metric", "value", "zscore"]),
    )
    conn.commit()
    return len(d)


def upsert_summary(conn, day: str, text: str, source: str, generated_at: str) -> None:
    conn.execute(
        """INSERT INTO summaries (day, text, source, generated_at) VALUES (?,?,?,?)
           ON CONFLICT(day) DO UPDATE SET text = excluded.text, source = excluded.source,
                                          generated_at = excluded.generated_at""",
        (day, text, source, generated_at),
    )
    conn.commit()


def read_observations(conn, days: int | None = None) -> pd.DataFrame:
    sql = f"SELECT {', '.join(OBS_COLS[:-1])} FROM observations"
    params: tuple = ()
    if days is not None:
        sql += " WHERE ts >= datetime((SELECT MAX(ts) FROM observations), ?)"
        params = (f"-{int(days)} days",)
    df = pd.read_sql_query(sql + " ORDER BY city, ts", conn, params=params)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df


def load_queries() -> dict[str, str]:
    queries: dict[str, str] = {}
    name, buf = None, []
    for line in QUERIES_PATH.read_text().splitlines():
        if line.startswith("-- name:"):
            if name:
                queries[name] = "\n".join(buf).strip()
            name, buf = line.split(":", 1)[1].strip(), []
        elif name:
            buf.append(line)
    if name:
        queries[name] = "\n".join(buf).strip()
    return queries


def query(conn, name: str, **params) -> pd.DataFrame:
    return pd.read_sql_query(load_queries()[name], conn, params=params or None)


def prune_old(conn, days: int) -> int:
    """Delete observations/anomalies older than `days` before the newest reading."""
    cutoff = "datetime((SELECT MAX(ts) FROM observations), ?)"
    arg = (f"-{int(days)} days",)
    n = conn.execute(f"DELETE FROM observations WHERE ts < {cutoff}", arg).rowcount
    conn.execute(f"DELETE FROM anomalies WHERE ts < {cutoff}", arg)
    conn.commit()
    if n:
        conn.execute("VACUUM")  # actually shrink the file we commit to git
    return n
