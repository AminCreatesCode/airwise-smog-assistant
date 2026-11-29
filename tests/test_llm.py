import asyncio
import logging
from types import SimpleNamespace

import pytest

from app.catalog import CATALOG
from app.llm import (
    LLM_CACHE,
    GeminiClient,
    NullClient,
    build_payload,
    compose_sections,
    fallback_summary,
    generate_llm_result,
    make_gemini_client,
    parse_and_validate,
)


class FakeLLMClient:
    def __init__(self, output: str = "") -> None:
        self.output = output
        self.error: Exception | None = None

    async def generate(self, system: str, payload: dict) -> str:
        if self.error:
            raise self.error
        await asyncio.sleep(0)
        return self.output


@pytest.fixture(autouse=True)
def clear_llm_cache():
    LLM_CACHE.clear()
    yield
    LLM_CACHE.clear()


@pytest.fixture
def selected_actions() -> dict[str, list]:
    return {
        "daily_routine": [CATALOG["check_aqi_before_outdoor"]],
        "indoor": [CATALOG["close_windows_at_peak"]],
        "alternatives": [CATALOG["no_open_burning"]],
    }


def test_build_payload_uses_canonical_data_only(selected_actions):
    payload = build_payload(
        location="Delhi, Delhi, India",
        aqi=342,
        band="very_poor",
        risk="Very high",
        household={"has_children": True, "has_elderly": False},
        lifestyle={
            "commute": "two_wheeler",
            "cooking_fuel": "lpg",
            "has_purifier": False,
            "budget": "low",
        },
        windows={
            "best": {"start_hour": 13, "end_hour": 15},
            "worst": {"start_hour": 6, "end_hour": 8},
        },
        actions=selected_actions,
    )
    assert payload["location"] == "Delhi, Delhi, India"
    assert payload["air"] == {"aqi": 342, "band": "very_poor"}
    assert payload["windows"]["best"] == "13:00-15:00"
    assert len(payload["actions"]) == 3


@pytest.mark.asyncio
async def test_gemini_client_uses_supported_sdk_configuration(monkeypatch):
    from google import genai

    calls = {}

    class FakeModels:
        def generate_content(self, **kwargs):
            calls["request"] = kwargs
            return SimpleNamespace(text='{"summary":"ok","items":[]}')

    class FakeSDKClient:
        def __init__(self, *, api_key, http_options):
            calls["api_key"] = api_key
            calls["http_options"] = http_options
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeSDKClient)
    client = GeminiClient("test-key", "test-model", 12)

    result = await client.generate("system prompt", {"air": {"aqi": 40}})

    assert result == '{"summary":"ok","items":[]}'
    assert calls["api_key"] == "test-key"
    assert calls["http_options"].timeout == 12_000
    request = calls["request"]
    assert request["model"] == "test-model"
    assert request["contents"] == '{"air": {"aqi": 40}}'
    assert request["config"].system_instruction == "system prompt"
    assert request["config"].response_mime_type == "application/json"
    assert request["config"].response_schema.required == ["summary", "items"]


def test_parse_and_validate_valid_output(selected_actions):
    ids = [action.action_id for actions in selected_actions.values() for action in actions]
    raw = (
        '{"summary":"Clean indoor air.","items":[{"action_id":"check_aqi_before_outdoor",'
        '"text":"Check the cleaner hours before heading outside.","impact_note":"It limits exposure."}]}'
    )
    valid, missing = parse_and_validate(raw, ids)
    assert len(valid) == 1
    assert missing == ["close_windows_at_peak", "no_open_burning"]


@pytest.mark.asyncio
async def test_medical_wording_without_medical_plan_uses_fallbacks(selected_actions):
    ids = [action.action_id for actions in selected_actions.values() for action in actions]
    client = FakeLLMClient(
        '{"summary":"Ask your doctor about the pollution.","items":['
        '{"action_id":"check_aqi_before_outdoor","text":"Follow medical advice outdoors.",'
        '"impact_note":"This can reduce exposure."}]}'
    )

    result = await generate_llm_result(client, {}, ids)

    assert result.summary == ""
    assert result.items == []
    assert result.missing_ids == ids
    assert fallback_summary("Delhi", "very_poor", 342, "Very high") == (
        "Air quality in Delhi is Very Poor (AQI 342). Risk for your household is Very high."
    )
    sections = compose_sections(
        selected_actions,
        result.items,
        {action_id: "Because of the current air quality." for action_id in ids},
    )
    check_action = sections["daily_routine"][0]
    assert check_action["action_id"] == "check_aqi_before_outdoor"
    assert check_action["text"] == CATALOG["check_aqi_before_outdoor"].text


@pytest.mark.parametrize(
    "word",
    ["clinician", "doctor", "medical", "medication", "medicine", "physician"],
)
def test_each_medical_term_is_rejected_without_medical_plan(word):
    raw = (
        '{"summary":"Air quality is poor.","items":['
        '{"action_id":"check_aqi_before_outdoor","text":"This mentions '
        + word
        + ' wording.","impact_note":"This can help."}]}'
    )

    valid, missing = parse_and_validate(raw, ["check_aqi_before_outdoor"])

    assert valid == []
    assert missing == ["check_aqi_before_outdoor"]


@pytest.mark.asyncio
async def test_medical_wording_with_medical_plan_action_is_allowed():
    selected_actions = {
        "daily_routine": [
            CATALOG["check_aqi_before_outdoor"],
            CATALOG["follow_medical_plan"],
        ]
    }
    ids = [action.action_id for actions in selected_actions.values() for action in actions]
    client = FakeLLMClient(
        '{"summary":"Follow your physician\'s plan during poor air quality.","items":['
        '{"action_id":"follow_medical_plan","text":"Keep your medication nearby and follow '
        'your doctor\'s plan.","impact_note":"This supports your existing medical plan."}]}'
    )

    result = await generate_llm_result(client, {}, ids)

    assert result.summary == "Follow your physician's plan during poor air quality."
    assert result.items == [
        {
            "action_id": "follow_medical_plan",
            "text": "Keep your medication nearby and follow your doctor's plan.",
            "impact_note": "This supports your existing medical plan.",
        }
    ]
    assert result.missing_ids == ["check_aqi_before_outdoor"]


def test_parse_and_validate_unknown_duplicate_missing(selected_actions):
    ids = [action.action_id for actions in selected_actions.values() for action in actions]
    raw = (
        '{"summary":"Summary","items":['
        '{"action_id":"unknown","text":"Unknown","impact_note":"Unknown"},'
        '{"action_id":"check_aqi_before_outdoor","text":"First","impact_note":"First why"},'
        '{"action_id":"check_aqi_before_outdoor","text":"Second","impact_note":"Second why"}]}'
    )
    valid, missing = parse_and_validate(raw, ids)
    assert [item["text"] for item in valid] == ["First"]
    assert missing == ["close_windows_at_peak", "no_open_burning"]


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        '{"summary":"Bad","items":[{"action_id":"check_aqi_before_outdoor","text":"<b>Unsafe</b>","impact_note":"Unsafe"}]}',
        '{"summary":"Bad","items":[{"action_id":"check_aqi_before_outdoor","text":"https://example.com","impact_note":"Unsafe"}]}',
        '{"summary":"Bad","items":[{"action_id":"check_aqi_before_outdoor","text":"'
        + "x" * 281
        + '","impact_note":"Unsafe"}]}',
        '{"summary":"","items":[]}',
    ],
)
def test_parse_and_validate_invalid_strings(raw, selected_actions):
    ids = [action.action_id for actions in selected_actions.values() for action in actions]
    valid, missing = parse_and_validate(raw, ids)
    assert valid == []
    assert set(missing) == set(ids)


@pytest.mark.asyncio
async def test_generate_llm_result_timeout_falls_back(selected_actions):
    client = FakeLLMClient()
    client.error = TimeoutError("timed out")
    ids = [action.action_id for actions in selected_actions.values() for action in actions]
    result = await generate_llm_result(client, {}, ids)
    assert result.generated_by == "rules_fallback"
    assert result.missing_ids == ids


@pytest.mark.asyncio
async def test_generate_llm_result_logs_only_exception_class_and_http_status(
    selected_actions, caplog
):
    class FailedLLMError(Exception):
        response = SimpleNamespace(status_code=503, text="private response text")

    client = FakeLLMClient()
    client.error = FailedLLMError("private key and request data")
    ids = [action.action_id for actions in selected_actions.values() for action in actions]

    with caplog.at_level(logging.WARNING, logger="app.llm"):
        result = await generate_llm_result(client, {"private": "request data"}, ids)

    assert result.generated_by == "rules_fallback"
    assert "exception_class=FailedLLMError" in caplog.text
    assert "http_status=503" in caplog.text
    assert "private key" not in caplog.text
    assert "request data" not in caplog.text
    assert "private response text" not in caplog.text


@pytest.mark.asyncio
async def test_generate_llm_result_partial_and_complete(selected_actions):
    ids = [action.action_id for actions in selected_actions.values() for action in actions]
    partial = FakeLLMClient(
        '{"summary":"Partial","items":[{"action_id":"check_aqi_before_outdoor",'
        '"text":"Check the best hours.","impact_note":"It can reduce exposure."}]}'
    )
    result = await generate_llm_result(partial, {}, ids)
    assert result.generated_by == "llm_partial"

    complete_items = [
        {"action_id": action_id, "text": "Safe advice.", "impact_note": "It can help."}
        for action_id in ids
    ]
    import json

    complete = FakeLLMClient(json.dumps({"summary": "Complete", "items": complete_items}))
    result = await generate_llm_result(complete, {}, ids)
    assert result.generated_by == "llm"
    advice_reasons = {action_id: "Because AQI is Poor" for action_id in ids}
    sections = compose_sections(selected_actions, result.items, advice_reasons)
    assert {item["action_id"] for section in sections.values() for item in section} == set(ids)


@pytest.mark.parametrize(
    "raw",
    [
        "[]",
        '{"summary":"No items","items":null}',
        '{"summary":"Bad","items":[null,"bad"]}',
    ],
)
def test_parse_and_validate_non_object_shapes(raw, selected_actions):
    ids = [action.action_id for actions in selected_actions.values() for action in actions]
    valid, missing = parse_and_validate(raw, ids)
    assert valid == []
    assert set(missing) == set(ids)


def test_build_payload_handles_object_windows_and_make_gemini_client_falls_back():
    window = SimpleNamespace(start_hour=6, end_hour=8)
    payload = build_payload(
        location=SimpleNamespace(name="Delhi", region="Delhi", country="India"),
        aqi=120,
        band=SimpleNamespace(value="moderate"),
        risk=SimpleNamespace(label="Elevated"),
        household=SimpleNamespace(
            has_children=False,
            has_elderly=True,
            has_pregnant=False,
            has_respiratory_or_heart_condition=True,
        ),
        lifestyle=SimpleNamespace(
            commute_mode="public_transport",
            cooking_fuel="lpg",
            has_purifier=False,
            budget="medium",
        ),
        windows=SimpleNamespace(best=window, worst=None),
        actions=[CATALOG["check_aqi_before_outdoor"]],
    )
    assert payload["location"] == "Delhi, Delhi, India"
    assert payload["windows"] == {"best": "06:00-08:00", "worst": None}
    assert payload["household"] == ["elderly", "respiratory_or_heart_condition"]

    from app.config import Settings

    assert isinstance(make_gemini_client(Settings()), NullClient)


@pytest.mark.asyncio
async def test_generate_llm_result_without_client_is_rules_fallback():
    result = await generate_llm_result(None, {}, ["check_aqi_before_outdoor"])
    assert result.generated_by == "rules_fallback"
