"""Safe backend adapter around the standalone `ml` package.

Handles artifact loading, controlled error logging, and prediction/detection calls
without crashing FastAPI if an artifact is missing or temporarily unreadable.
"""

from __future__ import annotations

import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

# Ensure repo root is importable whether running from /app or /app/backend
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from ml.detector import ContextualAnomalyDetector
from ml.predictor import CampusEnergyPredictor, ModelLoadError

from .config import get_settings

logger = logging.getLogger("campusmind.ml")


class MLService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.predictor = CampusEnergyPredictor(artifact_dir=self.settings.ml_artifact_dir)
        self.detector = ContextualAnomalyDetector(
            z_threshold=self.settings.default_z_threshold,
            min_deviation_pct=self.settings.default_min_deviation_pct,
        )
        self.last_load_ms: float = 0.0
        self.inference_count: int = 0
        self.inference_errors: int = 0
        self.avg_inference_ms: float = 0.0
        self._load_safe()

    def _load_safe(self) -> None:
        t0 = time.perf_counter()
        try:
            self.predictor.load()
            self.detector = ContextualAnomalyDetector(
                baselines=self.predictor.baselines,
                z_threshold=self.settings.default_z_threshold,
                min_deviation_pct=self.settings.default_min_deviation_pct,
                isolation_model=self.predictor.isolation_forest,
            )
            self.last_load_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            logger.info("ML model loaded successfully in %.2f ms", self.last_load_ms)
        except ModelLoadError as exc:
            self.last_load_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            logger.error("ML model unavailable (service continues in degraded mode): %s", exc)

    def reload(self) -> dict[str, Any]:
        self._load_safe()
        return self.status()

    def status(self) -> dict[str, Any]:
        return {
            "loaded": self.predictor.loaded,
            "model_name": self.predictor.model_name,
            "trained_at": self.predictor.trained_at,
            "load_time_ms": self.last_load_ms,
            "load_error": self.predictor.load_error,
            "inference_count": self.inference_count,
            "inference_errors": self.inference_errors,
            "avg_inference_ms": round(self.avg_inference_ms, 2),
        }

    def predict_next_hour(self, record: dict[str, Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        try:
            res = self.predictor.predict_next_hour(record)
            elapsed = (time.perf_counter() - t0) * 1000.0
            self.inference_count += 1
            self.avg_inference_ms = (
                (self.avg_inference_ms * (self.inference_count - 1) + elapsed) / self.inference_count
            )
            return res
        except Exception as exc:
            self.inference_errors += 1
            logger.exception("Prediction failed: %s", exc)
            raise ModelLoadError(str(exc)) from exc

    def predict_horizon(
        self,
        building_id: int,
        start_timestamp: datetime,
        hours: int = 24,
        recent_kwh: list[float] | None = None,
    ) -> list[dict[str, Any]]:
        t0 = time.perf_counter()
        try:
            res = self.predictor.predict_horizon(
                building_id=building_id,
                start_timestamp=start_timestamp,
                hours=hours,
                recent_kwh=recent_kwh,
            )
            elapsed = (time.perf_counter() - t0) * 1000.0
            self.inference_count += 1
            self.avg_inference_ms = (
                (self.avg_inference_ms * (self.inference_count - 1) + elapsed) / self.inference_count
            )
            return res
        except Exception as exc:
            self.inference_errors += 1
            logger.exception("Horizon prediction failed: %s", exc)
            raise ModelLoadError(str(exc)) from exc

    def detect_anomalies(
        self,
        readings: list[dict[str, Any]],
        z_threshold: float | None = None,
        min_deviation_pct: float | None = None,
    ) -> list[dict[str, Any]]:
        return self.detector.detect(
            readings=readings,
            z_threshold=z_threshold,
            min_deviation_pct=min_deviation_pct,
        )

    def get_metrics(self) -> dict[str, Any]:
        return self.predictor.get_metrics()


_ml_service: MLService | None = None


def get_ml_service() -> MLService:
    global _ml_service
    if _ml_service is None:
        _ml_service = MLService()
    return _ml_service
