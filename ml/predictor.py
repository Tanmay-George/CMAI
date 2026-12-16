"""Reusable energy consumption predictor for CampusMind AI.

Exposes ordinary Python functions returning predictable dictionaries compatible
with Pydantic schemas. Fails gracefully if model artifacts are unavailable.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from .features import FEATURE_COLUMNS
from .schemas import BUILDING_MAP, BUILDING_TYPE_CODE, PredictionResult, is_scheduled_open


DEFAULT_ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"


class ModelLoadError(RuntimeError):
    """Raised when the trained model artifact cannot be loaded."""


class CampusEnergyPredictor:
    def __init__(self, artifact_dir: str | Path | None = None) -> None:
        self.artifact_dir = Path(artifact_dir) if artifact_dir else DEFAULT_ARTIFACT_DIR
        self.model = None
        self.isolation_forest = None
        self.feature_columns: list[str] = list(FEATURE_COLUMNS)
        self.residual_std_kwh: float = 8.0
        self.model_name: str = "RandomForestRegressor"
        self.trained_at: str | None = None
        self.metrics: dict[str, Any] = {}
        self.baselines: dict[str, dict[str, float]] = {}
        self.loaded: bool = False
        self.load_error: str | None = None

    def load(self) -> "CampusEnergyPredictor":
        model_path = self.artifact_dir / "rf_energy_model.joblib"
        metrics_path = self.artifact_dir / "model_metrics.json"
        baselines_path = self.artifact_dir / "contextual_baselines.json"
        try:
            if not model_path.exists():
                raise ModelLoadError(f"Model artifact not found at {model_path}")
            bundle = joblib.load(model_path)
            self.model = bundle["model"]
            self.isolation_forest = bundle.get("isolation_forest")
            self.feature_columns = bundle.get("feature_columns", list(FEATURE_COLUMNS))
            self.residual_std_kwh = float(bundle.get("residual_std_kwh", 8.0))
            self.model_name = bundle.get("model_name", "RandomForestRegressor")
            self.trained_at = bundle.get("trained_at")
            if metrics_path.exists():
                self.metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
            if baselines_path.exists():
                self.baselines = json.loads(baselines_path.read_text(encoding="utf-8"))
            self.loaded = True
            self.load_error = None
            return self
        except Exception as exc:
            self.loaded = False
            self.load_error = str(exc)
            raise ModelLoadError(f"Failed to load CampusMind ML model: {exc}") from exc

    def ensure_loaded(self) -> None:
        if not self.loaded:
            self.load()

    def _build_feature_row(self, feature_record: dict[str, Any]) -> dict[str, Any]:
        bid = int(feature_record["building_id"])
        spec = BUILDING_MAP.get(bid)
        ts_raw = feature_record.get("timestamp") or feature_record.get("prediction_timestamp")
        if isinstance(ts_raw, str):
            ts = pd.to_datetime(ts_raw, utc=True).to_pydatetime()
        elif isinstance(ts_raw, datetime):
            ts = ts_raw if ts_raw.tzinfo else ts_raw.replace(tzinfo=timezone.utc)
        else:
            ts = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

        hour = int(feature_record.get("hour", ts.hour))
        dow = int(feature_record.get("day_of_week", ts.weekday()))
        is_wk = int(dow >= 5)
        open_flag = int(
            feature_record.get(
                "is_scheduled_open",
                is_scheduled_open(spec, hour, dow) if spec else (8 <= hour < 18 and not is_wk),
            )
        )
        temp = float(
            feature_record.get(
                "temperature_c",
                24.0 + 4.5 * np.sin(2.0 * np.pi * (hour - 8) / 24.0),
            )
        )

        # Fallback baseline for lags if caller doesn't pass full lag history
        bkey = f"{bid}:{is_wk}:{hour}"
        baseline_kwh = self.baselines.get(bkey, {}).get(
            "mean_kwh",
            (spec.base_kwh_active * 0.7 if (spec and open_flag) else (spec.base_kwh_idle if spec else 100.0)),
        )
        lag_1h = float(feature_record.get("lag_1h", baseline_kwh))
        lag_24h = float(feature_record.get("lag_24h", baseline_kwh))
        lag_168h = float(feature_record.get("lag_168h", baseline_kwh))
        rolling_24h = float(feature_record.get("rolling_mean_24h", (lag_1h + lag_24h) / 2.0))

        return {
            "building_id": bid,
            "building_type_code": BUILDING_TYPE_CODE.get(spec.building_type, 0) if spec else 0,
            "hour": hour,
            "hour_sin": float(np.sin(2.0 * np.pi * hour / 24.0)),
            "hour_cos": float(np.cos(2.0 * np.pi * hour / 24.0)),
            "day_of_week": dow,
            "dow_sin": float(np.sin(2.0 * np.pi * dow / 7.0)),
            "dow_cos": float(np.cos(2.0 * np.pi * dow / 7.0)),
            "is_weekend": is_wk,
            "is_scheduled_open": open_flag,
            "temperature_c": round(temp, 2),
            "lag_1h": round(lag_1h, 2),
            "lag_24h": round(lag_24h, 2),
            "lag_168h": round(lag_168h, 2),
            "rolling_mean_24h": round(rolling_24h, 2),
            "_ts_iso": ts.isoformat().replace("+00:00", "Z"),
        }

    def predict_next_hour(self, feature_record: dict[str, Any]) -> dict[str, Any]:
        """Predict expected consumption_kwh for a single building/timestamp record."""
        self.ensure_loaded()
        row = self._build_feature_row(feature_record)
        X = pd.DataFrame([{col: row[col] for col in self.feature_columns}])
        pred = float(max(10.0, self.model.predict(X)[0]))
        margin = 1.96 * self.residual_std_kwh

        return PredictionResult(
            building_id=row["building_id"],
            predicted_consumption_kwh=round(pred, 2),
            prediction_timestamp=row["_ts_iso"],
            model_name=self.model_name,
            horizon_hours=1,
            lower_bound_kwh=round(max(5.0, pred - margin), 2),
            upper_bound_kwh=round(pred + margin, 2),
            features_used={
                "hour": row["hour"],
                "is_weekend": bool(row["is_weekend"]),
                "is_scheduled_open": bool(row["is_scheduled_open"]),
                "temperature_c": row["temperature_c"],
                "lag_24h": row["lag_24h"],
            },
        ).to_dict()

    def predict_horizon(
        self,
        building_id: int,
        start_timestamp: datetime,
        hours: int = 24,
        recent_kwh: list[float] | None = None,
    ) -> list[dict[str, Any]]:
        """Generate multi-step recursive hourly forecast (e.g., 24h or 168h / 7-day)."""
        self.ensure_loaded()
        hours = max(1, min(int(hours), 168))
        ts0 = start_timestamp if start_timestamp.tzinfo else start_timestamp.replace(tzinfo=timezone.utc)
        ts0 = ts0.replace(minute=0, second=0, microsecond=0)

        history = list(recent_kwh) if recent_kwh else []
        results: list[dict[str, Any]] = []

        for h in range(1, hours + 1):
            ts = ts0 + timedelta(hours=h)
            wk = int(ts.weekday() >= 5)
            bkey = f"{int(building_id)}:{wk}:{ts.hour}"
            bmean = self.baselines.get(bkey, {}).get("mean_kwh", 110.0)

            lag_1 = history[-1] if len(history) >= 1 else bmean
            lag_24 = history[-24] if len(history) >= 24 else bmean
            lag_168 = history[-168] if len(history) >= 168 else bmean
            rolling_24 = float(np.mean(history[-24:])) if history else bmean

            pred = self.predict_next_hour(
                {
                    "building_id": building_id,
                    "timestamp": ts,
                    "lag_1h": lag_1,
                    "lag_24h": lag_24,
                    "lag_168h": lag_168,
                    "rolling_mean_24h": rolling_24,
                }
            )
            pred["horizon_hours"] = h
            history.append(pred["predicted_consumption_kwh"])
            results.append(pred)

        return results

    def get_metrics(self) -> dict[str, Any]:
        if not self.metrics and (self.artifact_dir / "model_metrics.json").exists():
            self.metrics = json.loads((self.artifact_dir / "model_metrics.json").read_text(encoding="utf-8"))
        return self.metrics
