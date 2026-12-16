"""ML Prediction endpoints (run forecasts, fetch latest, view real measured evaluation metrics)."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..ml_adapter import get_ml_service
from ..models import Building, EnergyReading, Prediction
from ..schemas import PredictionRunRequest

router = APIRouter(prefix="/api/predictions", tags=["Predictions"])


@router.post("/run")
def run_predictions(payload: PredictionRunRequest, db: Session = Depends(get_db)):
    ml = get_ml_service()
    if not ml.predictor.loaded:
        raise HTTPException(
            status_code=503,
            detail=f"ML model artifact unavailable: {ml.predictor.load_error}",
        )

    if payload.building_id is not None:
        targets = [db.get(Building, payload.building_id)]
        if not targets[0]:
            raise HTTPException(status_code=404, detail=f"Building {payload.building_id} not found")
    else:
        targets = db.query(Building).order_by(Building.id.asc()).all()

    created = []
    for b in targets:
        latest_ts = (
            db.query(func.max(EnergyReading.timestamp))
            .filter(EnergyReading.building_id == b.id)
            .scalar()
        )
        start_ts = latest_ts or datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        if start_ts.tzinfo is None:
            start_ts = start_ts.replace(tzinfo=timezone.utc)

        tail = (
            db.query(EnergyReading.consumption_kwh)
            .filter(EnergyReading.building_id == b.id)
            .order_by(EnergyReading.timestamp.desc())
            .limit(168)
            .all()
        )
        recent_kwh = [float(x[0]) for x in reversed(tail)]

        # Replace previous future horizon predictions for this building cleanly
        db.query(Prediction).filter(Prediction.building_id == b.id).delete()
        forecasts = ml.predict_horizon(
            building_id=b.id,
            start_timestamp=start_ts,
            hours=payload.horizon_hours,
            recent_kwh=recent_kwh,
        )
        for f in forecasts:
            p = Prediction(
                building_id=b.id,
                timestamp=pd.to_datetime(f["prediction_timestamp"], utc=True).to_pydatetime(),
                predicted_kwh=f["predicted_consumption_kwh"],
                lower_bound_kwh=f["lower_bound_kwh"],
                upper_bound_kwh=f["upper_bound_kwh"],
                model_name=f["model_name"],
                horizon_hours=f["horizon_hours"],
            )
            db.add(p)
            created.append({**f, "building_name": b.name})

    db.commit()
    return {
        "model_name": ml.predictor.model_name,
        "horizon_hours": payload.horizon_hours,
        "predictions_generated": len(created),
        "items": created,
    }


@router.get("/latest")
def get_latest_predictions(
    building_id: int | None = None,
    limit: int = Query(default=120, ge=1, le=840),
    db: Session = Depends(get_db),
):
    q = db.query(Prediction)
    if building_id is not None:
        q = q.filter(Prediction.building_id == building_id)
    rows = q.order_by(Prediction.timestamp.asc()).limit(limit).all()
    bnames = {b.id: b.name for b in db.query(Building).all()}
    return {
        "items": [
            {
                "id": p.id,
                "building_id": p.building_id,
                "building_name": bnames.get(p.building_id, f"Building {p.building_id}"),
                "timestamp": p.timestamp.isoformat().replace("+00:00", "Z"),
                "predicted_kwh": round(p.predicted_kwh, 2),
                "lower_bound_kwh": p.lower_bound_kwh,
                "upper_bound_kwh": p.upper_bound_kwh,
                "model_name": p.model_name,
                "horizon_hours": p.horizon_hours,
            }
            for p in rows
        ],
        "total": len(rows),
    }


@router.get("/metrics")
def get_model_metrics():
    """Return real measured chronological holdout metrics saved by ml/train.py."""
    ml = get_ml_service()
    metrics = ml.get_metrics()
    if not metrics:
        raise HTTPException(status_code=404, detail="Model metrics file not found. Run `python -m ml.train`.")
    return {**metrics, "runtime_status": ml.status()}
