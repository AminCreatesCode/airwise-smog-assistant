"""Plan assembly orchestration."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from time import time
from typing import Any

from app import aqi
from app.aqi_client import AirDataSource, HourlyReading, HourlySeries
from app.catalog import Action
from app.config import Settings
from app.errors import UpstreamError
from app.geocoding import Place, PlaceFinder
from app.llm import (
    LLMClient,
    LLMResult,
    build_payload,
    compose_sections,
    fallback_summary,
    generate_llm_result,
    plan_hash,
)
from app.rules import (
    DISCLAIMER,
    build_context,
    risk_for,
    select_actions,
    static_alerts,
    trigger_reason,
    why_this_advice,
)
from app.schemas import (
    AirData,
    Band,
    Location,
    PlanRequest,
    PlanResponse,
    Risk,
    Window,
    Windows,
)

DATA_SOURCE = "Open-Meteo (CAMS)"


@dataclass(frozen=True)
class PlannerDependencies:
    """External services and settings required to build a plan."""

    place_finder: PlaceFinder
    air_data_source: AirDataSource
    llm_client: LLMClient | None
    settings: Settings


@dataclass(frozen=True)
class _AirQualitySummary:
    current: HourlyReading
    pm25_mean: float
    pm10_mean: float
    current_aqi: int
    band: Band
    windows: Windows


async def build_plan(request: PlanRequest, deps: PlannerDependencies) -> PlanResponse:
    """Build a validated plan from canonical location and air-quality data."""
    place = await deps.place_finder(request.city)
    series = await deps.air_data_source(place.latitude, place.longitude)
    air = _summarize_air_quality(series)
    context = build_context(request, air.band, air.windows)
    selected = select_actions(context)
    llm_result, advice_reasons = await _generate_plan_wording(
        request, deps, place, air, context, selected
    )
    return _assemble_plan_response(place, air, context, selected, advice_reasons, llm_result)


def _summarize_air_quality(series: HourlySeries) -> _AirQualitySummary:
    readings, current_index = _current_readings(series)
    current = readings[current_index]
    recent = [item for item in readings[: current_index + 1] if _has_values(item)]
    if not recent:
        raise UpstreamError("Air-quality service returned no usable readings")
    pm25_mean = aqi.trailing_24h_mean(
        [item.pm25 for item in recent[-aqi.HOURS_PER_DAY :] if item.pm25 is not None]
    )
    pm10_mean = aqi.trailing_24h_mean(
        [item.pm10 for item in recent[-aqi.HOURS_PER_DAY :] if item.pm10 is not None]
    )
    current_aqi = aqi.calculate_aqi(pm25_mean, pm10_mean)
    band = Band(aqi.band_for_aqi(current_aqi))
    best, worst = aqi.find_windows(
        [item.pm25 for item in readings[current_index : current_index + aqi.HOURS_PER_DAY]],
        current.timestamp.hour,
    )
    windows = Windows(
        best=Window.model_validate(best) if best is not None else None,
        worst=Window.model_validate(worst) if worst is not None else None,
    )
    return _AirQualitySummary(current, pm25_mean, pm10_mean, current_aqi, band, windows)


async def _generate_plan_wording(
    request: PlanRequest,
    deps: PlannerDependencies,
    place: Place,
    air: _AirQualitySummary,
    context: dict[str, Any],
    selected: dict[str, list[Action]],
) -> tuple[LLMResult, dict[str, str]]:
    selected_ids = [action.action_id for actions in selected.values() for action in actions]
    advice_reasons = {
        action.action_id: why_this_advice(action.action_id, context)
        for actions in selected.values()
        for action in actions
    }
    payload = build_payload(
        ", ".join(part for part in (place.name, place.region, place.country) if part),
        air.current_aqi,
        air.band,
        risk_for(context["effective_level"]),
        request.household,
        request,
        air.windows,
        selected,
    )
    llm_result = await generate_llm_result(
        deps.llm_client,
        payload,
        selected_ids,
        plan_hash(selected, air.band, request.language),
    )
    return llm_result, advice_reasons


def _assemble_plan_response(
    place: Place,
    air: _AirQualitySummary,
    context: dict[str, Any],
    selected: dict[str, list[Action]],
    advice_reasons: dict[str, str],
    llm_result: LLMResult,
) -> PlanResponse:
    summary = llm_result.summary or fallback_summary(
        place, air.band, air.current_aqi, risk_for(context["effective_level"])
    )
    return PlanResponse(
        location=_location_response(place),
        air=_air_data_response(air),
        risk=_risk_response(context),
        windows=air.windows,
        summary=summary,
        sections=compose_sections(selected, llm_result.items, advice_reasons),
        alerts=static_alerts(context),
        disclaimer=DISCLAIMER,
        meta={
            "generated_by": llm_result.generated_by,
            "data_source": DATA_SOURCE,
            "cached": False,
        },
    )


def _location_response(place: Place) -> Location:
    return Location(
        name=place.name,
        region=place.region,
        country=place.country,
        latitude=place.latitude,
        longitude=place.longitude,
    )


def _air_data_response(air: _AirQualitySummary) -> AirData:
    return AirData(
        aqi=air.current_aqi,
        band=air.band,
        pm25_now=air.current.pm25,
        pm10_now=air.current.pm10,
        pm25_24h_mean=air.pm25_mean,
        pm10_24h_mean=air.pm10_mean,
        as_of=air.current.timestamp.isoformat(),
        source=DATA_SOURCE,
    )


def _risk_response(context: dict[str, Any]) -> Risk:
    effective_level = context["effective_level"]
    return Risk(
        label=risk_for(effective_level),
        effective_level=effective_level,
        reasons=trigger_reason(context),
    )


def _current_readings(series: HourlySeries) -> tuple[tuple[HourlyReading, ...], int]:
    """Choose the latest complete observation at or before local current time."""
    local_now = datetime(1970, 1, 1) + timedelta(seconds=time() + series.utc_offset_seconds)
    readings = series.readings
    complete_indexes = [index for index, item in enumerate(readings) if _has_values(item)]
    if not complete_indexes:
        raise UpstreamError("Air-quality service returned no usable readings")
    eligible = [index for index in complete_indexes if readings[index].timestamp <= local_now]
    return readings, eligible[-1] if eligible else complete_indexes[0]


def _has_values(reading: HourlyReading) -> bool:
    """Return whether a reading has both required particulate concentrations."""
    return reading.pm25 is not None and reading.pm10 is not None
