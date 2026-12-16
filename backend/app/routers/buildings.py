"""Buildings registry and detail telemetry endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Anomaly, Building, EnergyReading, MaintenanceTicket, Prediction
from ..services.telemetry import get_simulated_air_quality

router = APIRouter(prefix="/api/buildings", tags=["Buildings"])


@router.get("")
def list_buildings(db: Session = Depends(get_db)):
    buildings = db.query(Building).order_by(Building.id.asc()).all()
    results = []
    for b in buildings:
        latest_r = (
            db.query(EnergyReading)
            .filter(EnergyReading.building_id == b.id)
            .order_by(EnergyReading.timestamp.desc())
            .first()
        )
        latest_p = (
            db.query(Prediction)
            .filter(Prediction.building_id == b.id)
            .order_by(Prediction.timestamp.asc())
            .first()
        )
        open_anom = (
            db.query(func.count(Anomaly.id))
            .filter(Anomaly.building_id == b.id, Anomaly.status.in_(["open", "investigated", "ticketed"]))
            .scalar()
            or 0
        )
        critical_anom = (
            db.query(func.count(Anomaly.id))
            .filter(
                Anomaly.building_id == b.id,
                Anomaly.status.in_(["open", "investigated", "ticketed"]),
                Anomaly.severity == "critical",
            )
            .scalar()
            or 0
        )
        open_tickets = (
            db.query(func.count(MaintenanceTicket.id))
            .filter(MaintenanceTicket.building_id == b.id, MaintenanceTicket.status.in_(["open", "in_progress"]))
            .scalar()
            or 0
        )

        status = "critical" if critical_anom > 0 else ("warning" if open_anom > 0 or open_tickets > 0 else "operational")

        results.append(
            {
                "id": b.id,
                "code": b.code,
                "name": b.name,
                "building_type": b.building_type,
                "area_sqm": b.area_sqm,
                "capacity_people": b.capacity_people,
                "base_kwh_idle": b.base_kwh_idle,
                "base_kwh_active": b.base_kwh_active,
                "weekday_start_hour": b.weekday_start_hour,
                "weekday_end_hour": b.weekday_end_hour,
                "saturday_open": b.saturday_open,
                "chiller_zone": b.chiller_zone,
                "map_x": b.map_x,
                "map_y": b.map_y,
                "latest_kwh": round(latest_r.consumption_kwh, 2) if latest_r else None,
                "latest_timestamp": latest_r.timestamp.isoformat().replace("+00:00", "Z") if latest_r else None,
                "expected_kwh": round(latest_p.predicted_kwh, 2) if latest_p else round(b.base_kwh_idle + 28.0, 2),
                "open_anomalies": open_anom,
                "open_tickets": open_tickets,
                "status": status,
                "is_synthetic": True,
            }
        )
    return {"items": results, "total": len(results), "is_synthetic": True}


@router.get("/{building_id}")
def get_building_detail(building_id: int, db: Session = Depends(get_db)):
    b = db.get(Building, building_id)
    if not b:
        raise HTTPException(status_code=404, detail=f"Building {building_id} not found")

    recent_readings = (
        db.query(EnergyReading)
        .filter(EnergyReading.building_id == building_id)
        .order_by(EnergyReading.timestamp.desc())
        .limit(48)
        .all()
    )
    recent_readings = list(reversed(recent_readings))

    latest_preds = (
        db.query(Prediction)
        .filter(Prediction.building_id == building_id)
        .order_by(Prediction.timestamp.asc())
        .limit(24)
        .all()
    )
    anomalies = (
        db.query(Anomaly)
        .filter(Anomaly.building_id == building_id)
        .order_by(Anomaly.timestamp.desc())
        .limit(10)
        .all()
    )
    tickets = (
        db.query(MaintenanceTicket)
        .filter(MaintenanceTicket.building_id == building_id)
        .order_by(MaintenanceTicket.created_at.desc())
        .limit(10)
        .all()
    )
    aq_all = get_simulated_air_quality()["by_building"]
    aq = next((x for x in aq_all if x["building_id"] == building_id), aq_all[0])

    return {
        "building": {
            "id": b.id,
            "code": b.code,
            "name": b.name,
            "building_type": b.building_type,
            "area_sqm": b.area_sqm,
            "capacity_people": b.capacity_people,
            "base_kwh_idle": b.base_kwh_idle,
            "base_kwh_active": b.base_kwh_active,
            "weekday_start_hour": b.weekday_start_hour,
            "weekday_end_hour": b.weekday_end_hour,
            "saturday_open": b.saturday_open,
            "chiller_zone": b.chiller_zone,
        },
        "air_quality": {**aq, "is_simulated": True},
        "readings": [
            {
                "timestamp": r.timestamp.isoformat().replace("+00:00", "Z"),
                "consumption_kwh": round(r.consumption_kwh, 2),
                "temperature_c": r.temperature_c,
                "occupancy_est": r.occupancy_est,
                "source": r.source,
            }
            for r in recent_readings
        ],
        "forecast": [
            {
                "timestamp": p.timestamp.isoformat().replace("+00:00", "Z"),
                "predicted_kwh": round(p.predicted_kwh, 2),
                "lower_bound_kwh": p.lower_bound_kwh,
                "upper_bound_kwh": p.upper_bound_kwh,
                "horizon_hours": p.horizon_hours,
            }
            for p in latest_preds
        ],
        "anomalies": [
            {
                "id": a.id,
                "timestamp": a.timestamp.isoformat().replace("+00:00", "Z"),
                "anomaly_type": a.anomaly_type,
                "severity": a.severity,
                "status": a.status,
                "actual_kwh": a.actual_kwh,
                "expected_kwh": a.expected_kwh,
                "deviation_percentage": a.deviation_percentage,
            }
            for a in anomalies
        ],
        "tickets": [
            {
                "id": t.id,
                "ticket_code": t.ticket_code,
                "title": t.title,
                "priority": t.priority,
                "status": t.status,
                "assigned_team": t.assigned_team,
            }
            for t in tickets
        ],
        "is_synthetic": True,
    }
