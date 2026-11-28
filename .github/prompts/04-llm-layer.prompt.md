---
mode: agent
description: Step 4, LLM client, prompt building, output validation and fallback with tests
---

Read [copilot-instructions](../copilot-instructions.md) and [LLM_CONTRACT](../../docs/LLM_CONTRACT.md).

Implement `app/llm.py`:
- `LLMClient` protocol with `async def generate(system: str, payload: dict) -> str`.
- `GeminiClient` using `google-genai`, JSON output with a response schema, low temperature,
  timeout from settings. Verify current SDK usage in its documentation.
- `NullClient` behaviour is simply "no client configured", which triggers the fallback.
- `build_payload(...)`: builds the compact input JSON exactly as in the contract, from the
  selected actions and the context. Only enums, numbers and the canonical place name.
- `SYSTEM_PROMPT` constant, copied from the contract.
- `parse_and_validate(raw, selected_ids)`: pure function implementing every validation rule,
  returning validated items plus the list of IDs that need catalog text.
- `compose_sections(...)`: merges LLM text with catalog text and groups by catalog category.
- Plan-hash caching of the LLM result (15 min TTL).
- Sets `generated_by` to `llm`, `llm_partial` or `rules_fallback`.

Tests (`tests/test_llm.py`): fake client cases listed in the "Tests required" section of the
contract. Assert the final result is complete and uses only allowed action IDs in every case.

Done when: `ruff` and `pytest` pass, the app works with no API key, and no test uses the network.
