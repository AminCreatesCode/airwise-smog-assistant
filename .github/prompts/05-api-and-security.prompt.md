---
mode: agent
description: Step 5, planner, API route, error handling and security controls with tests
---

Read [copilot-instructions](../copilot-instructions.md) and the Endpoints, Security controls and
Configuration sections of [ARCHITECTURE](../../docs/ARCHITECTURE.md).

Implement:
- `app/planner.py`: `async def build_plan(request, deps) -> PlanResponse` orchestrating
  geocode, air data, AQI, rules, LLM and response assembly. Dependencies are injected
  (place finder, air data source, LLM client, settings) so tests can fake them.
- `POST /api/plan` in `app/main.py` using dependency injection. Routes stay thin.
- Error mapping to the documented JSON error shape and status codes. Global handler returns
  a generic message and logs only a short code, never the request body.
- `app/security.py`:
  - in-memory per-IP sliding-window rate limiter for `/api/plan`,
  - middleware adding the security headers listed in ARCHITECTURE.md,
  - helpers for the city validation pattern.
- Logging: status code and duration only. No city, no profile, no secrets.

Tests (`tests/test_api.py`, using FastAPI `TestClient` and fakes):
- happy path with and without LLM,
- invalid enum, over-long city, bad characters (422),
- unknown city (404), upstream failure (502), rate limit (429),
- security headers present, no stack trace in any error body,
- response never contains the raw city text from the request when it was not the canonical name.

Done when: `ruff` and `pytest` pass.
