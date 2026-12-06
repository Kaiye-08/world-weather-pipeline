"""Pipeline configuration: which cities, which variables."""

CITIES = {
    # India
    "Nagpur": (21.1458, 79.0882),
    "Delhi": (28.6139, 77.2090),
    "Mumbai": (19.0760, 72.8777),
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Kolkata": (22.5726, 88.3639),
    # Rest of Asia / Middle East
    "Beijing": (39.9042, 116.4074),
    "Tokyo": (35.6762, 139.6503),
    "Seoul": (37.5665, 126.9780),
    "Singapore": (1.3521, 103.8198),
    "Bangkok": (13.7563, 100.5018),
    "Jakarta": (-6.2088, 106.8456),
    "Dhaka": (23.8103, 90.4125),
    "Dubai": (25.2048, 55.2708),
    # Europe
    "London": (51.5074, -0.1278),
    "Paris": (48.8566, 2.3522),
    "Moscow": (55.7558, 37.6173),
    "Istanbul": (41.0082, 28.9784),
    # Africa
    "Cairo": (30.0444, 31.2357),
    "Lagos": (6.5244, 3.3792),
    "Nairobi": (-1.2921, 36.8219),
    "Johannesburg": (-26.2041, 28.0473),
    # North America
    "New York": (40.7128, -74.0060),
    "Los Angeles": (34.0522, -118.2437),
    "Toronto": (43.6532, -79.3832),
    "Mexico City": (19.4326, -99.1332),
    # South America
    "Sao Paulo": (-23.5505, -46.6333),
    "Buenos Aires": (-34.6037, -58.3816),
    # Oceania
    "Sydney": (-33.8688, 151.2093),
}

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

WEATHER_VARS = "temperature_2m,relative_humidity_2m,wind_speed_10m"
AIR_VARS = "pm2_5"

# Each run re-fetches the last 2 days, so a missed/delayed scheduled run
# self-heals and DB writes are idempotent (upsert on city+ts).
PAST_DAYS = 2

# Keep the committed SQLite file small: rows older than this are pruned each run.
RETENTION_DAYS = 120
