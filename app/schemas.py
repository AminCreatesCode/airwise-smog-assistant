"""Pydantic request and response schemas."""

import re
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class StrEnum(str, Enum):
    """String enum compatible with Python 3.10 and 3.11."""


class CommuteMode(StrEnum):
    walk = "walk"
    bicycle = "bicycle"
    two_wheeler = "two_wheeler"
    car = "car"
    public_transport = "public_transport"
    work_from_home = "work_from_home"


class CookingFuel(StrEnum):
    lpg = "lpg"
    piped_gas = "piped_gas"
    induction_electric = "induction_electric"
    biomass = "biomass"
    kerosene_or_coal = "kerosene_or_coal"


class WinterHeating(StrEnum):
    none = "none"
    electric = "electric"
    biomass_or_coal = "biomass_or_coal"


class Budget(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class Band(StrEnum):
    good = "good"
    satisfactory = "satisfactory"
    moderate = "moderate"
    poor = "poor"
    very_poor = "very_poor"
    severe = "severe"


class ActionCategory(StrEnum):
    daily_routine = "daily_routine"
    indoor = "indoor"
    alternatives = "alternatives"


class ImpactLevel(StrEnum):
    high = "high"
    medium = "medium"
    low = "low"


class ImpactScope(StrEnum):
    personal_exposure = "personal_exposure"
    community_emissions = "community_emissions"
    both = "both"


class HouseholdProfile(BaseModel):
    has_children: bool = False
    has_elderly: bool = False
    has_pregnant: bool = False
    has_respiratory_or_heart_condition: bool = False


class PlanRequest(BaseModel):
    city: str = Field(min_length=2, max_length=60)
    household: HouseholdProfile = Field(default_factory=HouseholdProfile)
    commute_mode: CommuteMode
    cooking_fuel: CookingFuel
    winter_heating: WinterHeating
    budget: Budget
    has_purifier: bool = False
    outdoor_exercise: bool = False
    language: str = "en"

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z .'-]+", value):
            raise ValueError("city contains unsupported characters")
        if value.strip() != value:
            raise ValueError("city must not have surrounding whitespace")
        return value

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        if value != "en":
            raise ValueError("only English is supported")
        return value


class Location(BaseModel):
    name: str
    region: str
    country: str
    latitude: float
    longitude: float


class AirData(BaseModel):
    aqi: int
    band: Band
    pm25_now: float
    pm10_now: float
    pm25_24h_mean: float
    pm10_24h_mean: float
    as_of: str
    source: str


class Risk(BaseModel):
    label: str
    effective_level: int = Field(ge=0, le=5)
    reasons: list[str]


class Window(BaseModel):
    start_hour: int
    end_hour: int
    mean_pm25: float


class Windows(BaseModel):
    best: Window | None = None
    worst: Window | None = None


class Impact(BaseModel):
    level: ImpactLevel
    scope: ImpactScope
    why: str


class Item(BaseModel):
    action_id: str
    title: str
    text: str
    slot: str
    impact: Impact
    why_this_advice: str


class Meta(BaseModel):
    generated_by: str
    data_source: str
    cached: bool


class PlanResponse(BaseModel):
    location: Location
    air: AirData
    risk: Risk
    windows: Windows
    summary: str
    sections: dict[str, list[Item]]
    alerts: list[str]
    disclaimer: str
    meta: Meta
