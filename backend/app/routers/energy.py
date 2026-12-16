"""Energy readings ingestion (CSV upload), history, and summary endpoints."""

from __future__ import annotations

import csv
import io
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..ml_adapter import get_ml_service
from ..models import Building, EnergyReading, IngestionRun

router = APIRouter(prefix="/api/energy", tags=["Energy"])

REQUIRED_COLUMNS = {"building_id", "timestamp", "consumption_kwh"}


@router.post("/upload")
async def upload_energy_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Validate and ingest a CSV of energy readings; logs every attempt to ingestion_runs."""
    t0 = time.perf_counter()
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted.")

    raw = await file.read()
    if len(raw) == 0:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV exceeds 10 MB upload limit.")

    try:
        text_data = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text_data))
        headers = {h.strip() for h in (reader.fieldnames or [])}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to parse CSV file: {exc}")

    missing = sorted(REQUIRED_COLUMNS - headers)
    if missing:
        run = IngestionRun(
            filename=filename,
            status="failed",
            rows_received=0,
            rows_inserted=0,
            rows_updated=0,
            rows_rejected=0,
            error_samples=[{"row": 0, "error": f"Missing required columns: {missing}"}],
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
        db.add(run)
        db.commit()
        raise HTTPException(
            status_code=422,
            detail={"message": f"Missing required columns: {missing}", "ingestion_run_id": run.id},
        )

    valid_buildings = {b.id for b in db.query(Building.id).all()}
    rows = list(reader)
    inserted = 0
    updated = 0
    rejected = 0
    errors: list[dict] = []

    for idx, r in enumerate(rows, start=2):
        try:
            bid = int(str(r.get("building_id", "")).strip())
            if bid not in valid_buildings:
                raise ValueError(f"Unknown building_id={bid} (valid: {sorted(valid_buildings)})")

            kwh_raw = str(r.get("consumption_kwh", "")).strip()
            kwh = float(kwh_raw)
            if kwh < 0 or kwh > 10000:
                raise ValueError(f"consumption_kwh={kwh} out of valid range [0, 10000]")

            ts_raw = str(r.get("timestamp", "")).strip()
            ts = pd.to_datetime(ts_raw, utc=True)
            if pd.isna(ts):
                raise ValueError(f"Invalid timestamp '{ts_raw}'")
            ts_dt = ts.to_pydatetime()

            temp = float(r["temperature_c"]) if r.get("temperature_c") not in (None, "") else None
            occ = int(float(r["occupancy_est"])) if r.get("occupancy_est") not in (None, "") else None
            src = str(r.get("source") or "csv_upload").strip()[:64]
            is_syn = "synthetic" in src.lower() or "demo" in src.lower()

            existing = (
                db.query(EnergyReading)
                .filter(EnergyReading.building_id == bid, EnergyReading.timestamp == ts_dt)
                .first()
            )
            if existing:
                existing.consumption_kwh = kwh
                existing.temperature_c = temp if temp is not None else existing.temperature_c
                existing.occupancy_est = occ if occ is not None else existing.occupancy_est
                existing.source = src
                existing.is_synthetic = is_syn
                updated += 1
            else:
                db.add(
                    EnergyReading(
                        building_id=bid,
                        timestamp=ts_dt,
                        consumption_kwh=kwh,
                        temperature_c=temp,
                        occupancy_est=occ,
                        source=src,
                        is_synthetic=is_syn,
                    )
                )
                inserted += 1
        except Exception as exc:
            rejected += 1
            if len(errors) < 10:
                errors.append({"row": idx, "error": str(exc)})

    db.commit()
    status = "failed" if (inserted + updated == 0 and rejected > 0) else ("partial" if rejected > 0 else "success")
    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    run = IngestionRun(
        filename=filename,
        status=status,
        rows_received=len(rows),
        rows_inserted=inserted,
        rows_updated=updated,
        rows_rejected=rejected,
        error_samples=errors,
        duration_ms=duration_ms,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    return {
        "ingestion_run_id": run.id,
        "filename": filename,
        "status": status,
        "rows_received": len(rows),
        "rows_inserted": inserted,
        "rows_updated": updated,
        "rows_rejected": rejected,
        "error_samples": errors,
        "duration_ms": duration_ms,
    }


@router.get("/uploads")
def list_ingestion_runs(limit: int = 20, db: Session = Depends(get_db)):
    runs = db.query(IngestionRun).order_by(IngestionRun.created_at.desc()).limit(min(limit, 100)).all()
    return {
        "items": [
            {
                "id": r.id,
                "filename": r.filename,
                "status": r.status,
                "rows_received": r.rows_received,
                "rows_inserted": r.rows_inserted,
                "rows_updated": r.rows_updated,
                "rows_rejected": r.rows_rejected,
                "error_samples": r.error_samples,
                "duration_ms": r.duration_ms,
                "created_at": r.created_at.isoformat().replace("+00:00", "Z"),
            }
            for r in runs
        ]
    }


@router.get("/history")
def get_energy_history(
    building_id: int | None = None,
    hours: int = Query(default=168, ge=6, le=2160),
    db: Session = Depends(get_db),
):
    latest_ts = db.query(func.max(EnergyReading.timestamp)).scalar()
    if not latest_ts:
        return {"items": [], "building_id": building_id, "hours": hours}
    if latest_ts.tzinfo is None:
        latest_ts = latest_ts.replace(tzinfo=timezone.utc)
    cutoff = latest_ts - timedelta(hours=hours)

    q = db.query(EnergyReading).filter(EnergyReading.timestamp >= cutoff)
    if building_id is not None:
        q = q.filter(EnergyReading.building_id == building_id)

    rows = q.order_by(EnergyReading.timestamp.asc()).all()
    bnames = {b.id: b.name for b in db.query(Building).all()}
    ml = get_ml_service()

    items = []
    for r in rows:
        ts_utc = r.timestamp if r.timestamp.tzinfo else r.timestamp.replace(tzinfo=timezone.utc)
        wk = int(ts_utc.weekday() >= 5)
        bkey = f"{r.building_id}:{wk}:{ts_utc.hour}"
        expected = ml.predictor.baselines.get(bkey, {}).get("mean_kwh")
        items.append(
            {
                "timestamp": ts_utc.isoformat().replace("+00:00", "Z"),
                "building_id": r.building_id,
                "building_name": bnames.get(r.building_id, f"Building {r.building_id}"),
                "consumption_kwh": round(r.consumption_kwh, 2),
                "expected_kwh": round(float(expected), 2) if expected is not None else None,
                "temperature_c": r.temperature_c,
                "occupancy_est": r.occupancy_est,
                "source": r.source,
                "is_synthetic": r.is_synthetic,
            }
        )

    return {"items": items, "total": len(items), "hours": hours, "is_synthetic": True}


@router.get("/summary")
def get_energy_summary(days: int = Query(default=7, ge=1, le=60), db: Session = Depends(get_db)):
    latest_ts = db.query(func.max(EnergyReading.timestamp)).scalar()
    if not latest_ts:
        return {"total_kwh": 0, "daily_trend": [], "by_building": []}
    if latest_ts.tzinfo is None:
        latest_ts = latest_ts.replace(tzinfo=timezone.utc)
    cutoff = latest_ts - timedelta(days=days)

    rows = (
        db.query(EnergyReading)
        .filter(EnergyReading.timestamp >= cutoff)
        .order_by(EnergyReading.timestamp.asc())
        .all()
    )
    buildings = {b.id: b for b in db.query(Building).all()}
    ml = get_ml_service()

    daily_map: dict[str, dict[str, float]] = {}
    bldg_map: dict[int, dict[str, float]] = {}
    total_actual = 0.0
    total_expected = 0.0

    for r in rows:
        ts_utc = r.timestamp if r.timestamp.tzinfo else r.timestamp.replace(tzinfo=timezone.utc)
        day_key = ts_utc.strftime("%Y-%m-%d")
        wk = int(ts_utc.weekday() >= 5)
        bkey = f"{r.building_id}:{wk}:{ts_utc.hour}"
        expected = float(ml.predictor.baselines.get(bkey, {}).get("mean_kwh", r.consumption_kwh))

        total_actual += r.consumption_kwh
        total_expected += expected

        d = daily_map.setdefault(day_key, {"actual_kwh": 0.0, "expected_kwh": 0.0, "count": 0})
        d["actual_kwh"] += r.consumption_kwh
        d["expected_kwh"] += expected
        d["count"] += 1

        bm = bldg_map.setdefault(r.building_id, {"actual_kwh": 0.0, "expected_kwh": 0.0, "peak_kwh": 0.0, "count": 0})
        bm["actual_kwh"] += r.consumption_kwh
        bm["expected_kwh"] += expected
        bm["peak_kwh"] = max(bm["peak_kwh"], r.consumption_kwh)
        bm["count"] += 1

    daily_trend = [
        {
            "date": k,
            "label": datetime.strptime(k, "%Y-%m-%d").strftime("%a %d"),
            "actual_kwh": round(v["actual_kwh"], 1),
            "expected_kwh": round(v["expected_kwh"], 1),
        }
        for k, v in sorted(daily_map.items())
    ]

    by_building = []
    for bid, v in sorted(bldg_map.items()):
        b = buildings.get(bid)
        dev_pct = ((v["actual_kwh"] - v["expected_kwh"]) / max(v["expected_kwh"], 1.0)) * 100.0
        by_building.append(
            {
                "building_id": bid,
                "building_name": b.name if b else f"Building {bid}",
                "building_type": b.building_type if b else "academic",
                "actual_kwh": round(v["actual_kwh"], 1),
                "expected_kwh": round(v["expected_kwh"], 1),
                "peak_kwh": round(v["peak_kwh"], 1),
                "avg_hourly_kwh": round(v["actual_kwh"] / max(v["count"], 1), 1),
                "deviation_pct": round(dev_pct, 2),
                "kwh_per_sqm": round(v["actual_kwh"] / max(b.area_sqm, 1.0), 2) if b else 0.0,
            }
        )

    # Illustrative efficiency index vs unoptimized static peak baseline (transparently labelled!)
    unoptimized_ref_kwh = total_expected * 1.47
    savings_vs_ref_pct = round(max(0.0, (1.0 - total_actual / max(unoptimized_ref_kwh, 1.0)) * 100.0), 1)

    return {
        "days": days,
        "total_actual_kwh": round(total_actual, 1),
        "total_expected_kwh": round(total_expected, 1),
        "net_deviation_pct": round(((total_actual - total_expected) / max(total_expected, 1.0)) * 100.0, 2),
        "efficiency_vs_static_baseline_pct": savings_vs_ref_pct,
        "savings_note": "Compared against an illustrative non-scheduled static campus baseline (synthetic demo calculation).",
        "daily_trend": daily_trend,
        "by_building": by_building,
        "is_synthetic": True,
    }
