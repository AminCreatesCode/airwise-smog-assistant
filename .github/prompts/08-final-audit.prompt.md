---
mode: agent
description: Step 8, pre-submission audit against the six judging parameters and the submission rules
---

Read [copilot-instructions](../copilot-instructions.md) and [PROBLEM](../../docs/PROBLEM.md).

Audit the repository and fix what you find. Report briefly at the end (do not create a report file).

## Submission rules
- Repo size under 10 MB (`git count-objects -vH` and check large tracked files).
- Exactly one branch (`git branch -a`). Public-repo safe: no secrets anywhere in history
  (search for keys, tokens, `.env`).
- `.env` is untracked, `.env.example` exists, `.gitignore` covers venvs and caches.
- README has no `[FILL]` markers, TODOs or claims that the code does not support.

## Problem Statement Alignment (high)
- Every row of the trace table in PROBLEM.md maps to working code. Fix or remove mismatches.
- No off-topic features remain.

## Code Quality (high)
- `ruff check` and `ruff format --check` clean.
- No function over about 30 lines, no dead code, no debug prints, no commented-out code.
- Pure modules (`aqi.py`, `rules.py`, `catalog.py`) have no I/O.
- Type hints complete. Consistent naming.

## Security (medium)
- Inputs validated, no raw user text sent to the LLM, LLM output validated.
- No `innerHTML`. Security headers present. No stack traces in responses.
- No personal data stored or logged.

## Efficiency (medium)
- Caches and timeouts in place. Compact LLM payload. No unused dependencies.

## Testing and Accessibility (low)
- `pytest` passes offline. Keyboard-only flow works. Labels, focus, contrast, `aria-live`.

Finish with `ruff format`, `pytest`, and a clean working tree.
