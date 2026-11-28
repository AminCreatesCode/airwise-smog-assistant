"""Tests for the public API and security controls."""

import json
from datetime import datetime, timedelta
from time import time

import pytest
from fastapi.testclient import TestClient

from app import main as app_main
from app.aqi_client import HourlyReading, HourlySeries
from app.catalog import CATALOG
from app.config import Settings
from app.errors import CityNotFound, UpstreamError
from app.geocoding import Place
from app.llm import LLM_CACHE, GeminiClient, LLMClient
from app.main import create_app
from app.planner import PlannerDependencies
from app.security import SlidingWindowRateLimiter


class FakePlaceFinder:
    async def __call__(self, city: str) -> Place:
        if city == "Missing City":
            raise CityNotFound
        return Place("Canonical City", "Region", "Country", 10.0, 20.0)


class FakeAirDataSource:
    async def __call__(self, lat: float, lon: float) -> HourlySeries:
        start = datetime(1970, 1, 1) + timedelta(seconds=time())
        start = start.replace(minute=0, second=0, microsecond=0)
        readings = tuple(
            HourlyReading(
                start - timedelta(hours=25) + timedelta(hours=index),
                20.0 + (index % 12) * 2,
                30.0 + (index % 12) * 2,
            )
            for index in range(50)
        )
        return HourlySeries(readings, "UTC")


class HighPollutionAirDataSource:
    async def __call__(self, lat: float, lon: float) -> HourlySeries:
        series = await FakeAirDataSource()(lat, lon)
        readings = tuple(HourlyReading(item.timestamp, 150.0, 200.0) for item in series.readings)
        return HourlySeries(readings, series.timezone, series.utc_offset_seconds)


class FakeLLM:
    async def generate(self, system: str, payload: dict[str, object]) -> str:
        items = [
            {
                "action_id": action["action_id"],
                "text": "Follow this practical step.",
                "impact_note": "This can help reduce exposure.",
            }
            for action in payload["actions"]
        ]
        return json.dumps({"summary": "A tailored plan.", "items": items})


def _request(**overrides: object) -> dict[str, object]:
    payload = {
        "city": "Alias City",
        "commute_mode": "car",
        "cooking_fuel": "lpg",
        "winter_heating": "none",
        "budget": "low",
    }
    return {**payload, **overrides}


def _client(llm_client: LLMClient | None = None, limit: int = 10) -> TestClient:
    app = create_app()
    app.state.rate_limiter = SlidingWindowRateLimiter(limit)
    app.state.planner_dependencies = PlannerDependencies(
        place_finder=FakePlaceFinder(),
        air_data_source=FakeAirDataSource(),
        llm_client=llm_client,
        settings=Settings(),
    )
    return TestClient(app)


def test_index_serves_household_risk_label_and_frontend_assets() -> None:
    client = _client()

    page = client.get("/")

    assert page.status_code == 200
    assert "Risk for your household" in page.text
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200


def test_create_app_configures_gemini_client_from_settings(monkeypatch) -> None:
    from google import genai

    settings = Settings(gemini_api_key="test-key", llm_model="test-model")
    client_config: dict[str, object] = {}

    class FakeSDKClient:
        def __init__(self, *, api_key: str, http_options: object) -> None:
            client_config["api_key"] = api_key
            client_config["http_options"] = http_options
            self.models = object()

    monkeypatch.setattr(app_main, "get_settings", lambda: settings)
    monkeypatch.setattr(genai, "Client", FakeSDKClient)

    application = app_main.create_app()

    assert isinstance(application.state.planner_dependencies.llm_client, GeminiClient)
    assert application.state.planner_dependencies.settings is settings
    assert client_config["api_key"] == "test-key"
    assert application.state.planner_dependencies.llm_client._model == "test-model"


@pytest.fixture(autouse=True)
def clear_llm_cache() -> None:
    LLM_CACHE.clear()


def test_plan_endpoint_rules_fallback_uses_canonical_location() -> None:
    response = _client().post("/api/plan", json=_request())

    assert response.status_code == 200
    result = response.json()
    assert result["location"]["name"] == "Canonical City"
    assert "Alias City" not in response.text
    assert result["meta"]["generated_by"] == "rules_fallback"
    assert result["sections"]["daily_routine"]


def test_plan_endpoint_separates_trigger_reason_from_impact_explanation() -> None:
    client = _client()
    deps = client.app.state.planner_dependencies
    client.app.state.planner_dependencies = PlannerDependencies(
        place_finder=deps.place_finder,
        air_data_source=HighPollutionAirDataSource(),
        llm_client=None,
        settings=Settings(),
    )

    response = client.post(
        "/api/plan",
        json=_request(household={"has_children": True, "has_elderly": True}),
    )
    child_action = next(
        item
        for item in response.json()["sections"]["daily_routine"]
        if item["action_id"] == "limit_child_outdoor_play"
    )

    assert response.status_code == 200
    assert child_action["why_this_advice"] == (
        "Because AQI is Very Poor and your household includes children"
    )
    assert child_action["impact"]["why"] == CATALOG["limit_child_outdoor_play"].why


def test_plan_endpoint_llm_rewrites_wording() -> None:
    response = _client(FakeLLM()).post("/api/plan", json=_request())

    assert response.status_code == 200
    assert response.json()["meta"]["generated_by"] == "llm"
    assert all(
        item["text"] == "Follow this practical step."
        for section in response.json()["sections"].values()
        for item in section
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"commute_mode": "teleport"},
        {"city": "A" * 61},
        {"city": "City 123"},
    ],
)
def test_plan_endpoint_rejects_invalid_input(overrides: dict[str, str]) -> None:
    response = _client().post("/api/plan", json=_request(**overrides))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert "Traceback" not in response.text
    assert response.headers["x-content-type-options"] == "nosniff"


def test_plan_endpoint_maps_unknown_city_safely() -> None:
    client = _client()
    missing = client.post("/api/plan", json=_request(city="Missing City"))

    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "city_not_found"
    assert "Traceback" not in missing.text


def test_plan_endpoint_maps_upstream_error_without_details() -> None:
    class FailedAirDataSource:
        async def __call__(self, lat: float, lon: float) -> HourlySeries:
            raise UpstreamError("private upstream detail")

    client = _client()
    client.app.state.planner_dependencies = PlannerDependencies(
        place_finder=FakePlaceFinder(),
        air_data_source=FailedAirDataSource(),
        llm_client=None,
        settings=Settings(),
    )
    response = client.post("/api/plan", json=_request())

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "air_data_unavailable"
    assert "private upstream detail" not in response.text
    assert "Traceback" not in response.text


def test_plan_endpoint_rejects_series_without_usable_readings() -> None:
    class NoUsableAirDataSource:
        async def __call__(self, lat: float, lon: float) -> HourlySeries:
            return HourlySeries(
                tuple(
                    HourlyReading(datetime(1970, 1, 1) + timedelta(hours=index), None, None)
                    for index in range(2)
                ),
                "UTC",
            )

    client = _client()
    client.app.state.planner_dependencies = PlannerDependencies(
        place_finder=FakePlaceFinder(),
        air_data_source=NoUsableAirDataSource(),
        llm_client=None,
        settings=Settings(),
    )

    response = client.post("/api/plan", json=_request())

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "air_data_unavailable"


def test_plan_endpoint_maps_unexpected_error_without_details(caplog) -> None:
    class FailedPlaceFinder:
        async def __call__(self, city: str) -> Place:
            raise RuntimeError("private internal detail")

    client = _client()
    client.app.state.planner_dependencies = PlannerDependencies(
        place_finder=FailedPlaceFinder(),
        air_data_source=FakeAirDataSource(),
        llm_client=None,
        settings=Settings(),
    )
    response = TestClient(client.app, raise_server_exceptions=False).post(
        "/api/plan", json=_request()
    )

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "private internal detail" not in response.text
    assert "Traceback" not in response.text
    assert "private internal detail" not in caplog.text


def test_plan_endpoint_rate_limit_and_security_headers() -> None:
    client = _client(limit=1)
    first = client.post("/api/plan", json=_request())
    limited = client.post("/api/plan", json=_request())

    assert first.status_code == 200
    assert first.headers["content-security-policy"].startswith("default-src 'self'")
    assert first.headers["x-content-type-options"] == "nosniff"
    assert first.headers["referrer-policy"] == "no-referrer"
    assert first.headers["x-frame-options"] == "DENY"
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"


def test_sliding_window_limiter_expires_requests_and_separates_clients() -> None:
    now = [0.0]
    limiter = SlidingWindowRateLimiter(limit=1, window_seconds=60, clock=lambda: now[0])

    assert limiter.allow("client-a")
    assert not limiter.allow("client-a")
    assert limiter.allow("client-b")
    now[0] = 60.0
    assert limiter.allow("client-a")
