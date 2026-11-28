"""Open-Meteo city geocoding client."""

from dataclasses import dataclass
from math import isfinite
from typing import Protocol

import httpx

from app.cache import TTLCache
from app.errors import CityNotFound, UpstreamError

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
UPSTREAM_TIMEOUT_SECONDS = 10.0
GEOCODE_CACHE_TTL_SECONDS = 24 * 60 * 60


@dataclass(frozen=True)
class Place:
    """Canonical place and coordinates returned by the geocoder."""

    name: str
    region: str
    country: str
    latitude: float
    longitude: float


class PlaceFinder(Protocol):
    """Callable interface for finding a city."""

    async def __call__(self, city: str) -> Place: ...


_PLACE_CACHE: TTLCache[str, Place] = TTLCache(GEOCODE_CACHE_TTL_SECONDS)


async def find_place(
    city: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> Place:
    """Find a city's first Open-Meteo result, caching successful lookups."""
    cache_key = city.casefold()
    cached_place = _PLACE_CACHE.get(cache_key)
    if cached_place is not None:
        return cached_place

    try:
        async with httpx.AsyncClient(
            timeout=UPSTREAM_TIMEOUT_SECONDS, transport=transport
        ) as client:
            response = await client.get(
                GEOCODING_URL,
                params={"name": city, "count": 1, "language": "en", "format": "json"},
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise UpstreamError("Geocoding service is unavailable") from exc

    if not isinstance(payload, dict):
        raise UpstreamError("Geocoding service returned an invalid response")
    results = payload.get("results")
    if results is None or results == []:
        raise CityNotFound("No matching city was found")
    if not isinstance(results, list) or not isinstance(results[0], dict):
        raise UpstreamError("Geocoding service returned an invalid response")

    place = _parse_place(results[0])
    _PLACE_CACHE.set(cache_key, place)
    return place


def _parse_place(result: dict[str, object]) -> Place:
    """Validate and normalize one geocoding result."""
    name = result.get("name")
    latitude = result.get("latitude")
    longitude = result.get("longitude")
    if not isinstance(name, str) or not name:
        raise UpstreamError("Geocoding service returned an invalid place")
    if not _is_number(latitude) or not _is_number(longitude):
        raise UpstreamError("Geocoding service returned invalid coordinates")
    if not -90 <= float(latitude) <= 90 or not -180 <= float(longitude) <= 180:
        raise UpstreamError("Geocoding service returned invalid coordinates")
    return Place(
        name=name,
        region=_optional_text(result.get("admin1")),
        country=_optional_text(result.get("country")),
        latitude=float(latitude),
        longitude=float(longitude),
    )


def _is_number(value: object) -> bool:
    """Return whether a value is a finite numeric coordinate."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return isfinite(float(value))
    except OverflowError:
        return False


def _optional_text(value: object) -> str:
    """Return optional geocoding text or an empty string."""
    return value if isinstance(value, str) else ""
