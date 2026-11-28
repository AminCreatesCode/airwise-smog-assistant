# Rules specification

The rules engine decides what is recommended. It is deterministic, pure (no I/O) and
fully unit-tested. The LLM only rewrites the wording (see `LLM_CONTRACT.md`).

## 1. AQI computation (CPCB, India)

Inputs: hourly PM2.5 and PM10 (ug/m3). Current AQI uses the trailing 24-hour mean of each
pollutant (the CPCB convention). Also report the latest hourly values.

Breakpoints (lower to upper bound, inclusive):

| Band | AQI range | PM2.5 | PM10 |
|---|---|---|---|
| good | 0 to 50 | 0 to 30 | 0 to 50 |
| satisfactory | 51 to 100 | 31 to 60 | 51 to 100 |
| moderate | 101 to 200 | 61 to 90 | 101 to 250 |
| poor | 201 to 300 | 91 to 120 | 251 to 350 |
| very_poor | 301 to 400 | 121 to 250 | 351 to 430 |
| severe | 401 to 500 | 251 and above | 431 and above |

Sub-index for one pollutant with concentration `C` inside breakpoint range
`[BP_lo, BP_hi]` and AQI range `[I_lo, I_hi]`:

`I = (I_hi - I_lo) / (BP_hi - BP_lo) * (C - BP_lo) + I_lo`

- Overall AQI is the maximum of the PM2.5 and PM10 sub-indices, rounded to an integer.
- Severe band scaling ceiling is an assumption: `SEVERE_SCALE_MAX_PM25 = 380`,
  `SEVERE_SCALE_MAX_PM10 = 510`. Clamp the result to 500. Document this in the README.
- Negative or missing concentrations are invalid input and raise a domain error.
- Bands are determined from the final AQI using the AQI ranges above.

## 2. Time windows

From the next 24 local hours of PM2.5 forecast, considering hours 06:00 to 21:00 only:
- Best window: the 2-hour block with the lowest mean PM2.5.
- Worst window: the 2-hour block with the highest mean PM2.5.
- If the spread between worst and best is under `MIN_WINDOW_SPREAD_UGM3 = 10`, or data is
  missing, windows are null (air is steady, so timing does not matter much).
- When windows are null, actions R3, R7 and I2 are not selected.

## 3. Context

- `band_index`: good 0, satisfactory 1, moderate 2, poor 3, very_poor 4, severe 5.
- `vulnerable` is true if any of `has_children`, `has_elderly`, `has_pregnant`,
  `has_respiratory_or_heart_condition` is true.
- `effective_level` is `band_index`, plus 1 if `vulnerable` and `band_index >= 2`, capped at 5.
- Risk label from `effective_level`: 0 to 1 "Low", 2 "Elevated", 3 "High",
  4 "Very high", 5 "Severe".
- Risk reasons are short strings, for example "AQI is Poor" and "Household includes children".

## 4. Action catalog and triggers

`eff` means `effective_level`. `band` means `band_index`. Triggers are pure predicates in
`rules.py` registered by `action_id`. Text lives in `catalog.py`.

Slot: `any` anytime, `best` best window, `worst` worst window, `commute`, `cook`, `night`.
Scope: P personal exposure, C community emissions, B both.

### Daily routine
| Ref | action_id | Trigger | Impact | Scope | Slot | Why (shown to user) |
|---|---|---|---|---|---|---|
| R1 | `check_aqi_before_outdoor` | always | medium | P | any | Pollution changes through the day, so checking first lets you time outdoor activity and lower exposure. |
| R2 | `move_exercise_indoors` | `outdoor_exercise` and eff >= 3 | high | P | any | You breathe faster and deeper during exercise, so you inhale more fine particles per minute. |
| R3 | `shift_outdoor_to_best_window` | eff >= 2 and windows available | medium | P | best | Pollution is uneven across the day. The lowest forecast window can reduce exposure for the same activity. |
| R4 | `limit_child_outdoor_play` | `has_children` and eff >= 3 | high | P | any | Children breathe more air for their body size and their lungs are still developing. |
| R5 | `limit_outdoor_time_sensitive_adults` | (`has_elderly` or `has_respiratory_or_heart_condition`) and eff >= 3 | high | P | any | Older adults and people with heart or lung conditions are more likely to be affected by fine particles. |
| R6 | `wear_fitted_respirator` | eff >= 3, or eff >= 2 when commute is walk, bicycle or two_wheeler | high | P | commute | A well-fitted N95 or FFP2-class respirator filters most fine particles. Loose cloth or surgical masks filter far less. |
| R7 | `avoid_worst_window` | eff >= 2 and windows available | medium | P | worst | Skipping the most polluted hours for errands and outdoor time can cut a meaningful share of exposure. |
| R8 | `follow_medical_plan` | `has_respiratory_or_heart_condition` and eff >= 2 | high | P | any | Poor air can worsen existing conditions. Keep prescribed medicines at hand, follow your doctor's plan and seek care if symptoms worsen. |

### Indoor air
| Ref | action_id | Trigger | Impact | Scope | Slot | Why |
|---|---|---|---|---|---|---|
| I1 | `close_windows_at_peak` | eff >= 2 | high | P | worst | Closed windows during the most polluted hours reduce how much outdoor particulate enters your home. |
| I2 | `ventilate_in_best_window` | eff >= 2 and windows available | medium | P | best | Short airing when outdoor air is cleanest limits stale air and cooking fumes without letting in the worst pollution. |
| I3 | `run_purifier_properly` | `has_purifier` and eff >= 2 | high | P | any | A HEPA purifier running in a closed room can lower indoor fine particles, if the filter is fresh and the room size suits the unit. |
| I4 | `diy_box_fan_filter` | not `has_purifier`, budget low, eff >= 3 | medium | P | any | A box fan with a pleated furnace filter attached is a low-cost way to filter room air. |
| I5 | `choose_sized_purifier` | not `has_purifier`, budget medium or high, eff >= 3 | medium | P | any | A HEPA purifier with clean-air output matched to your room size is more likely to make a real difference. |
| I6 | `exhaust_while_cooking` | cooking_fuel is not induction_electric and eff >= 2 | medium | P | cook | Cooking releases fine particles and gases. A chimney or exhaust fan removes them before they spread through the home. |
| I7 | `no_indoor_smoke` | eff >= 2 | medium | P | any | Incense, mosquito coils, tobacco and burning fuel put particles straight into the air you breathe indoors. |
| I8 | `wet_clean` | eff >= 2 | low | P | any | Damp mopping and wiping avoids lifting settled dust back into the air the way dry sweeping does. |
| I9 | `seal_gaps_safely` | eff >= 3 and no combustion indoors (see S1) | low | P | any | Draft strips on doors and windows reduce leakage of outdoor air into the home. |
| I10 | `plants_not_a_fix` | eff >= 2 | low | P | any | Evidence suggests houseplants have little measurable effect on room air at normal densities. Rely on filtration, source control and ventilation timing instead. |
| S1 | `combustion_ventilation_safety` | cooking_fuel in (biomass, kerosene_or_coal) or winter_heating is biomass_or_coal | high | P | any | Burning fuel in a sealed room can build up carbon monoxide. Never seal off ventilation around a stove or heater. |

`combustion indoors` is true under the same condition as S1. If S1 triggers, I9 does not.

### Sustainable alternatives (includes community actions)
| Ref | action_id | Trigger | Impact | Scope | Slot | Why |
|---|---|---|---|---|---|---|
| A1 | `switch_clean_cooking_fuel` | cooking_fuel in (biomass, kerosene_or_coal) | high | B | cook | Cooking on solid or kerosene fuel is a major source of household particles. LPG or induction produces far less smoke where you breathe. |
| A2 | `clean_winter_heating` | winter_heating is biomass_or_coal | high | B | night | Burning wood or coal for warmth adds particles indoors and outdoors. Layered clothing and safe electric heating avoid that. |
| A3 | `shift_to_public_transport` | commute in (car, two_wheeler) and band >= 2 | medium | C | commute | Each shared trip takes a vehicle's exhaust and road dust off the street, so the benefit is collective. |
| A4 | `carpool_or_trip_chain` | commute is car | medium | C | commute | Fewer cars and fewer separate trips mean lower traffic emissions in your area. |
| A5 | `work_from_home_on_severe_days` | commute is not work_from_home and band >= 4 | medium | B | commute | Skipping the commute on the worst days cuts both your exposure and traffic emissions. Do this if your employer allows. |
| A6 | `avoid_idling` | commute in (car, two_wheeler) | low | C | commute | Engines emit while idling, so switching off at long stops avoids that pollution. |
| A7 | `keep_vehicle_pollution_certified` | commute in (car, two_wheeler) | low | C | any | A well-maintained engine with a valid pollution-under-control certificate tends to emit less. |
| A8 | `walk_or_cycle_when_clean` | band <= 1 and commute in (car, two_wheeler, public_transport) | low | B | commute | On clean-air days, short walking or cycling trips carry less exposure risk and cut trip emissions. |
| A9 | `no_open_burning` | always | medium | C | any | Burning leaves, waste or crop residue, and setting off firecrackers, releases large amounts of particles locally. Not burning stops them at the source. |
| A10 | `community_buddy_system` | band >= 3 | low | C | any | Checking on elderly or unwell neighbours and sharing AQI alerts within your building group or school helps people re-plan outdoor activity. |
| A11 | `report_pollution_sources` | band >= 3 | low | C | any | Reporting visible open burning or construction dust to your local pollution control authority helps get the source addressed. |

## 5. Selection and ranking

1. Evaluate all triggers against the context.
2. Pinned first (never dropped): S1 and R8.
3. Remaining actions sort by impact (high, medium, low), then by the order in the tables.
4. Caps per section: daily_routine 5, indoor 5, alternatives 4. Pinned actions count toward
   the cap but are never removed.
5. When `band >= 3`, the alternatives section includes at least one of
   `community_buddy_system` or `report_pollution_sources`. If the cap is reached and neither
   is selected, replace the lowest-ranked non-pinned alternatives action with the
   highest-ranked eligible community action.
6. Each selected action gets `why_this_advice`: "Because AQI is {band_label}" plus the
   profile facts that mattered, for example "and your household includes children".
   Built deterministically in `rules.py` from the action's `factor_keys`.

## 6. Static alerts (not LLM-generated)
- eff >= 4: "Air quality is very poor. Limit outdoor time, especially for children, older
  adults and anyone with heart or lung conditions."
- eff == 5: add "Consider avoiding outdoor activity altogether until readings improve."
- Always show the disclaimer: "General guidance only. This is not medical advice. Talk to a
  doctor about health concerns."

## 7. Golden test scenarios (must exist as tests)
1. AQI boundaries: 50 vs 51, 100 vs 101, 200 vs 201, 300 vs 301, 400 vs 401 map to the right band.
2. Concentration far above range clamps AQI to 500. Negative input raises an error.
3. Good air, healthy adult, work from home: only R1 and A9 (plus none of the protective actions).
4. Moderate air with children: eff becomes 3, so R4 and R6 appear, and the risk label is "High".
5. Severe air, elderly, biomass cooking, no purifier, low budget: S1, R8 (if condition set),
   A1, R5, R6, I4 present, I5 and I3 absent, I9 absent.
6. Has purifier: I3 present, I4 and I5 absent.
7. Missing hourly data or flat day: windows null, and R3, R7, I2 absent.
8. Section caps respected and pinned actions never dropped.
9. Every action has non-empty title, text, why and a valid impact level and scope.
10. Same input always gives the same output (determinism).
