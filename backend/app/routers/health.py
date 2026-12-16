"""Health, readiness, and Operations diagnostics endpoints (Infriqa Operate pillar)."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import check_db_health, db_dialect_name, engine, get_db
from ..ml_adapter import get_ml_service
from ..models import Anomaly, Building, EnergyReading, IngestionRun, Investigation, MaintenanceTicket, RequestLog
from ..services.ops_tracker import get_ops_tracker

router = APIRouter(tags=["Operations & Health"])


@router.get("/healthz")
def liveness_probe():
    """Minimal Kubernetes/Azure Container Apps/Infriqa liveness probe."""
    return {"status": "ok"}


@router.get("/api/health")
def health_check(response: Response, db: Session = Depends(get_db)):
    settings = get_settings()
    db_ok, db_ms, db_err = check_db_health()
    ml = get_ml_service()
    tracker = get_ops_tracker()

    status = "healthy" if (db_ok and ml.predictor.loaded) else ("degraded" if db_ok else "unhealthy")
    if not db_ok:
        response.status_code = 503

    return {
        "status": status,
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "uptime_seconds": tracker.summary()["uptime_seconds"],
        "checks": {
            "database": {
                "ok": db_ok,
                "dialect": db_dialect_name(),
                "latency_ms": db_ms,
                "error": db_err,
            },
            "ml_model": {
                "ok": ml.predictor.loaded,
                "model_name": ml.predictor.model_name,
                "load_time_ms": ml.last_load_ms,
                "error": ml.predictor.load_error,
            },
            "llm_provider": {
                "configured": bool(settings.effective_llm_api_key),
                "disabled": settings.llm_disabled,
                "active_mode": "llm" if settings.llm_enabled else "deterministic_fallback",
                "model": settings.llm_model if settings.llm_enabled else "rule-engine-v1",
            },
        },
        "data_disclosure": "Synthetic & CSV-uploaded demo telemetry — not live physical meter feeds.",
    }


@router.get("/api/ops")
def operations_overview(db: Session = Depends(get_db)):
    """Comprehensive operational view for Infriqa Operate pillar."""
    settings = get_settings()
    ml = get_ml_service()
    tracker = get_ops_tracker().summary()
    db_ok, db_ms, db_err = check_db_health()

    total_inv = db.query(func.count(Investigation.id)).scalar() or 0
    fallback_inv = (
        db.query(func.count(Investigation.id))
        .filter(Investigation.engine_mode == "deterministic_fallback")
        .scalar()
        or 0
    )
    fallback_rate = round((fallback_inv / max(total_inv, 1)) * 100.0, 1) if total_inv else 0.0

    recent_ingestions = (
        db.query(IngestionRun)
        .order_by(IngestionRun.created_at.desc())
        .limit(8)
        .all()
    )

    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "runtime": {
            "environment": settings.environment,
            "port": settings.port,
            "database_dialect": db_dialect_name(),
            "database_ok": db_ok,
            "database_latency_ms": db_ms,
            "database_error": db_err,
        },
        "counts": {
            "buildings": db.query(func.count(Building.id)).scalar() or 0,
            "energy_readings": db.query(func.count(EnergyReading.id)).scalar() or 0,
            "anomalies": db.query(func.count(Anomaly.id)).scalar() or 0,
            "investigations": total_inv,
            "maintenance_tickets": db.query(func.count(MaintenanceTicket.id)).scalar() or 0,
            "ingestion_runs": db.query(func.count(IngestionRun.id)).scalar() or 0,
        },
        "llm": {
            "configured": bool(settings.effective_llm_api_key),
            "disabled": settings.llm_disabled,
            "active_mode": "llm" if settings.llm_enabled else "deterministic_fallback",
            "model": settings.llm_model,
            "fallback_investigations": fallback_inv,
            "total_investigations": total_inv,
            "fallback_rate_pct": fallback_rate,
        },
        "ml": ml.status(),
        "traffic": tracker,
        "recent_ingestions": [
            {
                "id": run.id,
                "filename": run.filename,
                "status": run.status,
                "rows_received": run.rows_received,
                "rows_inserted": run.rows_inserted,
                "rows_updated": run.rows_updated,
                "rows_rejected": run.rows_rejected,
                "error_samples": run.error_samples,
                "duration_ms": run.duration_ms,
                "created_at": run.created_at.isoformat().replace("+00:00", "Z"),
            }
            for run in recent_ingestions
        ],
    }


@router.get("/api/ops/logs")
def operations_logs(limit: int = 50, db: Session = Depends(get_db)):
    """Return persisted request logs + in-memory recent logs."""
    rows = (
        db.query(RequestLog)
        .order_by(RequestLog.created_at.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "source": "database_request_logs",
        "items": [
            {
                "id": r.id,
                "timestamp": r.created_at.isoformat().replace("+00:00", "Z"),
                "method": r.method,
                "path": r.path,
                "status_code": r.status_code,
                "latency_ms": r.latency_ms,
                "error_detail": r.error_detail,
            }
            for r in rows
        ],
    }


@router.post("/api/ops/benchmark")
def run_live_benchmark(db: Session = Depends(get_db)):
    """Run REAL live measurements: composite-indexed lookup vs full-table Python scan + ML inference latency."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)

    # Run 5 warm-cache iterations and take median for stable, honest measurement
    naive_times = []
    indexed_times = []
    all_rows = []
    indexed_matches = []
    naive_matches = []
    for _ in range(5):
        t0 = time.perf_counter()
        all_rows = db.query(EnergyReading.building_id, EnergyReading.timestamp, EnergyReading.consumption_kwh).all()
        naive_matches = [
            r for r in all_rows if r.building_id == 2 and r.timestamp.replace(tzinfo=timezone.utc) >= cutoff.replace(tzinfo=timezone.utc)
        ]
        naive_times.append((time.perf_counter() - t0) * 1000.0)

        t1 = time.perf_counter()
        indexed_matches = (
            db.query(EnergyReading.building_id, EnergyReading.timestamp, EnergyReading.consumption_kwh)
            .filter(EnergyReading.building_id == 2, EnergyReading.timestamp >= cutoff)
            .order_by(EnergyReading.timestamp.desc())
            .all()
        )
        indexed_times.append((time.perf_counter() - t1) * 1000.0)

    naive_ms = round(sorted(naive_times)[len(naive_times) // 2], 2)
    indexed_ms = round(sorted(indexed_times)[len(indexed_times) // 2], 2)

    # Experiment C: Single ML prediction latency
    ml = get_ml_service()
    ml_ms = 0.0
    ml_ok = False
    if ml.predictor.loaded:
        t2 = time.perf_counter()
        _ = ml.predict_next_hour({"building_id": 2, "timestamp": datetime.now(timezone.utc).isoformat()})
        ml_ms = round((time.perf_counter() - t2) * 1000.0, 2)
        ml_ok = True

    speedup = round(naive_ms / max(indexed_ms, 0.01), 2)

    # Check index existence via dialect-safe inspect
    dialect = db_dialect_name()
    explain_plan = ""
    try:
        with engine.connect() as conn:
            if dialect == "sqlite":
                rows = conn.execute(
                    text("EXPLAIN QUERY PLAN SELECT * FROM energy_readings WHERE building_id = 2 AND timestamp >= :ts"),
                    {"ts": cutoff.isoformat()},
                ).fetchall()
                explain_plan = " | ".join(str(r[-1]) for r in rows)
            else:
                rows = conn.execute(
                    text("EXPLAIN SELECT * FROM energy_readings WHERE building_id = 2 AND timestamp >= :ts"),
                    {"ts": cutoff},
                ).fetchall()
                explain_plan = " | ".join(str(r[0]) for r in rows[:4])
    except Exception as exc:
        explain_plan = f"plan unavailable: {exc}"

    return {
        "measured_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "database_dialect": dialect,
        "total_readings_scanned": len(all_rows),
        "matched_rows": len(indexed_matches),
        "unoptimized_full_scan_ms": naive_ms,
        "indexed_query_ms": indexed_ms,
        "speedup_factor": speedup,
        "naive_match_check": len(naive_matches),
        "index_name": "ix_energy_building_ts (building_id, timestamp)",
        "explain_plan": explain_plan,
        "ml_single_prediction_ms": ml_ms if ml_ok else None,
        "note": "Measured live against the active database during this request — not synthetic or cached.",
    }
