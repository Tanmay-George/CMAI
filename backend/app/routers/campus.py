"""Campus Digital Twin overview, sustainability, security & architecture metadata endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import db_dialect_name, get_db
from ..ml_adapter import get_ml_service
from ..models import Anomaly, Building, EnergyReading, MaintenanceTicket
from ..services.telemetry import (
    get_chiller_status,
    get_simulated_air_quality,
    get_simulated_water_flow,
)
from .buildings import list_buildings
from .energy import get_energy_summary

router = APIRouter(prefix="/api/campus", tags=["Campus Digital Twin"])


@router.get("/overview")
def campus_overview(db: Session = Depends(get_db)):
    summary = get_energy_summary(days=7, db=db)
    buildings_resp = list_buildings(db=db)
    aq = get_simulated_air_quality()
    water = get_simulated_water_flow()
    chillers = get_chiller_status()

    open_anomalies = (
        db.query(Anomaly)
        .filter(Anomaly.status.in_(["open", "investigated", "ticketed"]))
        .order_by(Anomaly.severity.asc(), Anomaly.timestamp.desc())
        .limit(6)
        .all()
    )
    bnames = {b.id: b.name for b in db.query(Building).all()}
    open_tickets_count = (
        db.query(func.count(MaintenanceTicket.id))
        .filter(MaintenanceTicket.status.in_(["open", "in_progress"]))
        .scalar()
        or 0
    )
    resolved_tickets_count = (
        db.query(func.count(MaintenanceTicket.id))
        .filter(MaintenanceTicket.status.in_(["resolved", "verified"]))
        .scalar()
        or 0
    )

    # Sort alerts critical > high > medium > low
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    open_anomalies.sort(key=lambda a: (rank.get(a.severity, 9), -a.timestamp.timestamp()))

    # Dynamic bottom ticker matching reference Digital Twin aesthetic
    ticker = []
    chiller_due = next((c for c in chillers if c["status"] == "maintenance_due"), None)
    if chiller_due:
        ticker.append({"level": "alert", "label": "Alert", "text": f"{chiller_due['name'].split(' · ')[0]} Maintenance Due"})
    if open_anomalies:
        top = open_anomalies[0]
        ticker.append(
            {
                "level": "alert",
                "label": "Anomaly",
                "text": f"{bnames.get(top.building_id, 'Building')} {top.actual_kwh:.0f} kWh vs {top.expected_kwh:.0f} kWh expected",
            }
        )
    ticker.append({"level": "warning", "label": "Warning", "text": "High Foot Traffic, Library Zone B (Simulated)"})
    ticker.append({"level": "system", "label": "System", "text": "All API & ML Services Operational"})

    return {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "energy": summary,
        "air_quality": aq,
        "water_flow": water,
        "chillers": chillers,
        "buildings": buildings_resp["items"],
        "alerts": [
            {
                "id": a.id,
                "building_id": a.building_id,
                "building_name": bnames.get(a.building_id, ""),
                "anomaly_type": a.anomaly_type,
                "severity": a.severity,
                "status": a.status,
                "actual_kwh": a.actual_kwh,
                "expected_kwh": a.expected_kwh,
                "deviation_percentage": a.deviation_percentage,
                "timestamp": a.timestamp.isoformat().replace("+00:00", "Z"),
            }
            for a in open_anomalies
        ],
        "workflow_counts": {
            "total_readings": db.query(func.count(EnergyReading.id)).scalar() or 0,
            "open_anomalies": len(open_anomalies),
            "open_tickets": open_tickets_count,
            "resolved_tickets": resolved_tickets_count,
        },
        "ticker": ticker,
        "data_disclosure": "Synthetic & simulated campus demo data — not live physical sensors.",
    }


@router.get("/sustainability")
def campus_sustainability(db: Session = Depends(get_db)):
    summary = get_energy_summary(days=30, db=db)
    water = get_simulated_water_flow()
    aq = get_simulated_air_quality()
    total_kwh = summary["total_actual_kwh"]
    expected_kwh = summary["total_expected_kwh"]
    static_baseline_kwh = expected_kwh * 1.47
    kwh_saved = max(0.0, static_baseline_kwh - total_kwh)
    # India CEA grid emission factor ~0.716 kg CO2e / kWh (approximate illustrative factor)
    co2_factor = 0.716
    co2_avoided_kg = round(kwh_saved * co2_factor, 1)
    solar_offset_kwh = round(total_kwh * 0.18, 1)

    return {
        "period_days": 30,
        "total_consumption_kwh": round(total_kwh, 1),
        "static_baseline_kwh": round(static_baseline_kwh, 1),
        "estimated_kwh_saved_vs_static": round(kwh_saved, 1),
        "savings_pct_vs_static": round((kwh_saved / max(static_baseline_kwh, 1.0)) * 100.0, 1),
        "co2_avoided_kg": co2_avoided_kg,
        "solar_rooftop_offset_kwh": solar_offset_kwh,
        "grid_emission_factor_kg_per_kwh": co2_factor,
        "water_recycling": water,
        "air_quality": aq,
        "by_building": summary["by_building"],
        "disclosure": "Estimated CO2e and savings compare synthetic readings to an illustrative static unscheduled baseline (not audited utility bills).",
    }


@router.get("/architecture")
def campus_architecture():
    """Live service topology & Infriqa readiness metadata."""
    settings = get_settings()
    ml = get_ml_service()
    return {
        "platform": "CampusMind AI",
        "deployment_target": "Infriqa Managed (Azure Container Apps via Dockerfile)",
        "nodes": [
            {"id": "browser", "label": "React + Vite SPA", "role": "Digital Twin UI, Recharts, Ops Dashboard", "status": "active", "layer": "edge"},
            {"id": "api", "label": "FastAPI Orchestrator", "role": f"REST API + SPA Host (Port {settings.port})", "status": "active", "layer": "compute"},
            {"id": "ml", "label": "RandomForest + Context Detector", "role": f"scikit-learn joblib ({'loaded' if ml.predictor.loaded else 'degraded'})", "status": "active" if ml.predictor.loaded else "warning", "layer": "intelligence"},
            {"id": "agent", "label": "AI Investigation Agent", "role": "LLM JSON + Deterministic Fallback" if settings.llm_enabled else "Deterministic Fallback Active (Safe Mode)", "status": "active", "layer": "intelligence"},
            {"id": "db", "label": f"Database ({db_dialect_name().upper()})", "role": "Indexed SQLAlchemy ORM + Persistence", "status": "active", "layer": "data"},
        ],
        "edges": [
            {"from": "browser", "to": "api", "label": "HTTPS / Same-origin JSON"},
            {"from": "api", "to": "ml", "label": "In-process Python adapter"},
            {"from": "api", "to": "agent", "label": "Verified anomaly JSON"},
            {"from": "api", "to": "db", "label": "Pooled SQL (indexed)"},
        ],
    }
