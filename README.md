# AirWise: a smog and air-pollution assistant for families and communities

AirWise gives families a plan for severe winter smog: a daily routine, indoor air hacks
and sustainable alternatives, tailored to their city and lifestyle, with the direct impact
of every choice explained.

**Live demo:** https://airwise-smog-assistant-ihtu.vercel.app

**Challenge vertical:** Urban air pollution and severe winter smog in Indian cities
**Persona:** A family of four in an Indian city in winter (school-going child, elderly parent
with a respiratory condition, two-wheeler or car commute, LPG cooking, no purifier, modest
budget), and the housing society or school that wants shared, low-cost actions.

## How it maps to the problem statement
| Problem statement phrase | Feature | Where |
|---|---|---|
| Families and communities | Household profile and community actions | `schemas.py`, `catalog.py` (A9 to A11) |
| Tailored to location | Geocoding, live and forecast PM2.5 and PM10, CPCB AQI | `geocoding.py`, `aqi_client.py`, `aqi.py` |
| Tailored to lifestyle | Commute, fuel, heating, purifier, budget, exercise | `rules.py` |
| Low-emission daily routines | Routine built around best and worst forecast windows | `aqi.py`, UI routine section |
| Indoor air quality hacks | Ventilation timing, purifier use, DIY filter, source control, safety | UI indoor section |
| Sustainable alternatives | Clean fuel, clean heating, transit, carpool, no open burning | UI alternatives section |
| Explaining direct impact | Impact level, scope and reason on every item, plus "Why this advice?" | `catalog.py`, UI |

## How it works
```
form -> validate -> geocode -> hourly PM2.5/PM10 -> CPCB AQI + time windows
     -> rules engine (deterministic) -> LLM rewrites the wording -> validated -> UI
```
- **Rules decide, the LLM explains.** A deterministic rules engine picks the actions from
  the AQI band and the household context. The LLM only rewrites them in friendly language
  and cannot add or change actions. Its output is validated, and the catalog text is used
  if it fails.
- **Works without an API key.** Without `GEMINI_API_KEY` the app runs in rules-only mode.
- **Context logic.** Vulnerable households (children, elderly, pregnancy, heart or lung
  conditions) get protective advice one risk level earlier. Full details in `docs/RULES_SPEC.md`.

## Features
- Live AQI for the user's city, computed to the Indian CPCB scale.
- Best and worst time windows for outdoor activity and ventilation.
- Up to 14 prioritised suggestions across three sections, each with an impact explanation.
- Safety-first advice (for example, never seal ventilation around stoves or heaters).
- Accessible single-page UI. No account, no persistent user data is stored.

## Setup
```bash
python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # optional: add GEMINI_API_KEY and LLM_MODEL
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000

## Deployment
The app is deployed on Vercel from this GitHub repository (the FastAPI entry point is
`app.main:app`, set in `pyproject.toml`). `pyproject.toml` is used for deployment and
`requirements.txt` for local setup, so keep the dependency lists consistent. Set
`GEMINI_API_KEY` and `LLM_MODEL` as environment variables in the Vercel project settings,
never in the repository. Without a key the app runs in rules-only mode.

## Configuration
| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | Enables LLM wording (optional) | unset (rules-only) |
| `LLM_MODEL` | Gemini model name | see `.env.example` |
| `LLM_TIMEOUT_SECONDS` | LLM call timeout | 12 |
| `RATE_LIMIT_PER_MINUTE` | Per-IP limit on `/api/plan` | 10 |
| `AQI_CACHE_TTL_SECONDS` | AQI cache lifetime | 900 |

## API
`POST /api/plan` takes the profile and returns the plan. `GET /api/health` returns status.
Validation errors return 422, unknown cities 404, upstream data failures 502, rate limits
429, and unexpected errors a generic 500 response. Schemas are in `docs/ARCHITECTURE.md`.

## Testing
Install the development dependencies with
`pip install -r requirements-dev.txt`, then run `pytest`.
For a coverage report, run `pytest --cov=app --cov-report=term-missing`.
Tests cover AQI calculations, golden rules scenarios, action-catalog consistency,
deterministic selection, caching, external-client parsing and failures, LLM validation
and fallback, API responses, input validation, rate limiting, and security headers.

## Security
- Secrets only via environment variables. `.env` is git-ignored.
- All inputs validated (enums, bounded city string). Only the geocoder's canonical place
  name reaches the LLM, never raw user text.
- LLM output is schema-validated and restricted to allowed action IDs.
- Rendering uses `textContent`. Security headers and a per-IP rate limit are enabled.
- Household profiles are not persisted or logged. Geocoding, AQI and LLM results are held
  temporarily in in-memory caches.

## Efficiency
Geocoding and AQI responses are cached in memory, LLM results are cached by plan hash, every
external call has a timeout, and the LLM receives a compact structured payload. Dependencies
are minimal.

## Accessibility
Semantic landmarks and headings, labelled fields, keyboard-only operation, visible focus,
`aria-live` results, AQI shown as text plus icon (never colour alone), responsive layout,
reduced-motion and colour-scheme support.

## Assumptions and limitations
- Air data is **modelled** (Open-Meteo, CAMS-based), not a ground-station reading, so values
  can differ from CPCB monitors.
- AQI uses the trailing 24-hour mean of PM2.5 and PM10 only (other pollutants not included).
- The Severe-band scaling ceilings are an implementation assumption (see `docs/RULES_SPEC.md`).
- Impact levels (High, Medium, Low) are relative judgments, not measured values.
- Guidance is general and is not medical advice.
- English only in this version.
- On Vercel, the caches and the per-IP rate limiter live in memory per serverless instance, so they are best-effort rather than global. Under heavy traffic, repeat requests may not be served from cache.

## Data sources
Air-quality and geocoding data from [Open-Meteo](https://open-meteo.com/). Check their
current terms and credit them as required.

## Repository layout
See `docs/ARCHITECTURE.md`. The `.github/` folder contains the prompts and instructions
used to build this project with GitHub Copilot.
