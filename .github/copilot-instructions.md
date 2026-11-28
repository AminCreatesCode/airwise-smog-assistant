# AirWise: Copilot instructions

AirWise is a GenAI assistant that helps families and communities navigate severe winter
smog and urban air pollution. It gives location-based, lifestyle-tailored daily routines,
indoor air-quality hacks and sustainable alternatives, and explains the direct impact of
each choice.

## Read first (the docs are the source of truth)
- `docs/PROBLEM.md`: the problem statement, judging weights, scope.
- `docs/ARCHITECTURE.md`: modules, data flow, schemas, endpoints.
- `docs/RULES_SPEC.md`: AQI bands, decision logic, the action catalog.
- `docs/LLM_CONTRACT.md`: LLM input/output contract, system prompt, validation.

If a doc and your assumption conflict, the doc wins. If a doc is ambiguous, pick the
simplest option and record it under "Assumptions" in `README.md`.

## Judging priorities (this project is scored by an AI reviewer)
1. Problem Statement Alignment (HIGH): every feature maps to a phrase of the problem
   statement. Do not add off-topic features (no accounts, database, forecasting models).
2. Code Quality (HIGH): small modules, one responsibility each, readable, typed.
3. Security and Efficiency (MEDIUM).
4. Testing and Accessibility (LOW, but still required for a complete submission).

## Architecture rules
- Flow: geocoding -> aqi_client -> aqi (pure) -> rules (pure) -> llm -> response.
- The rules engine is deterministic and decides what is recommended. The LLM only
  rewrites and personalises the wording. It must never add, remove or change an action.
- `aqi.py`, `rules.py` and `catalog.py` contain no I/O (no network, files or clock reads).
- Action definitions are data (`catalog.py`), not nested if-statements.
- The app must work without an LLM key (rules-only fallback).

## Code quality
- Python 3.11+, type hints on every function, Pydantic models at the boundaries.
- Functions stay under about 30 lines. Names say what they do. Short docstrings.
- No magic numbers (use named constants), dead code, debug prints or TODOs in commits.
- Run `ruff format` and `ruff check` before finishing each task.
- Add a dependency only when the standard library cannot do the job reasonably.

## Security
- Secrets come only from environment variables. Never hardcode, print or log them.
- Validate every input with Pydantic (enums, booleans, length-limited city string).
- Only the geocoder's canonical place name is sent to the LLM, never raw user text.
- Validate LLM output against the schema and the allowed action IDs. Fall back to
  catalog text on any failure.
- Never store or log the household profile or city. Log status codes and timings only.
- Render with `textContent`, never `innerHTML`. Send security headers. No CORS wildcard.
- Do not expose stack traces or upstream error bodies to users.

## Efficiency
- Cache geocoding (long TTL) and AQI data (15 min). Cache LLM output by plan hash.
- Set a timeout on every external call. Send the LLM compact JSON, not prose.
- Keep the repo under 10 MB: no binaries, datasets, virtualenvs or screenshots over 200 KB.

## Testing
- pytest. Mock the AQI API and the LLM; tests never touch the network.
- Name tests `test_<unit>_<scenario>_<expected>`. Table-driven where possible.

## Accessibility
- Semantic HTML, labelled inputs, visible focus, keyboard-only operation.
- Never convey AQI by colour alone: always text plus an icon.
- Results region uses `aria-live="polite"`. Errors use `role="alert"`.

## Honesty about health and impact
- Use hedged language ("can help reduce", "is likely to"). Never invent numbers,
  percentages or studies. Give no diagnoses and no medication advice.
- Impact levels (High/Medium/Low) are relative judgments, and the UI says so.

## Git
- Single branch: `main`. Small commits with clear messages.
- Never commit `.env`, virtualenvs, caches or large files.
