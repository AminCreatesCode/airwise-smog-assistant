---
mode: agent
description: Step 3, geocoding and air-quality clients with caching, timeouts and tests
---

Read [copilot-instructions](../copilot-instructions.md) and the External data, Caching and
Security sections of [ARCHITECTURE](../../docs/ARCHITECTURE.md).

Implement:
- `app/geocoding.py`: `async def find_place(city: str) -> Place` using the Open-Meteo
  geocoding endpoint. Return the first match with name, region, country, latitude and
  longitude. Raise `CityNotFound` when there is no match.
- `app/aqi_client.py`: `async def fetch_hourly(lat, lon) -> HourlySeries` using the
  Open-Meteo air-quality endpoint with `hourly=pm2_5,pm10`, `past_days=1`,
  `forecast_days=2`, `timezone=auto`. Parse into typed readings with local timestamps.
  Handle null values in the series (treat as missing, not zero).
- Domain exceptions in one small module section (`CityNotFound`, `UpstreamError`).
- Both clients use `httpx.AsyncClient` with an explicit timeout, map `httpx.HTTPError` to
  `UpstreamError`, and never leak raw upstream bodies.
- Use the TTL caches from `app/cache.py` (geocode 24 h, AQI 15 min, rounded coordinates).
- Define small protocols (`PlaceFinder`, `AirDataSource`) so the planner and tests can inject fakes.

Verify the real parameter names and response shape against the live Open-Meteo documentation
before coding, and store one trimmed real sample response in `tests/fixtures/` (under 20 KB).

Tests (no network): use `httpx.MockTransport`. Cover success, no match, null values, timeout,
HTTP 500, and cache hits (second call does not hit the transport).

Done when: `ruff` and `pytest` pass and no test touches the network.
