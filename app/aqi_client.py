"""Open-Meteo hourly air-quality client."""

from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from typing import Protocol

import httpx

from app.cache import TTLCache
from app.config import get_settings
from app.errors import UpstreamError

AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
UPSTREAM_TIMEOUT_SECONDS = 10.0
AQI_CACHE_TTL_SECONDS = get_settings().aqi_cache_ttl_seconds
COORDINATE_PRECISION = 2
PAST_DAYS = 1
FORECAST_DAYS = 2


@dataclass(frozen=True)
class HourlyReading:
    """Particulate readings at a local timestamp; null values mean missing data."""

    timestamp: datetime
    pm25: float | None
    pm10: float | None


@dataclass(frozen=True)
class HourlySeries:
    """Hourly readings and the timezone used to produce them."""

    readings: tuple[HourlyReading, ...]
    timezone: str
    utc_offset_seconds: int = 0


class AirDataSource(Protocol):
    """Callable interface for fetching hourly air-quality data."""

    async def __call__(self, lat: float, lon: float) -> HourlySeries: ...


_AIR_QUALITY_CACHE: TTLCache[tuple[float, float], HourlySeries] = TTLCache(AQI_CACHE_TTL_SECONDS)


async def fetch_hourly(
    lat: float,
    lon: float,
    transport: httpx.AsyncBaseTransport | None = None,
) -> HourlySeries:
    """Fetch and cache hourly PM2.5 and PM10 observations and forecasts."""
    cache_key = (round(lat, COORDINATE_PRECISION), round(lon, COORDINATE_PRECISION))
    cached_series = _AIR_QUALITY_CACHE.get(cache_key)
    if cached_series is not None:
        return cached_series

    try:
        async with httpx.AsyncClient(
            timeout=UPSTREAM_TIMEOUT_SECONDS, transport=transport
        ) as client:
            response = await client.get(
                AIR_QUALITY_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "hourly": "pm2_5,pm10",
                    "past_days": PAST_DAYS,
                    "forecast_days": FORECAST_DAYS,
                    "timezone": "auto",
                },
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise UpstreamError("Air-quality service is unavailable") from exc

    if not isinstance(payload, dict):
        raise UpstreamError("Air-quality service returned an invalid response")
    series = _parse_series(payload)
    _AIR_QUALITY_CACHE.set(cache_key, series)
    return series


def _parse_series(payload: dict[str, object]) -> HourlySeries:
    """Parse Open-Meteo's parallel hourly arrays into immutable readings."""
    hourly = payload.get("hourly")
    timezone = payload.get("timezone")
    if not isinstance(hourly, dict) or not isinstance(timezone, str):
        raise UpstreamError("Air-quality service returned an invalid response")
    times = hourly.get("time")
    pm25_values = hourly.get("pm2_5")
    pm10_values = hourly.get("pm10")
    utc_offset_seconds = payload.get("utc_offset_seconds", 0)
    if not all(isinstance(values, list) for values in (times, pm25_values, pm10_values)):
        raise UpstreamError("Air-quality service returned invalid hourly data")
    if not isinstance(utc_offset_seconds, int) or isinstance(utc_offset_seconds, bool):
        raise UpstreamError("Air-quality service returned an invalid timezone offset")
    if not times or len(times) != len(pm25_values) or len(times) != len(pm10_values):
        raise UpstreamError("Air-quality service returned mismatched hourly data")

    readings = tuple(
        HourlyReading(
            timestamp=_parse_timestamp(timestamp),
            pm25=_parse_concentration(pm25),
            pm10=_parse_concentration(pm10),
        )
        for timestamp, pm25, pm10 in zip(times, pm25_values, pm10_values, strict=True)
    )
    return HourlySeries(
        readings=readings,
        timezone=timezone,
        utc_offset_seconds=utc_offset_seconds,
    )


def _parse_timestamp(value: object) -> datetime:
    """Parse an ISO 8601 timestamp, preserving its local timezone offset if present."""
    if not isinstance(value, str):
        raise UpstreamError("Air-quality service returned an invalid timestamp")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise UpstreamError("Air-quality service returned an invalid timestamp") from exc


def _parse_concentration(value: object) -> float | None:
    """Parse a concentration while preserving API nulls as missing values."""
    if value is None:
        return None
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise UpstreamError("Air-quality service returned an invalid concentration")
    try:
        concentration = float(value)
    except OverflowError as exc:
        raise UpstreamError("Air-quality service returned an invalid concentration") from exc
    if not isfinite(concentration):
        raise UpstreamError("Air-quality service returned an invalid concentration")
    return concentration
