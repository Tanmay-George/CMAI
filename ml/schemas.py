"""Stable input/output schemas for the CampusMind ML package."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class BuildingSpec:
    id: int
    code: str
    name: str
    building_type: str
    area_sqm: float
    capacity_people: int
    base_kwh_idle: float
    base_kwh_active: float
    weekday_start_hour: int
    weekday_end_hour: int
    saturday_open: bool
    saturday_start_hour: int = 9
    saturday_end_hour: int = 17
    chiller_zone: str = "Chiller Zone 1"
    map_x: float = 50.0
    map_y: float = 50.0


FIVE_CAMPUS_BUILDINGS: list[BuildingSpec] = [
    BuildingSpec(
        id=1,
        code="ACAD-01",
        name="Academic Block",
        building_type="academic",
        area_sqm=12500.0,
        capacity_people=1400,
        base_kwh_idle=68.0,
        base_kwh_active=195.0,
        weekday_start_hour=8,
        weekday_end_hour=18,
        saturday_open=True,
        saturday_start_hour=9,
        saturday_end_hour=13,
        chiller_zone="Chiller 3 · Central Plant",
        map_x=50.0,
        map_y=24.0,
    ),
    BuildingSpec(
        id=2,
        code="CS-02",
        name="CS Block",
        building_type="computing",
        area_sqm=8800.0,
        capacity_people=920,
        base_kwh_idle=92.0,
        base_kwh_active=215.0,
        weekday_start_hour=8,
        weekday_end_hour=20,
        saturday_open=True,
        saturday_start_hour=9,
        saturday_end_hour=16,
        chiller_zone="Chiller 2 · Server & Lab Loop",
        map_x=72.0,
        map_y=47.0,
    ),
    BuildingSpec(
        id=3,
        code="ENG-03",
        name="Engineering Lab",
        building_type="laboratory",
        area_sqm=10200.0,
        capacity_people=780,
        base_kwh_idle=74.0,
        base_kwh_active=245.0,
        weekday_start_hour=8,
        weekday_end_hour=19,
        saturday_open=False,
        chiller_zone="Chiller 1 · Workshop Wing",
        map_x=40.0,
        map_y=36.0,
    ),
    BuildingSpec(
        id=4,
        code="LIB-04",
        name="Library",
        building_type="library",
        area_sqm=7600.0,
        capacity_people=1100,
        base_kwh_idle=52.0,
        base_kwh_active=148.0,
        weekday_start_hour=7,
        weekday_end_hour=22,
        saturday_open=True,
        saturday_start_hour=8,
        saturday_end_hour=20,
        chiller_zone="Chiller 4 · Zone B Reading Hall",
        map_x=50.0,
        map_y=69.0,
    ),
    BuildingSpec(
        id=5,
        code="HST-05",
        name="Hostel",
        building_type="residential",
        area_sqm=14800.0,
        capacity_people=1650,
        base_kwh_idle=82.0,
        base_kwh_active=178.0,
        weekday_start_hour=6,
        weekday_end_hour=23,
        saturday_open=True,
        saturday_start_hour=7,
        saturday_end_hour=23,
        chiller_zone="Heat Pump Loop · North Wing",
        map_x=28.0,
        map_y=47.0,
    ),
]

BUILDING_MAP: dict[int, BuildingSpec] = {b.id: b for b in FIVE_CAMPUS_BUILDINGS}

BUILDING_TYPE_CODE: dict[str, int] = {
    "academic": 0,
    "computing": 1,
    "laboratory": 2,
    "library": 3,
    "residential": 4,
}


def is_scheduled_open(spec: BuildingSpec, hour: int, day_of_week: int) -> bool:
    """Return True if a building is normally scheduled open at (hour, day_of_week).

    day_of_week follows Python convention: 0=Monday .. 6=Sunday.
    """
    if day_of_week < 5:
        return spec.weekday_start_hour <= hour < spec.weekday_end_hour
    if day_of_week == 5 and spec.saturday_open:
        return spec.saturday_start_hour <= hour < spec.saturday_end_hour
    if spec.building_type == "residential":
        return 7 <= hour < 23
    if spec.building_type == "library":
        return 10 <= hour < 18
    return False


@dataclass
class PredictionResult:
    building_id: int
    predicted_consumption_kwh: float
    prediction_timestamp: str
    model_name: str
    horizon_hours: int = 1
    lower_bound_kwh: float = 0.0
    upper_bound_kwh: float = 0.0
    features_used: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AnomalyCandidate:
    building_id: int
    timestamp: str
    anomaly_type: str
    actual_kwh: float
    expected_kwh: float
    deviation_kwh: float
    deviation_percentage: float
    z_score: float
    severity: str
    schedule_state: str
    isolation_score: float | None = None
    explanation_hint: str = ""
    is_synthetic: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
