---
applyTo: "app/**/*.py,tests/**/*.py"
description: Python style, structure and safety rules for AirWise
---

# Python rules

- Python 3.11+. Use `StrEnum`, `dataclass(frozen=True)` and Pydantic v2 models.
- Every function has full type hints and a one-line docstring when its purpose is not obvious.
- Pure modules (`aqi.py`, `rules.py`, `catalog.py`) take values in and return values out.
  No network, no environment reads, no `datetime.now()`. Pass the clock in if needed.
- External calls live only in `geocoding.py`, `aqi_client.py` and `llm.py`.
  Use `httpx.AsyncClient` with an explicit timeout. Handle `httpx.HTTPError` and map it
  to a small domain exception (for example `UpstreamError`), never leak raw errors.
- Config comes from `config.py` (a frozen dataclass built from `os.environ`).
  Do not read `os.environ` anywhere else.
- Logging: use the `logging` module. Never log secrets, the city, or the household profile.
- Prefer early returns over deep nesting. No function longer than about 30 lines.
- Constants are named and grouped at the top of the module (for example `CPCB_BANDS`).
- No bare `except:`. Catch the narrowest exception that makes sense.
- Tests: pytest, table-driven with `pytest.mark.parametrize`. No network. Mock the AQI
  client and the LLM client through their interfaces (protocols), not by patching internals.
- Run `ruff format` and `ruff check` before finishing.
