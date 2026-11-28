"""AQI and time-window unit tests."""

import pytest

from app.aqi import band_for_aqi, cpcb_sub_index, find_windows, overall_aqi, trailing_24h_mean


@pytest.mark.parametrize(
    ("pm25", "expected"),
    [
        (30, "good"),
        (31, "satisfactory"),
        (60, "satisfactory"),
        (61, "moderate"),
        (90, "moderate"),
        (91, "poor"),
        (120, "poor"),
        (121, "very_poor"),
        (250, "very_poor"),
        (251, "severe"),
    ],
)
def test_aqi_boundaries(pm25: float, expected: str) -> None:
    assert band_for_aqi(overall_aqi(pm25, 0)) == expected


@pytest.mark.parametrize(
    ("aqi", "band"),
    [
        (50, "good"),
        (51, "satisfactory"),
        (100, "satisfactory"),
        (101, "moderate"),
        (200, "moderate"),
        (201, "poor"),
        (300, "poor"),
        (301, "very_poor"),
        (400, "very_poor"),
        (401, "severe"),
    ],
)
def test_band_boundaries(aqi: int, band: str) -> None:
    assert band_for_aqi(aqi) == band


def test_far_above_range_clamps_to_500() -> None:
    assert cpcb_sub_index(1000, "pm25") == 500
    assert cpcb_sub_index(1000, "pm10") == 500
    assert overall_aqi(1000, 1000) == 500


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_invalid_concentration_raises(value: float) -> None:
    with pytest.raises(ValueError):
        cpcb_sub_index(value, "pm25")


def test_trailing_mean() -> None:
    assert trailing_24h_mean([10.0] * 23 + [30.0]) == 10.83


def test_find_windows_returns_meaningful_best_and_worst() -> None:
    values = [40.0] * 24
    values[12] = 100.0
    best, worst = find_windows(values)
    assert best is not None
    assert worst is not None
    assert worst["mean_pm25"] > best["mean_pm25"]


def test_find_windows_flat_day_is_null() -> None:
    assert find_windows([50.0] * 24) == (None, None)


def test_find_windows_missing_data_is_null() -> None:
    assert find_windows([50.0] * 10) == (None, None)
