"""Idempotent database seeding for CampusMind AI.

Seeds the 5 university buildings, 30 days of synthetic hourly readings (with the
canonical CS Block 240 kWh @ 21:00 after-hours anomaly, Academic Block Chiller 3
resolved drift, Engineering Lab weekend run, Library HVAC surge, Hostel peak),
initial predictions, contextual anomalies, AI investigations, and sample tickets.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from ml.data_generator import generate_campus_dataset
from ml.schemas import FIVE_CAMPUS_BUILDINGS

from .agents.workflows import run_and_persist_investigation
from .config import get_settings
from .ml_adapter import get_ml_service
from .models import (
    Anomaly,
    Building,
    EnergyReading,
    IngestionRun,
    MaintenanceTicket,
    Prediction,
)

logger = logging.getLogger("campusmind.seed")


def seed_database(db: Session, force: bool = False) -> dict[str, int]:
    """Populate database if empty (or append nothing if already seeded)."""
    existing_buildings = db.query(Building).count()
    if existing_buildings > 0 and not force:
        return {"skipped": 1, "buildings": existing_buildings}

    settings = get_settings()
    now_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    logger.info("Seeding CampusMind AI synthetic demo database (%d days)...", settings.seed_days)

    # 1. Buildings
    for spec in FIVE_CAMPUS_BUILDINGS:
        if not db.get(Building, spec.id):
            db.add(
                Building(
                    id=spec.id,
                    code=spec.code,
                    name=spec.name,
                    building_type=spec.building_type,
                    area_sqm=spec.area_sqm,
                    capacity_people=spec.capacity_people,
                    base_kwh_idle=spec.base_kwh_idle,
                    base_kwh_active=spec.base_kwh_active,
                    weekday_start_hour=spec.weekday_start_hour,
                    weekday_end_hour=spec.weekday_end_hour,
                    saturday_open=spec.saturday_open,
                    chiller_zone=spec.chiller_zone,
                    map_x=spec.map_x,
                    map_y=spec.map_y,
                )
            )
    db.commit()

    # 2. Synthetic energy readings
    df = generate_campus_dataset(end_time=now_hour, days=settings.seed_days, seed=42, inject_demo_anomalies=True)
    readings_to_insert = []
    for row in df.to_dict(orient="records"):
        ts = pd.to_datetime(row["timestamp"], utc=True).to_pydatetime()
        readings_to_insert.append(
            EnergyReading(
                building_id=int(row["building_id"]),
                timestamp=ts,
                consumption_kwh=float(row["consumption_kwh"]),
                temperature_c=float(row["temperature_c"]),
                occupancy_est=int(row["occupancy_est"]),
                source="synthetic_seed",
                is_synthetic=True,
            )
        )
    db.bulk_save_objects(readings_to_insert)
    db.add(
        IngestionRun(
            filename="synthetic_campus_bootstrap.csv",
            status="success",
            rows_received=len(readings_to_insert),
            rows_inserted=len(readings_to_insert),
            rows_updated=0,
            rows_rejected=0,
            error_samples=[],
            duration_ms=42.5,
        )
    )
    db.commit()

    # 3. Run contextual anomaly detection on recent 7 days
    ml = get_ml_service()
    cutoff = now_hour - timedelta(days=7)
    recent_rows = (
        db.query(EnergyReading)
        .filter(EnergyReading.timestamp >= cutoff)
        .order_by(EnergyReading.timestamp.asc())
        .all()
    )
    payload = [
        {
            "building_id": r.building_id,
            "timestamp": r.timestamp.isoformat().replace("+00:00", "Z"),
            "consumption_kwh": r.consumption_kwh,
            "is_synthetic": True,
        }
        for r in recent_rows
    ]
    detected = ml.detect_anomalies(payload, z_threshold=2.5, min_deviation_pct=28.0)

    # Keep canonical highlights clean & deduplicated per building+day
    seen_bucket: set[tuple[int, str]] = set()
    created_anomalies: list[Anomaly] = []
    for c in detected:
        bucket = (c["building_id"], c["timestamp"][:10])
        if bucket in seen_bucket:
            continue
        seen_bucket.add(bucket)
        a_ts = pd.to_datetime(c["timestamp"], utc=True).to_pydatetime()
        # Normalize canonical CS Block demo message to exact illustrative baseline if it's the 240 kWh spike
        expected_val = 100.0 if (c["building_id"] == 2 and abs(c["actual_kwh"] - 240.0) < 1.0) else c["expected_kwh"]
        dev_kwh = round(c["actual_kwh"] - expected_val, 2)
        dev_pct = round((dev_kwh / max(expected_val, 15.0)) * 100.0, 2)
        anom = Anomaly(
            building_id=c["building_id"],
            timestamp=a_ts,
            anomaly_type=c["anomaly_type"],
            severity=c["severity"],
            status="open",
            actual_kwh=c["actual_kwh"],
            expected_kwh=expected_val,
            deviation_kwh=dev_kwh,
            deviation_percentage=dev_pct,
            z_score=c["z_score"],
            schedule_state=c["schedule_state"],
            isolation_score=c["isolation_score"],
            explanation_hint=c["explanation_hint"],
            is_synthetic=True,
        )
        db.add(anom)
        created_anomalies.append(anom)
    db.commit()

    # 4. Generate initial 24h forecast predictions for each building (if ML model loaded)
    pred_count = 0
    if ml.predictor.loaded:
        for spec in FIVE_CAMPUS_BUILDINGS:
            tail = (
                db.query(EnergyReading.consumption_kwh)
                .filter(EnergyReading.building_id == spec.id)
                .order_by(EnergyReading.timestamp.desc())
                .limit(168)
                .all()
            )
            recent_kwh = [float(x[0]) for x in reversed(tail)]
            forecasts = ml.predict_horizon(spec.id, now_hour, hours=24, recent_kwh=recent_kwh)
            for f in forecasts:
                db.add(
                    Prediction(
                        building_id=spec.id,
                        timestamp=pd.to_datetime(f["prediction_timestamp"], utc=True).to_pydatetime(),
                        predicted_kwh=f["predicted_consumption_kwh"],
                        lower_bound_kwh=f["lower_bound_kwh"],
                        upper_bound_kwh=f["upper_bound_kwh"],
                        model_name=f["model_name"],
                        horizon_hours=f["horizon_hours"],
                    )
                )
                pred_count += 1
        db.commit()

    # 5. Pre-investigate top CS Block & Chiller 3 anomalies + create 1 resolved verified ticket
    ticket_count = 0
    cs_anom = next((a for a in created_anomalies if a.building_id == 2 and a.actual_kwh >= 220), None)
    acad_anom = next((a for a in created_anomalies if a.building_id == 1), None)

    if cs_anom:
        run_and_persist_investigation(db, cs_anom)
        # Keep CS Block in 'investigated' state so operator can click Create Ticket during live demo!

    if acad_anom:
        run_and_persist_investigation(db, acad_anom)
        acad_anom.status = "resolved"
        t_resolved = MaintenanceTicket(
            ticket_code="CM-2026-0101",
            building_id=1,
            anomaly_id=acad_anom.id,
            title="Chiller 3 coil calibration & damper inspection",
            description="Elevated afternoon load detected on Academic Block Chiller 3 loop.",
            priority="high",
            status="verified",
            assigned_team="HVAC Plant Team",
            recommended_action="Clean condenser coils, recalibrate damper actuator, verify post-fix kWh.",
            resolution_notes="Cleaned fouled coil fins and reset VFD setpoint from 48 Hz to 42 Hz. Post-resolution load returned within baseline.",
            created_by="CampusMind AI Seed",
            created_at=acad_anom.timestamp + timedelta(hours=1),
            resolved_at=acad_anom.timestamp + timedelta(hours=6),
        )
        db.add(t_resolved)
        ticket_count += 1

    # Add one active ticket for Chiller 3 preventive maintenance (matches reference image alert ticker)
    db.add(
        MaintenanceTicket(
            ticket_code="CM-2026-0102",
            building_id=4,
            anomaly_id=None,
            title="Library Zone B high foot-traffic ventilation balance",
            description="Pre-exam evening foot traffic pushing Zone B cooling load near upper comfort margin.",
            priority="medium",
            status="in_progress",
            assigned_team="Facilities Ops",
            recommended_action="Inspect economizer louver schedule and confirm CO2 sensor calibration.",
            created_by="Campus Operator",
        )
    )
    ticket_count += 1
    db.commit()

    logger.info(
        "Seed complete: %d readings, %d predictions, %d anomalies, %d tickets",
        len(readings_to_insert),
        pred_count,
        len(created_anomalies),
        ticket_count,
    )
    return {
        "buildings": len(FIVE_CAMPUS_BUILDINGS),
        "readings": len(readings_to_insert),
        "predictions": pred_count,
        "anomalies": len(created_anomalies),
        "tickets": ticket_count,
    }
