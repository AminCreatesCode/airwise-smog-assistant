"""Tests for the external geocoding and air-quality clients."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.aqi_client import (
    _AIR_QUALITY_CACHE,
    fetch_hourly,
)
from app.errors import CityNotFound, UpstreamError
from app.geocoding import _PLACE_CACHE, Place, find_place

FIXTURES = Path(__file__).parent / "fixtures"


def _load_fixture(name: str) -> dict[str, Any]:
    """Load a checked-in Open-Meteo response sample."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def clear_client_caches() -> None:
    """Keep client cache behavior isolated between tests."""
    _PLACE_CACHE.clear()
    _AIR_QUALITY_CACHE.clear()


@pytest.mark.asyncio
async def test_find_place_parses_documented_response_and_query() -> None:
    payload = _load_fixture("open_meteo_geocoding.json")
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=payload)

    place = await find_place("Berlin", httpx.MockTransport(handler))

    assert place == Place("Berlin", "Berlin", "Deutschland", 52.52437, 13.41053)
    assert dict(requests[0].url.params) == {
        "name": "Berlin",
        "count": "1",
        "language": "en",
        "format": "json",
    }


@pytest.mark.asyncio
async def test_find_place_cache_hit_skips_second_request() -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=_load_fixture("open_meteo_geocoding.json"))

    transport = httpx.MockTransport(handler)
    first = await find_place("Berlin", transport)
    second = await find_place("BERLIN", transport)

    assert first is second
    assert calls == 1


@pytest.mark.asyncio
async def test_find_place_no_results_raises_city_not_found() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={"results": None}))

    with pytest.raises(CityNotFound):
        await find_place("Unknown City", transport)


@pytest.mark.asyncio
async def test_fetch_hourly_parses_local_timestamps_and_query() -> None:
    payload = _load_fixture("open_meteo_air_quality.json")
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=payload)

    series = await fetch_hourly(52.52, 13.41, httpx.MockTransport(handler))

    assert series.timezone == "Europe/Berlin"
    assert series.utc_offset_seconds == 3600
    assert series.readings[0].timestamp == datetime(2026, 11, 27, 0)
    assert (series.readings[0].pm25, series.readings[0].pm10) == (11.9, 15.0)
    assert dict(requests[0].url.params) == {
        "latitude": "52.52",
        "longitude": "13.41",
        "hourly": "pm2_5,pm10",
        "past_days": "1",
        "forecast_days": "2",
        "timezone": "auto",
    }


@pytest.mark.asyncio
async def test_fetch_hourly_preserves_null_concentrations() -> None:
    payload = _load_fixture("open_meteo_air_quality.json")
    payload["hourly"]["pm2_5"][1] = None
    payload["hourly"]["pm10"][2] = None
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=payload))

    series = await fetch_hourly(52.52, 13.41, transport)

    assert series.readings[1].pm25 is None
    assert series.readings[2].pm10 is None


@pytest.mark.asyncio
async def test_fetch_hourly_cache_uses_rounded_coordinates() -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=_load_fixture("open_meteo_air_quality.json"))

    transport = httpx.MockTransport(handler)
    first = await fetch_hourly(52.521, 13.411, transport)
    second = await fetch_hourly(52.524, 13.414, transport)

    assert first is second
    assert calls == 1


@pytest.mark.asyncio
async def test_client_timeout_maps_to_safe_upstream_error() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("private transport detail")

    transport = httpx.MockTransport(handler)

    with pytest.raises(UpstreamError, match="service is unavailable") as error:
        await fetch_hourly(52.52, 13.41, transport)
    assert "private transport detail" not in str(error.value)


@pytest.mark.asyncio
async def test_client_http_500_maps_without_leaking_body() -> None:
    transport = httpx.MockTransport(
        lambda _: httpx.Response(500, json={"detail": "private upstream detail"})
    )

    with pytest.raises(UpstreamError, match="service is unavailable") as error:
        await find_place("Berlin", transport)
    assert "private upstream detail" not in str(error.value)
