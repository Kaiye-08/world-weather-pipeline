-- Named queries used by the dashboard and tests.
-- Format: a "-- name: <id>" line starts each query.

-- name: cities
SELECT DISTINCT city FROM observations ORDER BY city;

-- name: latest_by_city
-- Most recent reading per city (join against a per-city MAX(ts)).
SELECT o.city, o.ts, o.temperature_c, o.humidity_pct, o.wind_kmh, o.pm2_5
FROM observations o
JOIN (SELECT city, MAX(ts) AS ts FROM observations GROUP BY city) m
  ON o.city = m.city AND o.ts = m.ts
ORDER BY o.city;

-- name: daily_avg
SELECT city,
       date(ts)                        AS day,
       ROUND(AVG(temperature_c), 1)    AS avg_temp_c,
       ROUND(AVG(humidity_pct), 1)     AS avg_humidity_pct,
       ROUND(AVG(wind_kmh), 1)         AS avg_wind_kmh,
       ROUND(AVG(pm2_5), 1)            AS avg_pm2_5,
       COUNT(*)                        AS hours
FROM observations
GROUP BY city, date(ts)
ORDER BY day DESC, city;

-- name: pm25_ranking_24h
-- City ranking by average PM2.5 over the 24h before the newest reading.
SELECT city,
       ROUND(AVG(pm2_5), 1)                  AS avg_pm2_5,
       ROUND(MAX(pm2_5), 1)                  AS peak_pm2_5,
       RANK() OVER (ORDER BY AVG(pm2_5) DESC) AS rank
FROM observations
WHERE ts > (SELECT datetime(MAX(ts), '-24 hours') FROM observations)
  AND pm2_5 IS NOT NULL
GROUP BY city
ORDER BY rank;

-- name: pm25_rolling
-- 6-hour rolling average of PM2.5 for one city (window function).
SELECT ts,
       pm2_5,
       ROUND(AVG(pm2_5) OVER (ORDER BY ts ROWS BETWEEN 5 PRECEDING AND CURRENT ROW), 1)
           AS pm2_5_6h_avg
FROM observations
WHERE city = :city
ORDER BY ts;

-- name: series
-- Last :days days of readings for one city, relative to the newest reading.
SELECT ts, temperature_c, humidity_pct, wind_kmh, pm2_5
FROM observations
WHERE city = :city
  AND ts >= datetime((SELECT MAX(ts) FROM observations), '-' || :days || ' days')
ORDER BY ts;

-- name: recent_anomalies
SELECT city, ts, metric, ROUND(value, 1) AS value, ROUND(zscore, 1) AS zscore
FROM anomalies
WHERE ts > (SELECT datetime(MAX(ts), '-48 hours') FROM observations)
ORDER BY ts DESC, ABS(zscore) DESC
LIMIT 50;

-- name: latest_summary
SELECT day, text, source, generated_at FROM summaries ORDER BY day DESC LIMIT 1;
