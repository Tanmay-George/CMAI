"""Multi-step orchestration helpers connecting anomalies, investigations, and tickets."""

from __future__ import annotations

from datetime import timedelta
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Anomaly, Building, EnergyReading, Investigation
from .investigator import investigate_anomaly


def build_investigation_context(db: Session, anomaly: Anomaly) -> dict:
    """Gather ONLY verified persisted fields for an anomaly before invoking the agent."""
    building = db.get(Building, anomaly.building_id)
    window_start = anomaly.timestamp - timedelta(hours=3)

    prior_avg = (
        db.query(func.avg(EnergyReading.consumption_kwh))
        .filter(
            EnergyReading.building_id == anomaly.building_id,
            EnergyReading.timestamp >= window_start,
            EnergyReading.timestamp < anomaly.timestamp,
        )
        .scalar()
    )
    reading = (
        db.query(EnergyReading)
        .filter(
            EnergyReading.building_id == anomaly.building_id,
            EnergyReading.timestamp == anomaly.timestamp,
        )
        .first()
    )

    return {
        "anomaly_id": anomaly.id,
        "building_id": anomaly.building_id,
        "building_name": building.name if building else f"Building {anomaly.building_id}",
        "building_type": building.building_type if building else "academic",
        "chiller_zone": building.chiller_zone if building else "Central Chiller",
        "capacity_people": building.capacity_people if building else 800,
        "timestamp": anomaly.timestamp.isoformat().replace("+00:00", "Z"),
        "anomaly_type": anomaly.anomaly_type,
        "schedule_state": anomaly.schedule_state,
        "severity": anomaly.severity,
        "actual_kwh": float(anomaly.actual_kwh),
        "expected_kwh": float(anomaly.expected_kwh),
        "deviation_kwh": float(anomaly.deviation_kwh),
        "deviation_percentage": float(anomaly.deviation_percentage),
        "z_score": float(anomaly.z_score),
        "temperature_c": float(reading.temperature_c) if (reading and reading.temperature_c is not None) else None,
        "occupancy_est": int(reading.occupancy_est) if (reading and reading.occupancy_est is not None) else None,
        "prior_3h_avg_kwh": round(float(prior_avg), 2) if prior_avg is not None else None,
    }


def run_and_persist_investigation(db: Session, anomaly: Anomaly, force_fallback: bool = False) -> Investigation:
    ctx = build_investigation_context(db, anomaly)
    result = investigate_anomaly(ctx, force_fallback=force_fallback)

    inv = Investigation(
        anomaly_id=anomaly.id,
        summary=result["summary"],
        observed_facts=result["observed_facts"],
        possible_causes=result["possible_causes"],
        recommended_checks=result["recommended_checks"],
        priority=result["priority"],
        confidence=result["confidence"],
        engine_mode=result["engine_mode"],
        model_used=result["model_used"],
        disclaimer=result["disclaimer"],
        latency_ms=result["latency_ms"],
        fallback_reason=result["fallback_reason"],
    )
    db.add(inv)
    if anomaly.status == "open":
        anomaly.status = "investigated"
    db.commit()
    db.refresh(inv)
    return inv
