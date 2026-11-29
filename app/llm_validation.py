"""Pure validation of model-generated wording."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Any

TEXT_LIMIT = 280
SUMMARY_LIMIT = 400
URL_SCHEME_RE = re.compile(r"https?://", re.IGNORECASE)
MARKUP_RE = re.compile(r"[<>]")
MEDICAL_WORDING_RE = re.compile(
    r"clinician|doctor|medical|medication|medicine|physician",
    re.IGNORECASE,
)


def _valid_string(value: Any, limit: int) -> bool:
    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value) <= limit
        and not MARKUP_RE.search(value)
        and not URL_SCHEME_RE.search(value)
    )


def _has_unsupported_medical_wording(value: Any, selected_ids: set[str]) -> bool:
    return (
        "follow_medical_plan" not in selected_ids
        and isinstance(value, str)
        and bool(MEDICAL_WORDING_RE.search(value))
    )


def _valid_summary(value: Any, selected_ids: set[str]) -> bool:
    return _valid_string(value, SUMMARY_LIMIT) and not _has_unsupported_medical_wording(
        value, selected_ids
    )


def _validate_parsed_output(
    parsed: Any,
    selected_ids: Sequence[str] | set[str],
) -> tuple[list[dict[str, str]], list[str], str]:
    selected = set(selected_ids)
    if not isinstance(parsed, dict):
        return [], list(selected_ids), ""
    candidate_summary = parsed.get("summary")
    summary = candidate_summary if _valid_summary(candidate_summary, selected) else ""
    items = parsed.get("items")
    if not isinstance(items, list):
        return [], list(selected_ids), summary

    valid: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        action_id = item.get("action_id")
        if action_id not in selected or action_id in seen:
            continue
        text = item.get("text")
        impact_note = item.get("impact_note")
        if (
            not _valid_string(text, TEXT_LIMIT)
            or _has_unsupported_medical_wording(text, selected)
            or not _valid_string(impact_note, TEXT_LIMIT)
        ):
            continue
        seen.add(action_id)
        valid.append({"action_id": action_id, "text": text, "impact_note": impact_note})
    missing = [action_id for action_id in selected_ids if action_id not in seen]
    return valid, missing, summary


def _parse_and_validate_output(
    raw: str,
    selected_ids: Sequence[str] | set[str],
) -> tuple[list[dict[str, str]], list[str], str]:
    """Parse model JSON once and validate its summary and items."""
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return [], list(selected_ids), ""
    return _validate_parsed_output(parsed, selected_ids)


def parse_and_validate(
    raw: str,
    selected_ids: Sequence[str] | set[str],
) -> tuple[list[dict[str, str]], list[str]]:
    """Parse model JSON and return valid items plus IDs missing catalog fallback."""
    valid, missing, _ = _parse_and_validate_output(raw, selected_ids)
    return valid, missing
