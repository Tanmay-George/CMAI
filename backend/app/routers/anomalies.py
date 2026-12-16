"""Contextual Anomaly Detection & Demo Scenario Simulation endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..ml_adapter import get_ml_service
from ..models import Anomaly, Building, EnergyReading, Investigation
from ..schemas import AnomalyDetectRequest, SimulateAnomalyRequest

router = APIRouter(prefix="/api/anomalies", tags=["Anomalies"])


def _serialize_anomaly(a: Anomaly, bname: str, inv_count: int = 0) -> dict:
    return {
        "id": a.id,
        "building_id": a.building_id,
        "building_name": bname,
        "timestamp": a.timestamp.isoformat().replace("+00:00", "Z"),
        "anomaly_type": a.anomaly_type,
        "severity": a.severity,
        "status": a.status,
        "actual_kwh": round(a.actual_kwh, 2),
        "expected_kwh": round(a.expected_kwh, 2),
        "deviation_kwh": round(a.deviation_kwh, 2),
        "deviation_percentage": round(a.deviation_percentage, 2),
        "z_score": round(a.z_score, 2),
        "schedule_state": a.schedule_state,
        "isolation_score": a.isolation_score,
        "explanation_hint": a.explanation_hint,
        "investigation_count": inv_count,
        "is_synthetic": a.is_synthetic,
        "created_at": a.created_at.isoformat().replace("+00:00", "Z"),
    }


@router.post("/detect")
def detect_anomalies(payload: AnomalyDetectRequest, db: Session = Depends(get_db)):
    latest_ts = db.query(func.max(EnergyReading.timestamp)).scalar()
    if not latest_ts:
        return {"detected": 0, "newly_stored": 0, "items": []}
    if latest_ts.tzinfo is None:
        latest_ts = latest_ts.replace(tzinfo=timezone.utc)
    cutoff = latest_ts - timedelta(hours=payload.hours_back)

    q = db.query(EnergyReading).filter(EnergyReading.timestamp >= cutoff)
    if payload.building_id is not None:
        q = q.filter(EnergyReading.building_id == payload.building_id)
    rows = q.order_by(EnergyReading.timestamp.asc()).all()

    ml = get_ml_service()
    readings = [
        {
            "building_id": r.building_id,
            "timestamp": (r.timestamp if r.timestamp.tzinfo else r.timestamp.replace(tzinfo=timezone.utc)).isoformat().replace("+00:00", "Z"),
            "consumption_kwh": r.consumption_kwh,
            "is_synthetic": r.is_synthetic,
        }
        for r in rows
    ]
    candidates = ml.detect_anomalies(
        readings,
        z_threshold=payload.z_threshold,
        min_deviation_pct=payload.min_deviation_pct,
    )

    bnames = {b.id: b.name for b in db.query(Building).all()}
    newly_stored = 0
    out = []
    for c in candidates:
        ts_dt = pd.to_datetime(c["timestamp"], utc=True).to_pydatetime()
        exists = (
            db.query(Anomaly)
            .filter(Anomaly.building_id == c["building_id"], Anomaly.timestamp == ts_dt)
            .first()
        )
        if exists:
            out.append(_serialize_anomaly(exists, bnames.get(exists.building_id, ""), len(exists.investigations)))
            continue

        anom = Anomaly(
            building_id=c["building_id"],
            timestamp=ts_dt,
            anomaly_type=c["anomaly_type"],
            severity=c["severity"],
            status="open",
            actual_kwh=c["actual_kwh"],
            expected_kwh=c["expected_kwh"],
            deviation_kwh=c["deviation_kwh"],
            deviation_percentage=c["deviation_percentage"],
            z_score=c["z_score"],
            schedule_state=c["schedule_state"],
            isolation_score=c["isolation_score"],
            explanation_hint=c["explanation_hint"],
            is_synthetic=c["is_synthetic"],
        )
        db.add(anom)
        db.commit()
        db.refresh(anom)
        newly_stored += 1
        out.append(_serialize_anomaly(anom, bnames.get(anom.building_id, ""), 0))

    return {
        "scanned_readings": len(readings),
        "z_threshold": payload.z_threshold,
        "min_deviation_pct": payload.min_deviation_pct,
        "detected": len(candidates),
        "newly_stored": newly_stored,
        "items": out,
    }


@router.post("/simulate")
def simulate_scenario(payload: SimulateAnomalyRequest, db: Session = Depends(get_db)):
    """Inject a clearly labelled synthetic demo scenario so judges can test the live loop in 1 click."""
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    # Build scenario timestamp safely unique per invocation by using minute=30 or shifting hours
    scenarios = {
        "cs_block_after_hours": {
            "building_id": 2,
            "timestamp": now.replace(hour=21, minute=30),
            "actual_kwh": 240.0,
            "expected_kwh": 100.0,
            "anomaly_type": "after_hours_usage",
            "severity": "critical",
            "schedule_state": "after_hours_closed",
            "hint": "Simulated CS Block scenario: 240.0 kWh recorded at 9:30 PM vs 100.0 kWh expected (+140.0%).",
        },
        "eng_lab_weekend": {
            "building_id": 3,
            "timestamp": now.replace(hour=15, minute=15),
            "actual_kwh": 228.5,
            "expected_kwh": 82.0,
            "anomaly_type": "weekend_equipment_run",
            "severity": "high",
            "schedule_state": "weekend_closed",
            "hint": "Simulated Engineering Lab weekend equipment run: 228.5 kWh vs 82.0 kWh expected (+178.7%).",
        },
        "library_hvac_surge": {
            "building_id": 4,
            "timestamp": now.replace(hour=16, minute=45),
            "actual_kwh": 234.0,
            "expected_kwh": 146.0,
            "anomaly_type": "occupancy_hvac_surge",
            "severity": "high",
            "schedule_state": "scheduled_open",
            "hint": "Simulated Library Zone B occupancy & HVAC surge: 234.0 kWh vs 146.0 kWh expected (+60.3%).",
        },
        "academic_chiller_drift": {
            "building_id": 1,
            "timestamp": now.replace(hour=14, minute=20),
            "actual_kwh": 318.0,
            "expected_kwh": 195.0,
            "anomaly_type": "consumption_spike",
            "severity": "high",
            "schedule_state": "scheduled_open",
            "hint": "Simulated Academic Block Chiller 3 drift: 318.0 kWh vs 195.0 kWh expected (+63.1%).",
        },
    }
    cfg = scenarios[payload.scenario]
    b = db.get(Building, cfg["building_id"])
    if not b:
        raise HTTPException(status_code=404, detail="Building not found")

    dev = round(cfg["actual_kwh"] - cfg["expected_kwh"], 2)
    dev_pct = round((dev / cfg["expected_kwh"]) * 100.0, 2)
    z = round(dev / max(cfg["expected_kwh"] * 0.14, 10.0), 2)

    anom = Anomaly(
        building_id=cfg["building_id"],
        timestamp=cfg["timestamp"],
        anomaly_type=cfg["anomaly_type"],
        severity=cfg["severity"],
        status="open",
        actual_kwh=cfg["actual_kwh"],
        expected_kwh=cfg["expected_kwh"],
        deviation_kwh=dev,
        deviation_percentage=dev_pct,
        z_score=z,
        schedule_state=cfg["schedule_state"],
        isolation_score=0.71,
        explanation_hint=cfg["hint"],
        is_synthetic=True,
    )
    db.add(anom)
    db.commit()
    db.refresh(anom)
    return _serialize_anomaly(anom, b.name, 0)


@router.get("")
def list_anomalies(
    building_id: int | None = None,
    severity: str | None = None,
    status: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Anomaly)
    if building_id is not None:
        q = q.filter(Anomaly.building_id == building_id)
    if severity:
        q = q.filter(Anomaly.severity == severity.lower())
    if status:
        q = q.filter(Anomaly.status == status.lower())

    rows = q.order_by(Anomaly.timestamp.desc(), Anomaly.id.desc()).limit(limit).all()
    bnames = {b.id: b.name for b in db.query(Building).all()}
    counts = dict(
        db.query(Investigation.anomaly_id, func.count(Investigation.id))
        .group_by(Investigation.anomaly_id)
        .all()
    )
    return {
        "items": [_serialize_anomaly(a, bnames.get(a.building_id, ""), counts.get(a.id, 0)) for a in rows],
        "total": len(rows),
        "is_synthetic": True,
    }


@router.get("/{anomaly_id}")
def get_anomaly_detail(anomaly_id: int, db: Session = Depends(get_db)):
    anom = db.get(Anomaly, anomaly_id)
    if not anom:
        raise HTTPException(status_code=404, detail=f"Anomaly {anomaly_id} not found")
    b = db.get(Building, anom.building_id)
    invs = (
        db.query(Investigation)
        .filter(Investigation.anomaly_id == anomaly_id)
        .order_by(Investigation.created_at.desc())
        .all()
    )

    # Provide +/- 12 hours context chart window
    w_start = anom.timestamp - timedelta(hours=12)
    w_end = anom.timestamp + timedelta(hours=12)
    readings = (
        db.query(EnergyReading)
        .filter(
            EnergyReading.building_id == anom.building_id,
            EnergyReading.timestamp >= w_start,
            EnergyReading.timestamp <= w_end,
        )
        .order_by(EnergyReading.timestamp.asc())
        .all()
    )
    ml = get_ml_service()
    context_series = []
    for r in readings:
        ts_utc = r.timestamp if r.timestamp.tzinfo else r.timestamp.replace(tzinfo=timezone.utc)
        wk = int(ts_utc.weekday() >= 5)
        bkey = f"{r.building_id}:{wk}:{ts_utc.hour}"
        exp = float(ml.predictor.baselines.get(bkey, {}).get("mean_kwh", anom.expected_kwh))
        context_series.append(
            {
                "timestamp": ts_utc.isoformat().replace("+00:00", "Z"),
                "label": ts_utc.strftime("%m/%d %H:00"),
                "actual_kwh": round(r.consumption_kwh, 2),
                "expected_kwh": round(exp, 2),
            }
        )

    return {
        "anomaly": _serialize_anomaly(anom, b.name if b else "", len(invs)),
        "context_series": context_series,
        "investigations": [
            {
                "id": inv.id,
                "anomaly_id": inv.anomaly_id,
                "summary": inv.summary,
                "observed_facts": inv.observed_facts,
                "possible_causes": inv.possible_causes,
                "recommended_checks": inv.recommended_checks,
                "priority": inv.priority,
                "confidence": inv.confidence,
                "engine_mode": inv.engine_mode,
                "model_used": inv.model_used,
                "disclaimer": inv.disclaimer,
                "latency_ms": inv.latency_ms,
                "fallback_reason": inv.fallback_reason,
                "created_at": inv.created_at.isoformat().replace("+00:00", "Z"),
            }
            for inv in invs
        ],
    }
