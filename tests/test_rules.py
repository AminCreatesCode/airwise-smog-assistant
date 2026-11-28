"""Rules engine golden scenario tests."""

from app.catalog import CATALOG
from app.rules import (
    build_context,
    risk_for,
    select_actions,
    static_alerts,
    trigger_registry,
    why_this_advice,
)
from app.schemas import PlanRequest


def make_request(**overrides: object) -> PlanRequest:
    data: dict[str, object] = {
        "city": "New Delhi",
        "commute_mode": "work_from_home",
        "cooking_fuel": "lpg",
        "winter_heating": "none",
        "budget": "medium",
    }
    data.update(overrides)
    return PlanRequest.model_validate(data)


def ids(sections: dict[str, list[object]]) -> set[str]:
    return {action.action_id for actions in sections.values() for action in actions}


def test_every_catalog_action_has_trigger() -> None:
    assert set(CATALOG) == set(trigger_registry)


def test_golden_good_healthy_adult_work_from_home_only_r1_and_a9() -> None:
    sections = select_actions(build_context(make_request(), "good", None))
    assert ids(sections) == {"check_aqi_before_outdoor", "no_open_burning"}


def test_golden_moderate_with_children_becomes_high_and_selects_r4_and_r6() -> None:
    context = build_context(make_request(household={"has_children": True}), "moderate", None)
    assert risk_for(context["effective_level"]) == "High"
    selected = ids(select_actions(context))
    assert "limit_child_outdoor_play" in selected
    assert "wear_fitted_respirator" in selected


def test_golden_severe_elderly_biomass_low_budget_profile() -> None:
    profile = make_request(
        household={"has_elderly": True, "has_respiratory_or_heart_condition": True},
        cooking_fuel="biomass",
        budget="low",
    )
    sections = select_actions(build_context(profile, "severe", None))
    selected = ids(sections)
    assert "combustion_ventilation_safety" in selected
    assert "follow_medical_plan" in selected
    assert "switch_clean_cooking_fuel" in selected
    assert "limit_outdoor_time_sensitive_adults" in selected
    assert "wear_fitted_respirator" in selected
    assert "diy_box_fan_filter" in selected
    assert "choose_sized_purifier" not in selected
    assert "run_purifier_properly" not in selected
    assert "seal_gaps_safely" not in selected


def test_golden_has_purifier_selects_i3_only() -> None:
    context = build_context(make_request(has_purifier=True, budget="low"), "poor", None)
    selected = ids(select_actions(context))
    assert "run_purifier_properly" in selected
    assert "diy_box_fan_filter" not in selected
    assert "choose_sized_purifier" not in selected


def test_golden_missing_windows_remove_r3_r7_and_i2() -> None:
    selected = ids(select_actions(build_context(make_request(), "moderate", None)))
    assert "shift_outdoor_to_best_window" not in selected
    assert "avoid_worst_window" not in selected
    assert "ventilate_in_best_window" not in selected


def test_section_caps_and_pinned_actions() -> None:
    profile = make_request(
        household={
            "has_children": True,
            "has_elderly": True,
            "has_pregnant": True,
            "has_respiratory_or_heart_condition": True,
        },
        cooking_fuel="biomass",
        winter_heating="biomass_or_coal",
        commute_mode="car",
        outdoor_exercise=True,
        budget="low",
    )
    sections = select_actions(build_context(profile, "severe", None))
    assert len(sections["daily_routine"]) <= 5
    assert len(sections["indoor"]) <= 5
    assert len(sections["alternatives"]) <= 4
    assert "combustion_ventilation_safety" in ids(sections)


def test_poor_air_keeps_community_action_when_alternatives_cap_is_reached() -> None:
    context = build_context(make_request(commute_mode="car"), "poor", None)
    alternatives = select_actions(context)["alternatives"]
    selected_ids = {action.action_id for action in alternatives}

    assert len(alternatives) == 4
    assert selected_ids & {"community_buddy_system", "report_pollution_sources"}
    assert "avoid_idling" not in selected_ids


def test_static_alerts_are_effective_level_based() -> None:
    severe = build_context(make_request(), "severe", None)
    very_poor = build_context(make_request(), "very_poor", None)
    assert len(static_alerts(severe)) == 2
    assert len(static_alerts(very_poor)) == 1


def test_catalog_text_is_complete() -> None:
    for action in CATALOG.values():
        assert action.title
        assert action.text
        assert action.why
        assert action.impact.value in {"high", "medium", "low"}
        assert action.scope.value in {"personal_exposure", "community_emissions", "both"}


def test_catalog_consistency_every_action_unique_complete_and_triggered() -> None:
    action_ids = list(CATALOG)
    assert len(action_ids) == len(set(action_ids))

    for key, action in CATALOG.items():
        assert action.action_id == key
        assert action.action_id.strip()
        assert action.title.strip()
        assert action.text.strip()
        assert action.why.strip()
        assert action.impact.value in {"high", "medium", "low"}
        assert action.scope.value in {"personal_exposure", "community_emissions", "both"}
        assert action.action_id in trigger_registry


def test_why_this_advice_includes_relevant_profile_facts() -> None:
    profile = make_request(household={"has_children": True})
    context = build_context(profile, "very_poor", None)

    assert why_this_advice("limit_child_outdoor_play", context) == (
        "Because AQI is Very Poor and your household includes children"
    )


def test_determinism() -> None:
    context = build_context(make_request(), "poor", None)
    first = select_actions(context)
    second = select_actions(context)
    assert first == second
    assert ids(first) == ids(second)


def test_build_context_accepts_mapping_and_exposes_risk_labels() -> None:
    context = build_context(
        {
            "household": {"has_pregnant": True},
            "commute_mode": "walk",
            "cooking_fuel": "induction_electric",
            "winter_heating": "none",
            "budget": "high",
            "has_purifier": True,
            "outdoor_exercise": True,
        },
        "moderate",
        {"best": {"start_hour": 6, "end_hour": 8}, "worst": None},
    )
    assert context["effective_level"] == 3
    assert context["windows_available"] is False
    assert risk_for(0) == "Low"
    assert risk_for(2) == "Elevated"
    assert risk_for(4) == "Very high"
    assert risk_for(5) == "Severe"
