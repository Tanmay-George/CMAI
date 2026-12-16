"""Maintenance ticket workflow CRUD, duplicate protection, and post-resolution verification."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..ml_adapter import get_ml_service
from ..models import Anomaly, Building, EnergyReading, MaintenanceTicket
from ..schemas import TicketCreateRequest, TicketUpdateRequest

router = APIRouter(prefix="/api/tickets", tags=["Maintenance Tickets"])


def _serialize(t: MaintenanceTicket, bname: str) -> dict:
    return {
        "id": t.id,
        "ticket_code": t.ticket_code,
        "building_id": t.building_id,
        "building_name": bname,
        "anomaly_id": t.anomaly_id,
        "title": t.title,
        "description": t.description,
        "priority": t.priority,
        "status": t.status,
        "assigned_team": t.assigned_team,
        "recommended_action": t.recommended_action,
        "resolution_notes": t.resolution_notes,
        "created_by": t.created_by,
        "created_at": t.created_at.isoformat().replace("+00:00", "Z"),
        "updated_at": t.updated_at.isoformat().replace("+00:00", "Z"),
        "resolved_at": t.resolved_at.isoformat().replace("+00:00", "Z") if t.resolved_at else None,
    }


@router.post("", status_code=201)
def create_ticket(payload: TicketCreateRequest, db: Session = Depends(get_db)):
    building = db.get(Building, payload.building_id)
    if not building:
        raise HTTPException(status_code=404, detail=f"Building {payload.building_id} not found")

    # Duplicate-ticket protection for an already-open anomaly ticket
    if payload.anomaly_id is not None:
        anom = db.get(Anomaly, payload.anomaly_id)
        if not anom:
            raise HTTPException(status_code=404, detail=f"Anomaly {payload.anomaly_id} not found")
        existing = (
            db.query(MaintenanceTicket)
            .filter(
                MaintenanceTicket.anomaly_id == payload.anomaly_id,
                MaintenanceTicket.status.in_(["open", "in_progress"]),
            )
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": f"An active ticket ({existing.ticket_code}) already exists for anomaly #{payload.anomaly_id}.",
                    "existing_ticket_id": existing.id,
                    "existing_ticket_code": existing.ticket_code,
                },
            )
        anom.status = "ticketed"

    count = (db.query(func.count(MaintenanceTicket.id)).scalar() or 0) + 101
    code = f"CM-2026-{count:04d}"
    while db.query(MaintenanceTicket).filter(MaintenanceTicket.ticket_code == code).first():
        count += 1
        code = f"CM-2026-{count:04d}"

    ticket = MaintenanceTicket(
        ticket_code=code,
        building_id=payload.building_id,
        anomaly_id=payload.anomaly_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        status="open",
        assigned_team=payload.assigned_team.strip(),
        recommended_action=payload.recommended_action.strip(),
        created_by=payload.created_by.strip(),
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return _serialize(ticket, building.name)


@router.get("")
def list_tickets(
    status: str | None = None,
    priority: str | None = None,
    building_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(MaintenanceTicket)
    if status:
        q = q.filter(MaintenanceTicket.status == status.lower())
    if priority:
        q = q.filter(MaintenanceTicket.priority == priority.lower())
    if building_id is not None:
        q = q.filter(MaintenanceTicket.building_id == building_id)

    rows = q.order_by(MaintenanceTicket.created_at.desc()).limit(limit).all()
    bnames = {b.id: b.name for b in db.query(Building).all()}
    return {"items": [_serialize(t, bnames.get(t.building_id, "")) for t in rows], "total": len(rows)}


@router.get("/{ticket_id}")
def get_ticket(ticket_id: int, db: Session = Depends(get_db)):
    t = db.get(MaintenanceTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
    b = db.get(Building, t.building_id)
    return _serialize(t, b.name if b else "")


@router.patch("/{ticket_id}")
def update_ticket(ticket_id: int, payload: TicketUpdateRequest, db: Session = Depends(get_db)):
    t = db.get(MaintenanceTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")

    if payload.status is not None:
        t.status = payload.status
        if payload.status in ("resolved", "verified") and t.resolved_at is None:
            t.resolved_at = datetime.now(timezone.utc)
        if t.anomaly_id and payload.status in ("resolved", "verified"):
            anom = db.get(Anomaly, t.anomaly_id)
            if anom:
                anom.status = "resolved"
    if payload.priority is not None:
        t.priority = payload.priority
    if payload.assigned_team is not None:
        t.assigned_team = payload.assigned_team.strip()
    if payload.resolution_notes is not None:
        t.resolution_notes = payload.resolution_notes.strip()

    t.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(t)
    b = db.get(Building, t.building_id)
    return _serialize(t, b.name if b else "")


@router.get("/{ticket_id}/verification")
def get_ticket_verification(ticket_id: int, db: Session = Depends(get_db)):
    """Compare readings BEFORE vs AFTER ticket resolution against the contextual baseline."""
    t = db.get(MaintenanceTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")

    anchor = t.resolved_at or t.created_at
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=timezone.utc)

    before_start = anchor - timedelta(hours=18)
    after_end = anchor + timedelta(hours=18)

    readings = (
        db.query(EnergyReading)
        .filter(
            EnergyReading.building_id == t.building_id,
            EnergyReading.timestamp >= before_start,
            EnergyReading.timestamp <= after_end,
        )
        .order_by(EnergyReading.timestamp.asc())
        .all()
    )

    ml = get_ml_service()
    series = []
    before_devs = []
    after_devs = []

    for r in readings:
        ts_utc = r.timestamp if r.timestamp.tzinfo else r.timestamp.replace(tzinfo=timezone.utc)
        wk = int(ts_utc.weekday() >= 5)
        bkey = f"{r.building_id}:{wk}:{ts_utc.hour}"
        exp = float(ml.predictor.baselines.get(bkey, {}).get("mean_kwh", r.consumption_kwh))
        dev_pct = ((r.consumption_kwh - exp) / max(exp, 15.0)) * 100.0
        phase = "post_resolution" if ts_utc >= anchor else "pre_resolution"
        if phase == "pre_resolution":
            before_devs.append(abs(dev_pct))
        else:
            after_devs.append(abs(dev_pct))

        series.append(
            {
                "timestamp": ts_utc.isoformat().replace("+00:00", "Z"),
                "label": ts_utc.strftime("%m/%d %H:00"),
                "actual_kwh": round(r.consumption_kwh, 2),
                "expected_kwh": round(exp, 2),
                "phase": phase,
            }
        )

    pre_avg = round(sum(before_devs) / len(before_devs), 1) if before_devs else None
    post_avg = round(sum(after_devs) / len(after_devs), 1) if after_devs else None
    improved = bool(pre_avg is not None and post_avg is not None and post_avg < pre_avg)

    return {
        "ticket_id": t.id,
        "ticket_code": t.ticket_code,
        "status": t.status,
        "anchor_timestamp": anchor.isoformat().replace("+00:00", "Z"),
        "pre_avg_abs_deviation_pct": pre_avg,
        "post_avg_abs_deviation_pct": post_avg,
        "baseline_improved": improved,
        "series": series,
        "note": "Verification compares available readings around resolution time against expected baseline (synthetic demo data).",
    }
