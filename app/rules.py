"""Deterministic recommendation rules."""

from collections.abc import Callable, Mapping
from typing import Any

from app.catalog import CATALOG, Action
from app.schemas import Band, PlanRequest

SECTION_CAPS = {"daily_routine": 5, "indoor": 5, "alternatives": 4}
IMPACT_ORDER = {"high": 0, "medium": 1, "low": 2}
PINNED = {"s1": "combustion_ventilation_safety", "r8": "follow_medical_plan"}
COMMUNITY_ACTIONS = {"community_buddy_system", "report_pollution_sources"}
COMMUNITY_ACTION_MIN_BAND = 3


def _profile_value(profile: Any, key: str, default: Any = None) -> Any:
    if isinstance(profile, Mapping):
        return profile.get(key, default)
    return getattr(profile, key, default)


def _band_details(band: Band | str) -> tuple[str, int]:
    band_name = band.value if isinstance(band, Band) else str(band)
    band_index = {
        "good": 0,
        "satisfactory": 1,
        "moderate": 2,
        "poor": 3,
        "very_poor": 4,
        "severe": 5,
    }[band_name]
    return band_name, band_index


def _profile_values(
    profile: PlanRequest | Mapping[str, Any],
) -> tuple[Any, Any, Any, Any, Any, Any, Any]:
    if isinstance(profile, PlanRequest):
        return (
            profile.household,
            profile.commute_mode.value,
            profile.cooking_fuel.value,
            profile.winter_heating.value,
            profile.budget.value,
            profile.has_purifier,
            profile.outdoor_exercise,
        )

    household = profile.get("household", profile)
    commute = profile.get("commute_mode", "")
    cooking = profile.get("cooking_fuel", "")
    heating = profile.get("winter_heating", "")
    budget = profile.get("budget", "")
    purifier = profile.get("has_purifier", False)
    exercise = profile.get("outdoor_exercise", False)
    if hasattr(commute, "value"):
        commute = commute.value
    if hasattr(cooking, "value"):
        cooking = cooking.value
    if hasattr(heating, "value"):
        heating = heating.value
    if hasattr(budget, "value"):
        budget = budget.value
    return household, commute, cooking, heating, budget, purifier, exercise


def _household_flags(household: Any) -> dict[str, Any]:
    return {
        "has_children": _profile_value(household, "has_children", False),
        "has_elderly": _profile_value(household, "has_elderly", False),
        "has_pregnant": _profile_value(household, "has_pregnant", False),
        "has_respiratory_or_heart_condition": _profile_value(
            household, "has_respiratory_or_heart_condition", False
        ),
    }


def _lifestyle_context(
    commute: Any,
    cooking: Any,
    heating: Any,
    budget: Any,
    purifier: Any,
    exercise: Any,
    windows: Mapping[str, Any] | Any,
) -> dict[str, Any]:
    return {
        "commute": commute,
        "commute_mode": commute,
        "cooking_fuel": cooking,
        "winter_heating": heating,
        "budget": budget,
        "has_purifier": purifier,
        "outdoor_exercise": exercise,
        "windows": windows,
        "windows_available": _windows_available(windows),
    }


def build_context(
    profile: PlanRequest | Mapping[str, Any],
    band: Band | str,
    windows: Mapping[str, Any] | Any = None,
) -> dict[str, Any]:
    """Build a pure, serializable context from the request and AQI band."""
    band_name, band_index = _band_details(band)
    household, commute, cooking, heating, budget, purifier, exercise = _profile_values(profile)

    vulnerable = any(
        _profile_value(household, key)
        for key in (
            "has_children",
            "has_elderly",
            "has_pregnant",
            "has_respiratory_or_heart_condition",
        )
    )
    effective_level = band_index + (1 if vulnerable and band_index >= 2 else 0)
    effective_level = min(effective_level, 5)

    context = {
        "band": band_name,
        "band_index": band_index,
        "band_label": _band_label(band_name),
        "effective_level": effective_level,
        "vulnerable": vulnerable,
        "household": household,
    }
    context.update(_household_flags(household))
    context.update(
        _lifestyle_context(commute, cooking, heating, budget, purifier, exercise, windows)
    )
    return context


def _band_label(band: str) -> str:
    return {
        "good": "Good",
        "satisfactory": "Satisfactory",
        "moderate": "Moderate",
        "poor": "Poor",
        "very_poor": "Very Poor",
        "severe": "Severe",
    }[band]


def _windows_available(windows: Mapping[str, Any] | Any) -> bool:
    if isinstance(windows, Mapping):
        return bool(windows.get("best") and windows.get("worst"))
    if windows is None:
        return False
    return bool(getattr(windows, "best", None) and getattr(windows, "worst", None))


def risk_for(effective_level: int) -> str:
    """Return the risk label for an effective level."""
    if effective_level <= 1:
        return "Low"
    if effective_level == 2:
        return "Elevated"
    if effective_level == 3:
        return "High"
    if effective_level == 4:
        return "Very high"
    return "Severe"


def trigger_reason(context: Mapping[str, Any]) -> list[str]:
    """Build short, deterministic reasons for the risk."""
    reasons = [f"AQI is {_band_label(context['band']).replace('Very Poor', 'Very Poor')}"]
    if context["has_children"]:
        reasons.append("Household includes children")
    if context["has_elderly"]:
        reasons.append("Household includes an elderly person")
    if context["has_pregnant"]:
        reasons.append("Household includes a pregnant person")
    if context["has_respiratory_or_heart_condition"]:
        reasons.append("Household includes someone with a respiratory or heart condition")
    return reasons


def _eff(context: Mapping[str, Any], minimum: int) -> bool:
    return context["effective_level"] >= minimum


def _windows(context: Mapping[str, Any]) -> bool:
    return context["windows_available"]


def combustion_active(context: Mapping[str, Any]) -> bool:
    return (
        context["cooking_fuel"] in {"biomass", "kerosene_or_coal"}
        or context["winter_heating"] == "biomass_or_coal"
    )


TRIGGER_REGISTRY: dict[str, Callable[[Mapping[str, Any]], bool]] = {
    "check_aqi_before_outdoor": lambda context: True,
    "move_exercise_indoors": lambda context: context["outdoor_exercise"] and _eff(context, 3),
    "shift_outdoor_to_best_window": lambda context: _eff(context, 2) and _windows(context),
    "limit_child_outdoor_play": lambda context: context["has_children"] and _eff(context, 3),
    "limit_outdoor_time_sensitive_adults": lambda context: (
        (context["has_elderly"] or context["has_respiratory_or_heart_condition"])
        and _eff(context, 3)
    ),
    "wear_fitted_respirator": lambda context: (
        _eff(context, 3)
        or (_eff(context, 2) and context["commute"] in {"walk", "bicycle", "two_wheeler"})
    ),
    "avoid_worst_window": lambda context: _eff(context, 2) and _windows(context),
    "follow_medical_plan": lambda context: (
        context["has_respiratory_or_heart_condition"] and _eff(context, 2)
    ),
    "close_windows_at_peak": lambda context: _eff(context, 2),
    "ventilate_in_best_window": lambda context: _eff(context, 2) and _windows(context),
    "run_purifier_properly": lambda context: context["has_purifier"] and _eff(context, 2),
    "diy_box_fan_filter": lambda context: (
        not context["has_purifier"] and context["budget"] == "low" and _eff(context, 3)
    ),
    "choose_sized_purifier": lambda context: (
        not context["has_purifier"] and context["budget"] in {"medium", "high"} and _eff(context, 3)
    ),
    "exhaust_while_cooking": lambda context: (
        context["cooking_fuel"] not in {"induction_electric"} and _eff(context, 2)
    ),
    "no_indoor_smoke": lambda context: _eff(context, 2),
    "wet_clean": lambda context: _eff(context, 2),
    "seal_gaps_safely": lambda context: _eff(context, 3) and not combustion_active(context),
    "plants_not_a_fix": lambda context: _eff(context, 2),
    "combustion_ventilation_safety": combustion_active,
    "switch_clean_cooking_fuel": lambda context: (
        context["cooking_fuel"] in {"biomass", "kerosene_or_coal"}
    ),
    "clean_winter_heating": lambda context: context["winter_heating"] == "biomass_or_coal",
    "shift_to_public_transport": lambda context: (
        context["commute"] in {"car", "two_wheeler"} and context["band_index"] >= 2
    ),
    "carpool_or_trip_chain": lambda context: context["commute"] == "car",
    "work_from_home_on_severe_days": lambda context: (
        context["commute"] != "work_from_home" and context["band_index"] >= 4
    ),
    "avoid_idling": lambda context: context["commute"] in {"car", "two_wheeler"},
    "keep_vehicle_pollution_certified": lambda context: (
        context["commute"] in {"car", "two_wheeler"}
    ),
    "walk_or_cycle_when_clean": lambda context: (
        context["band_index"] <= 1
        and context["commute"] in {"car", "two_wheeler", "public_transport"}
    ),
    "no_open_burning": lambda context: True,
    "community_buddy_system": lambda context: context["band_index"] >= 3,
    "report_pollution_sources": lambda context: context["band_index"] >= 3,
}
trigger_registry = TRIGGER_REGISTRY


def _selected_ids(context: Mapping[str, Any]) -> set[str]:
    return {action_id for action_id, trigger in TRIGGER_REGISTRY.items() if trigger(context)}


def select_actions(context: Mapping[str, Any]) -> dict[str, list[Action]]:
    """Select and cap triggered actions by section."""
    selected = _selected_ids(context)
    result: dict[str, list[Action]] = {
        "daily_routine": [],
        "indoor": [],
        "alternatives": [],
    }
    for action in CATALOG.values():
        if action.action_id in selected:
            result[action.category.value].append(action)

    pinned_ids = set(PINNED.values())
    for category, actions in result.items():
        pinned = [action for action in actions if action.action_id in pinned_ids]
        rest = [action for action in actions if action.action_id not in pinned_ids]
        rest.sort(
            key=lambda action: (
                IMPACT_ORDER[action.impact.value],
                list(CATALOG).index(action.action_id),
            )
        )
        pinned.sort(key=lambda action: list(CATALOG).index(action.action_id))
        ordered = pinned + rest
        capped = ordered[: SECTION_CAPS[category]]
        if (
            category == "alternatives"
            and context["band_index"] >= COMMUNITY_ACTION_MIN_BAND
            and not any(action.action_id in COMMUNITY_ACTIONS for action in capped)
        ):
            required_action = next(
                (action for action in ordered if action.action_id in COMMUNITY_ACTIONS),
                None,
            )
            replace_index = next(
                (
                    index
                    for index in range(len(capped) - 1, -1, -1)
                    if capped[index].action_id not in pinned_ids
                ),
                None,
            )
            if required_action is not None and replace_index is not None:
                capped[replace_index] = required_action
        result[category] = capped
    return result


def static_alerts(context: Mapping[str, Any]) -> list[str]:
    """Return static health alerts and the always-present disclaimer separately."""
    alerts: list[str] = []
    effective = context["effective_level"]
    if effective >= 4:
        alerts.append(
            "Air quality is very poor. Limit outdoor time, especially for children, "
            "older adults and anyone with heart or lung conditions."
        )
    if effective == 5:
        alerts.append("Consider avoiding outdoor activity altogether until readings improve.")
    return alerts


def why_this_advice(action_id: str, context: Mapping[str, Any]) -> str:
    """Build an action-specific deterministic explanation."""
    action = CATALOG[action_id]
    facts: list[str] = []
    for key in action.factor_keys:
        if key == "children" and context["has_children"]:
            facts.append("your household includes children")
        elif key == "elderly" and context["has_elderly"]:
            facts.append("your household includes an elderly person")
        elif key == "condition" and context["has_respiratory_or_heart_condition"]:
            facts.append("your household includes someone with a heart or lung condition")
        elif key == "purifier" and context["has_purifier"]:
            facts.append("you have an air purifier")
        elif key == "budget":
            facts.append(f"your budget is {context['budget']}")
        elif key == "cooking_fuel":
            facts.append(f"your cooking fuel is {context['cooking_fuel'].replace('_', ' ')}")
        elif key == "winter_heating":
            facts.append(f"your winter heating is {context['winter_heating'].replace('_', ' ')}")
        elif key == "commute":
            facts.append(f"you commute by {context['commute'].replace('_', ' ')}")

    band_fact = f"AQI is {_band_label(context['band'])}"
    if facts:
        return f"Because {band_fact} and {' and '.join(dict.fromkeys(facts))}"
    return f"Because {band_fact}"


DISCLAIMER = (
    "General guidance only. This is not medical advice. Talk to a doctor about health concerns."
)
