---
mode: agent
description: Step 2, implement AQI maths, the action catalog and the rules engine with tests
---

Read [copilot-instructions](../copilot-instructions.md),
[RULES_SPEC](../../docs/RULES_SPEC.md) and [ARCHITECTURE](../../docs/ARCHITECTURE.md).

Implement, following RULES_SPEC.md exactly:

1. `app/schemas.py`: all enums and request/response models from ARCHITECTURE.md.
2. `app/aqi.py` (pure):
   - CPCB sub-index and overall AQI from PM2.5 and PM10 with the breakpoint table as a named
     constant, and the severe-band ceilings as named constants.
   - `band_for_aqi`, trailing 24 h mean, and `find_windows` (2-hour blocks, 06:00 to 21:00,
     spread threshold, returns None when not meaningful).
3. `app/catalog.py` (pure data): one frozen dataclass per action with `action_id`, category,
   title, base text, why, impact level, scope, slot, factor keys. All 30 actions in the spec,
   with English text. Keep text short, specific and hedged.
4. `app/rules.py` (pure): `build_context`, a trigger registry keyed by `action_id`,
   `select_actions` (pinned, sort, caps), `risk_for`, `trigger_reason`, `static_alerts`.

Rules:
- No I/O or clock reads in these modules.
- Triggers are small named predicates, not one giant function.
- Every catalog action must have a trigger, and a test asserts this.

Add tests: `tests/test_aqi.py` and `tests/test_rules.py` covering every golden scenario in
section 7 of RULES_SPEC.md plus a parametrized table of boundary values.

Done when: `ruff` and `pytest` pass and all golden scenarios have a test.
