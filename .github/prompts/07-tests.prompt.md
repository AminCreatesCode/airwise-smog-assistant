---
mode: agent
description: Step 7, close test gaps and document how to run them
---

Read [copilot-instructions](../copilot-instructions.md) and section 7 of
[RULES_SPEC](../../docs/RULES_SPEC.md).

1. Run `pytest --cov=app --cov-report=term-missing`. List any branch in `aqi.py`, `rules.py`,
   `llm.py` and `planner.py` that is not covered and add focused tests for it.
2. Confirm every golden scenario in RULES_SPEC section 7 has a named test.
3. Add a catalog consistency test: every action has a trigger, non-empty text and why,
   valid impact level and scope, and unique `action_id`.
4. Add a determinism test: same request twice gives identical selection.
5. Remove redundant or flaky tests. No test may use the network or the real clock.
6. Add a short "Testing" section to `README.md`: how to install dev dependencies and run
   `pytest`, and what is covered.

Keep the suite fast (a few seconds). Do not chase 100% coverage with meaningless tests.

Done when: `pytest` passes and the README Testing section is accurate.
