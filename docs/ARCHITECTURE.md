# Architecture

## Stack
Python 3.11+, FastAPI, httpx, Pydantic v2, google-genai (Gemini) behind an interface.
Frontend is plain HTML, CSS and vanilla JS served by FastAPI. Dev tools: pytest, ruff.

## Data flow
```
User form (city + household + lifestyle)
        |
POST /api/plan  -> validate (Pydantic) -> rate limit
        |
geocoding.py   -> lat/lon + canonical place name        (cached, long TTL)
aqi_client.py  -> hourly PM2.5 and PM10, past 24h + next 24h   (cached 15 min)
aqi.py (pure)  -> CPCB AQI, band, trailing 24h mean, best/worst windows
rules.py (pure)-> context -> triggered actions, ranked and capped
llm.py         -> rewrite wording from selected actions   (validated, cached by plan hash)
        |
planner.py     -> assemble PlanResponse (with trigger reasons, alerts, disclaimer)
        |
UI renders sections, impact chips, "Why this advice?"
```
If the LLM is missing, slow or returns invalid output, catalog text is used instead.

## Modules
```
app/
  main.py        app factory, routes, middleware wiring only
  config.py      frozen dataclass built from environment variables
  schemas.py     enums and Pydantic request/response models
  cache.py       tiny TTL cache (no dependency)
  errors.py      domain exceptions for external data clients
  geocoding.py   city -> place (Open-Meteo geocoding)
  aqi_client.py  hourly PM2.5/PM10 (Open-Meteo air quality)
  aqi.py         pure: CPCB sub-index, band, trailing mean, windows
  catalog.py     pure data: action definitions and text templates
  rules.py       pure: context building, trigger registry, ranking, trigger reasons
  llm.py         LLMClient protocol, Gemini client, prompt building, validation, fallback
  planner.py     orchestration of the steps above
  security.py    rate limiter, security-headers middleware, input helpers
static/          index.html, style.css, app.js
tests/           test_aqi.py, test_rules.py, test_llm.py, test_api.py, conftest.py, fixtures/
docs/            this folder
```

## External data
- Geocoding: `https://geocoding-api.open-meteo.com/v1/search?name=<city>&count=1`
- Air quality: `https://air-quality-api.open-meteo.com/v1/air-quality` with
  `latitude`, `longitude`, `hourly=pm2_5,pm10`, `past_days=1`, `forecast_days=2`,
  `timezone=auto`.
- No API key is needed. Credit Open-Meteo (modelled data, CAMS) in the UI and README.
  Check Open-Meteo's current terms before submission.
- Verify parameter names against the live documentation when implementing.

## Schemas (Pydantic)
Enums (`StrEnum`):
- `CommuteMode`: walk, bicycle, two_wheeler, car, public_transport, work_from_home
- `CookingFuel`: lpg, piped_gas, induction_electric, biomass, kerosene_or_coal
- `WinterHeating`: none, electric, biomass_or_coal
- `Budget`: low, medium, high
- `Band`: good, satisfactory, moderate, poor, very_poor, severe
- `ActionCategory`: daily_routine, indoor, alternatives
- `ImpactLevel`: high, medium, low
- `ImpactScope`: personal_exposure, community_emissions, both

Request `PlanRequest`:
- `city`: str, 2 to 60 chars, letters, spaces, hyphens, apostrophes, periods only
- `household`: `has_children`, `has_elderly`, `has_pregnant`,
  `has_respiratory_or_heart_condition` (all bool, default false)
- `commute_mode`, `cooking_fuel`, `winter_heating`, `budget`
- `has_purifier`: bool, `outdoor_exercise`: bool
- `language`: `"en"` (the field exists so Hindi can be added later)

Response `PlanResponse`:
- `location`: name, region, country, latitude, longitude
- `air`: aqi, band, pm25_now, pm10_now, pm25_24h_mean, pm10_24h_mean, as_of, source
- `risk`: label, effective_level, reasons (list of short strings)
- `windows`: best and worst (start_hour, end_hour, mean_pm25) or null
- `summary`: str
- `sections`: `daily_routine`, `indoor`, `alternatives`, each a list of `Item`
- `alerts`: list of static strings (shown prominently, `role="alert"` in the UI)
- `disclaimer`: static string
- `meta`: generated_by (`llm`, `llm_partial` or `rules_fallback`), data_source, cached

`Item`: action_id, title, text, slot, impact (level, scope, `why` is the general impact
explanation), `why_this_advice` (the deterministic trigger reason built from the AQI band and
the action's `factor_keys`).

## Endpoints
- `GET /` serves `static/index.html`. `GET /static/*` serves assets.
- `GET /api/health` returns `{"status": "ok"}`.
- `POST /api/plan` returns `PlanResponse`.
- Errors return `{"error": {"code": "...", "message": "..."}}` with these codes:
  422 `validation_error`, 404 `city_not_found`, 429 `rate_limited`,
  502 `air_data_unavailable`, and generic 500 `internal_error`.
  Messages are user-safe and contain no internals.

## Caching
- Geocode: key is the lower-cased city, TTL 24 h.
- AQI: key is lat and lon rounded to 2 decimals, TTL 15 min.
- LLM: key is a hash of (selected action IDs, band, language), TTL 15 min.
- Max entries per cache is bounded (for example 256) with oldest-first eviction.

## Security controls
- Pydantic validation, enum-only lifestyle fields, bounded city string.
- Per-IP rate limit on `/api/plan` (default 10 per minute), in memory.
- Response headers: `Content-Security-Policy` (self only, no inline), `X-Content-Type-Options`,
  `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`.
- No CORS (same origin). No persistence of user data. Logs hold no personal data.
- LLM guardrails are in `LLM_CONTRACT.md`.

## Configuration (environment)
`GEMINI_API_KEY` (optional), `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`, `RATE_LIMIT_PER_MINUTE`,
`AQI_CACHE_TTL_SECONDS`, `LOG_LEVEL`. See `.env.example`.
Missing `GEMINI_API_KEY` means rules-only mode, and `meta.generated_by` is `rules_fallback`.

## Design decisions to mention in the README
- Rules decide, the LLM explains: safety and testability do not depend on model behaviour.
- CPCB (India) AQI is computed from PM2.5 and PM10 to match the audience.
- Data is modelled, not a ground-station reading. Say so.
- No database: nothing personal is stored, which keeps the privacy story simple.
