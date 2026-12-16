"""Pydantic v2 API contracts for CampusMind AI."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, ConfigDict


class BuildingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    chiller_zone: str
    map_x: float
    map_y: float
    latest_kwh: float | None = None
    expected_kwh: float | None = None
    open_anomalies: int = 0
    open_tickets: int = 0
    status: str = "operational"
    is_synthetic: bool = True


class EnergyPointOut(BaseModel):
    timestamp: str
    building_id: int
    building_name: str | None = None
    consumption_kwh: float
    expected_kwh: float | None = None
    temperature_c: float | None = None
    occupancy_est: int | None = None
    source: str = "synthetic_seed"
    is_synthetic: bool = True


class PredictionRunRequest(BaseModel):
    building_id: int | None = None
    horizon_hours: int = Field(default=24, ge=1, le=168)


class AnomalyDetectRequest(BaseModel):
    building_id: int | None = None
    hours_back: int = Field(default=168, ge=6, le=2160)
    z_threshold: float = Field(default=2.5, ge=1.5, le=6.0)
    min_deviation_pct: float = Field(default=28.0, ge=10.0, le=200.0)


class SimulateAnomalyRequest(BaseModel):
    scenario: Literal["cs_block_after_hours", "eng_lab_weekend", "library_hvac_surge", "academic_chiller_drift"] = (
        "cs_block_after_hours"
    )


class InvestigateRequest(BaseModel):
    anomaly_id: int
    force_fallback: bool = False


class TicketCreateRequest(BaseModel):
    building_id: int
    anomaly_id: int | None = None
    title: str = Field(..., min_length=4, max_length=180)
    description: str = ""
    priority: Literal["low", "medium", "high", "critical"] = "high"
    assigned_team: str = "Electrical & HVAC Ops"
    recommended_action: str = ""
    created_by: str = "Campus Operator"


class TicketUpdateRequest(BaseModel):
    status: Literal["open", "in_progress", "resolved", "verified"] | None = None
    priority: Literal["low", "medium", "high", "critical"] | None = None
    assigned_team: str | None = None
    resolution_notes: str | None = None


class TicketOut(BaseModel):
    id: int
    ticket_code: str
    building_id: int
    building_name: str
    anomaly_id: int | None = None
    title: str
    description: str
    priority: str
    status: str
    assigned_team: str
    recommended_action: str
    resolution_notes: str | None = None
    created_by: str
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class InvestigationOut(BaseModel):
    id: int
    anomaly_id: int
    summary: str
    observed_facts: list[dict[str, Any]]
    possible_causes: list[dict[str, Any]]
    recommended_checks: list[dict[str, Any]]
    priority: str
    confidence: str
    engine_mode: str
    model_used: str
    disclaimer: str
    latency_ms: float
    fallback_reason: str | None = None
    created_at: datetime
