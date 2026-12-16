"""Relational database models for CampusMind AI.

Entities match the handbook contract:
  buildings, energy_readings, predictions, anomalies, investigations,
  maintenance_tickets + operational telemetry (ingestion_runs, request_logs).
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Building(Base):
    __tablename__ = "buildings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    building_type: Mapped[str] = mapped_column(String(48), nullable=False)
    area_sqm: Mapped[float] = mapped_column(Float, nullable=False, default=10000.0)
    capacity_people: Mapped[int] = mapped_column(Integer, nullable=False, default=800)
    base_kwh_idle: Mapped[float] = mapped_column(Float, nullable=False, default=65.0)
    base_kwh_active: Mapped[float] = mapped_column(Float, nullable=False, default=190.0)
    weekday_start_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    weekday_end_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    saturday_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    chiller_zone: Mapped[str] = mapped_column(String(120), nullable=False, default="Chiller Zone 1")
    map_x: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    map_y: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    readings: Mapped[list["EnergyReading"]] = relationship(back_populates="building", cascade="all, delete-orphan")


class EnergyReading(Base):
    __tablename__ = "energy_readings"
    __table_args__ = (
        Index("ix_energy_building_ts", "building_id", "timestamp"),
        Index("ix_energy_ts", "timestamp"),
        UniqueConstraint("building_id", "timestamp", name="uq_energy_building_ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumption_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    occupancy_est: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="synthetic_seed")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    building: Mapped["Building"] = relationship(back_populates="readings")


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (Index("ix_pred_building_ts", "building_id", "timestamp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    predicted_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    actual_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    lower_bound_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    upper_bound_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False, default="RandomForestRegressor")
    horizon_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Anomaly(Base):
    __tablename__ = "anomalies"
    __table_args__ = (
        Index("ix_anomaly_building_status", "building_id", "status"),
        Index("ix_anomaly_detected_at", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    anomaly_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")  # open, investigated, ticketed, resolved
    actual_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    expected_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    deviation_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    deviation_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    z_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    schedule_state: Mapped[str] = mapped_column(String(48), nullable=False, default="unknown")
    isolation_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation_hint: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    building: Mapped["Building"] = relationship()
    investigations: Mapped[list["Investigation"]] = relationship(back_populates="anomaly", cascade="all, delete-orphan")
    tickets: Mapped[list["MaintenanceTicket"]] = relationship(back_populates="anomaly")


class Investigation(Base):
    __tablename__ = "investigations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    anomaly_id: Mapped[int] = mapped_column(ForeignKey("anomalies.id", ondelete="CASCADE"), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    observed_facts: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    possible_causes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    recommended_checks: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    priority: Mapped[str] = mapped_column(String(24), nullable=False, default="high")
    confidence: Mapped[str] = mapped_column(String(24), nullable=False, default="medium")
    engine_mode: Mapped[str] = mapped_column(String(48), nullable=False, default="deterministic_fallback")  # llm | deterministic_fallback
    model_used: Mapped[str] = mapped_column(String(80), nullable=False, default="rule-engine-v1")
    disclaimer: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Possible causes are evidence-based hypotheses and require human inspection to confirm.",
    )
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fallback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    anomaly: Mapped["Anomaly"] = relationship(back_populates="investigations")


class MaintenanceTicket(Base):
    __tablename__ = "maintenance_tickets"
    __table_args__ = (Index("ix_ticket_status_priority", "status", "priority"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False)
    anomaly_id: Mapped[int | None] = mapped_column(ForeignKey("anomalies.id", ondelete="SET NULL"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    priority: Mapped[str] = mapped_column(String(24), nullable=False, default="high")  # low, medium, high, critical
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")  # open, in_progress, resolved, verified
    assigned_team: Mapped[str] = mapped_column(String(120), nullable=False, default="Electrical & HVAC Ops")
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False, default="")
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(80), nullable=False, default="Campus Operator")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    building: Mapped["Building"] = relationship()
    anomaly: Mapped["Anomaly | None"] = relationship(back_populates="tickets")


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # success, partial, failed
    rows_received: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_inserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_samples: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RequestLog(Base):
    __tablename__ = "request_logs"
    __table_args__ = (Index("ix_req_logs_created", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    method: Mapped[str] = mapped_column(String(12), nullable=False)
    path: Mapped[str] = mapped_column(String(200), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    error_detail: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
