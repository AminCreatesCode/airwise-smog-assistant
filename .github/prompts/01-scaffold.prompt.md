---
mode: agent
description: Step 1, create the project skeleton, config and tooling (no business logic yet)
---

Read [copilot-instructions](../copilot-instructions.md) and [ARCHITECTURE](../../docs/ARCHITECTURE.md).

Create the project skeleton exactly as described in the Modules section of ARCHITECTURE.md.

Do:
- `requirements.txt` (fastapi, uvicorn, httpx, pydantic, google-genai) and
  `requirements-dev.txt` (pytest, pytest-asyncio, ruff). Use current stable versions.
- `pyproject.toml` with ruff (line length 100, rules for pyflakes, pycodestyle, isort,
  bugbear, simplify, pyupgrade) and pytest (`asyncio_mode = "auto"`, testpaths `tests`).
- `app/config.py`: frozen dataclass `Settings` and `get_settings()` reading the variables
  listed in ARCHITECTURE.md with safe defaults. `GEMINI_API_KEY` optional.
- `app/cache.py`: small TTL cache with a max size and least-recently-used eviction. Clock injectable.
- Empty modules for the rest, each with a one-line module docstring.
- `app/main.py`: FastAPI app factory, `GET /api/health`, static files mounted at `/static`,
  `GET /` serving `static/index.html`.
- `static/index.html` placeholder with a valid skeleton.
- `tests/test_cache.py` and `tests/test_health.py`.

Do not implement AQI, rules, LLM or API logic yet.

Done when: `ruff check` and `ruff format --check` pass, `pytest` passes, and
`uvicorn app.main:app` starts and `/api/health` returns ok.
