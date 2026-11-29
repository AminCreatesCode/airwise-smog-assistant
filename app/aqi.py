"""Pure CPCB air-quality calculations."""

from collections.abc import Sequence
from math import isfinite
from typing import Any

HOURS_PER_DAY = 24
WINDOW_START_HOUR = 6
WINDOW_END_HOUR = 21
WINDOW_LENGTH_HOURS = 2
MAX_AQI = 500
GOOD_AQI_MAX = 50
SATISFACTORY_AQI_MAX = 100
MODERATE_AQI_MAX = 200
POOR_AQI_MAX = 300
VERY_POOR_AQI_MAX = 400

SEVERE_SCALE_MAX_PM25 = 380.0
SEVERE_SCALE_MAX_PM10 = 510.0
MIN_WINDOW_SPREAD_UGM3 = 10.0

CPCB_BREAKPOINTS: dict[str, tuple[tuple[float, float, float, float], ...]] = {
    "pm25": (
        (0, 30, 0, GOOD_AQI_MAX),
        (31, 60, 51, SATISFACTORY_AQI_MAX),
        (61, 90, 101, MODERATE_AQI_MAX),
        (91, 120, 201, POOR_AQI_MAX),
        (121, 250, 301, VERY_POOR_AQI_MAX),
        (251, SEVERE_SCALE_MAX_PM25, 401, MAX_AQI),
    ),
    "pm10": (
        (0, 50, 0, GOOD_AQI_MAX),
        (51, 100, 51, SATISFACTORY_AQI_MAX),
        (101, 250, 101, MODERATE_AQI_MAX),
        (251, 350, 201, POOR_AQI_MAX),
        (351, 430, 301, VERY_POOR_AQI_MAX),
        (431, SEVERE_SCALE_MAX_PM10, 401, MAX_AQI),
    ),
}


def _validate_concentration(value: float) -> float:
    concentration = float(value)
    if not isfinite(concentration) or concentration < 0:
        raise ValueError("PM concentrations must be finite and non-negative")
    return concentration


def cpcb_sub_index(concentration: float, pollutant: str) -> int:
    """Calculate a CPCB sub-index for PM2.5 or PM10."""
    concentration = _validate_concentration(concentration)
    key = pollutant.lower().replace(".", "").replace(" ", "")
    if key not in {"pm25", "pm10"}:
        raise ValueError("pollutant must be pm25 or pm10")
    for bp_lo, bp_hi, i_lo, i_hi in CPCB_BREAKPOINTS[key]:
        if concentration >= bp_lo and concentration <= bp_hi:
            value = (i_hi - i_lo) / (bp_hi - bp_lo) * (concentration - bp_lo) + i_lo
            return round(min(value, MAX_AQI))
    bp_lo, _, i_lo, i_hi = CPCB_BREAKPOINTS[key][-1]
    bp_hi = SEVERE_SCALE_MAX_PM25 if key == "pm25" else SEVERE_SCALE_MAX_PM10
    value = (i_hi - i_lo) / (bp_hi - bp_lo) * (concentration - bp_lo) + i_lo
    return round(min(value, MAX_AQI))


def sub_index(concentration: float, pollutant: str) -> int:
    """Backward-compatible short name for CPCB sub-index."""
    return cpcb_sub_index(concentration, pollutant)


def calculate_aqi(pm25: float, pm10: float) -> int:
    """Calculate overall AQI as the maximum of PM sub-indices."""
    pm25_index = cpcb_sub_index(pm25, "pm25")
    pm10_index = cpcb_sub_index(pm10, "pm10")
    return max(pm25_index, pm10_index)


def overall_aqi(pm25: float, pm10: float) -> int:
    """Alias for calculate_aqi."""
    return calculate_aqi(pm25, pm10)


def band_for_aqi(aqi: int) -> str:
    """Return the CPCB band for an AQI value."""
    if not isinstance(aqi, int) or isinstance(aqi, bool):
        raise ValueError("AQI must be an integer")
    if aqi < 0:
        raise ValueError("AQI must be non-negative")
    if aqi <= GOOD_AQI_MAX:
        return "good"
    if aqi <= SATISFACTORY_AQI_MAX:
        return "satisfactory"
    if aqi <= MODERATE_AQI_MAX:
        return "moderate"
    if aqi <= POOR_AQI_MAX:
        return "poor"
    if aqi <= VERY_POOR_AQI_MAX:
        return "very_poor"
    return "severe"


def trailing_24h_mean(values: Sequence[float]) -> float:
    """Mean of the trailing 24 hours, or available observations."""
    if not values:
        raise ValueError("concentration data is missing")
    recent = list(values)[-HOURS_PER_DAY:]
    return round(sum(_validate_concentration(value) for value in recent) / len(recent), 2)


def trailing_mean(values: Sequence[float]) -> float:
    """Alias for trailing_24h_mean."""
    return trailing_24h_mean(values)


def aqi_from_concentrations(pm25: float, pm10: float) -> int:
    """Alias for calculate_aqi."""
    return calculate_aqi(pm25, pm10)


def cpcb_aqi(pm25: float, pm10: float) -> int:
    """Alias for calculate_aqi."""
    return calculate_aqi(pm25, pm10)


def find_windows(
    pm25_values: Sequence[Any],
    start_hour: int = 0,
) -> tuple[dict[str, float | int] | None, dict[str, float | int] | None]:
    """Find meaningful two-hour best and worst forecast windows."""
    if len(pm25_values) < HOURS_PER_DAY:
        return None, None

    means: list[tuple[float, int]] = []
    for index in range(len(pm25_values) - WINDOW_LENGTH_HOURS + 1):
        hour = (start_hour + index) % HOURS_PER_DAY
        if hour < WINDOW_START_HOUR or hour + WINDOW_LENGTH_HOURS > WINDOW_END_HOUR:
            continue
        try:
            first = float(pm25_values[index])
            second = float(pm25_values[index + WINDOW_LENGTH_HOURS - 1])
        except (TypeError, ValueError):
            return None, None
        if not isfinite(first) or not isfinite(second) or first < 0 or second < 0:
            return None, None
        means.append(((first + second) / WINDOW_LENGTH_HOURS, hour))

    if not means:
        return None, None
    best_mean, best_hour = min(means, key=lambda item: item[0])
    worst_mean, worst_hour = max(means, key=lambda item: item[0])
    if worst_mean - best_mean < MIN_WINDOW_SPREAD_UGM3:
        return None, None
    best = {
        "start_hour": best_hour,
        "end_hour": (best_hour + WINDOW_LENGTH_HOURS) % HOURS_PER_DAY,
        "mean_pm25": round(best_mean, 2),
    }
    worst = {
        "start_hour": worst_hour,
        "end_hour": (worst_hour + WINDOW_LENGTH_HOURS) % HOURS_PER_DAY,
        "mean_pm25": round(worst_mean, 2),
    }
    return best, worst
