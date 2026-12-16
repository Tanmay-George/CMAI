"""AI Investigation Agent endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..agents.workflows import run_and_persist_investigation
from ..database import get_db
from ..models import Anomaly, Investigation
from ..schemas import InvestigateRequest

router = APIRouter(prefix="/api/agents", tags=["AI Investigation Agent"])


@router.post("/investigate")
def investigate(payload: InvestigateRequest, db: Session = Depends(get_db)):
    anom = db.get(Anomaly, payload.anomaly_id)
    if not anom:
        raise HTTPException(status_code=404, detail=f"Anomaly {payload.anomaly_id} not found")

    inv = run_and_persist_investigation(db, anom, force_fallback=payload.force_fallback)
    return {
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


@router.get("/investigations")
def list_investigations(
    anomaly_id: int | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(Investigation)
    if anomaly_id is not None:
        q = q.filter(Investigation.anomaly_id == anomaly_id)
    rows = q.order_by(Investigation.created_at.desc()).limit(limit).all()
    return {
        "items": [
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
            for inv in rows
        ]
    }
