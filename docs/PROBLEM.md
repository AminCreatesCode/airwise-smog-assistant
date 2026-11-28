# Problem and evaluation brief

## Problem statement
Create a GenAI-powered assistant that helps families and communities navigate severe winter
smog and urban air pollution. The application should suggest low-emission daily routines,
indoor air quality hacks, and sustainable alternatives tailored to their location and
lifestyle, while clearly explaining the direct impact of their choices.

## Challenge expectations
- A smart, dynamic assistant.
- Logical decision making based on user context.
- Practical, real-world usability.
- Clean and maintainable code.
- Pick one challenge vertical and design the persona and logic around it.

## Submission rules
- Maximum 3 attempts.
- Public GitHub repository, under 10 MB, with a single branch.
- Repository contains the complete code and a README covering: chosen vertical,
  approach and logic, how the solution works, assumptions.

## Judging (by an AI) and where effort goes
| Parameter | Impact | Meaning for this project |
|---|---|---|
| Code Quality | High | Clear module boundaries, typed, small functions, data-driven rules |
| Problem Statement Alignment | High | Every PS phrase maps to a visible feature, no off-topic features |
| Security | Medium | Secrets, validation, injection-safe LLM use, safe rendering |
| Efficiency | Medium | Caching, timeouts, compact LLM input, minimal dependencies |
| Testing | Low | Focused unit tests on the rules, mocked external calls |
| Accessibility | Low | Semantic HTML, labels, keyboard use, not colour alone |

## Requirement to feature trace (copy into README)
| Problem statement phrase | Feature | Where |
|---|---|---|
| Families and communities | Household profile (children, elderly, pregnancy, conditions) and community actions | `schemas.py`, A9 to A11 in `catalog.py` |
| Tailored to their location | City geocoded, live and forecast PM2.5/PM10, CPCB AQI computed | `geocoding.py`, `aqi_client.py`, `aqi.py` |
| Tailored to their lifestyle | Commute, cooking fuel, heating, purifier, budget, outdoor exercise | `schemas.py`, `rules.py` |
| Low-emission daily routines | Time-slotted routine using best and worst forecast windows | `aqi.py` (windows), routine section |
| Indoor air quality hacks | Ventilation timing, purifier use, DIY filter, source control, safety | indoor section |
| Sustainable alternatives | Clean fuel, clean heating, transit, carpool, no open burning | alternatives section |
| Clearly explaining direct impact | Impact level, scope and "why" on every item, plus "Why this advice?" | `catalog.py`, UI |
| Smart, dynamic | Live data and a rules engine that changes output per context | `rules.py` |
| Logical decision making | Deterministic triggers and a visible trigger reason per item | `rules.py` |
| Practical, real-world | No login, a short form, works without an LLM key | `planner.py`, `llm.py` |

## Persona (vertical framing)
A family of four in an Indian city during November to January: a school-going child, an
elderly parent with a respiratory condition, a two-wheeler or car commute, LPG cooking, no
air purifier and a modest budget. The community persona is a housing society or school that
wants shared, low-cost actions.

(Confirm the exact vertical name on the challenge dashboard and use it in the README.)

## Scope
In: city lookup, live AQI, rules engine, LLM wording, single-page UI, tests, README.
Out: accounts, database, push notifications, maps, multi-city comparison, ML forecasting,
payments, any storage of personal data.
Stretch (only after everything else is done): Hindi, and a grounded follow-up question box.

## Definition of done
- All six parameters addressed, with the README trace table filled in.
- App runs with and without an LLM key.
- `pytest` and `ruff check` pass. No secrets in the repo. Repo under 10 MB. One branch.
- README has no `[FILL]` markers left.
