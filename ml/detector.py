"""Contextual anomaly detection for CampusMind AI.

Compares each energy reading against the SAME building and comparable operating
context (weekend vs weekday, same hour of day, scheduled open vs closed).
Optionally combines IsolationForest outlier scores when available.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .schemas import BUILDING_MAP, AnomalyCandidate, is_scheduled_open


DEFAULT_BASELINE_PATH = Path(__file__).resolve().parent / "artifacts" / "contextual_baselines.json"


class ContextualAnomalyDetector:
    def __init__(
        self,
        baselines: dict[str, dict[str, float]] | None = None,
        z_threshold: float = 2.5,
        min_deviation_pct: float = 28.0,
        isolation_model: Any | None = None,
    ) -> None:
        self.z_threshold = float(z_threshold)
        self.min_deviation_pct = float(min_deviation_pct)
        self.isolation_model = isolation_model
        if baselines is not None:
            self.baselines = baselines
        elif DEFAULT_BASELINE_PATH.exists():
            self.baselines = json.loads(DEFAULT_BASELINE_PATH.read_text(encoding="utf-8"))
        else:
            self.baselines = {}

    def _baseline_for(self, building_id: int, is_weekend: int, hour: int) -> tuple[float, float]:
        key = f"{int(building_id)}:{int(is_weekend)}:{int(hour)}"
        if key in self.baselines:
            entry = self.baselines[key]
            return float(entry["mean_kwh"]), max(float(entry["std_kwh"]), 6.5)

        # Fallback to building spec heuristics when baseline file isn't seeded
        spec = BUILDING_MAP.get(int(building_id))
        if spec:
            open_now = is_scheduled_open(spec, hour, 5 if is_weekend else 1)
            mean = spec.base_kwh_active * 0.72 if open_now else spec.base_kwh_idle
            return float(mean), max(10.0, mean * 0.12)
        return 110.0, 15.0

    def _classify_type(
        self,
        open_flag: bool,
        is_weekend: bool,
        deviation_pct: float,
        hour: int,
        building_type: str,
    ) -> str:
        if deviation_pct < 0:
            return "unexpected_drop"
        if is_weekend and building_type in ("laboratory", "academic", "computing"):
            return "weekend_equipment_run"
        if not open_flag and (hour >= 20 or hour < 7):
            return "after_hours_usage"
        if open_flag and deviation_pct >= 35:
            return "occupancy_hvac_surge"
        return "consumption_spike"

    def _classify_severity(self, z_abs: float, dev_pct_abs: float, open_flag: bool) -> str:
        if (z_abs >= 4.5 or dev_pct_abs >= 110.0) and not open_flag:
            return "critical"
        if z_abs >= 3.8 or dev_pct_abs >= 70.0:
            return "high"
        if z_abs >= 2.9 or dev_pct_abs >= 42.0:
            return "medium"
        return "low"

    def detect(
        self,
        readings: list[dict[str, Any]],
        z_threshold: float | None = None,
        min_deviation_pct: float | None = None,
    ) -> list[dict[str, Any]]:
        """Detect contextual anomalies across a list of reading dicts."""
        threshold = float(z_threshold if z_threshold is not None else self.z_threshold)
        min_pct = float(min_deviation_pct if min_deviation_pct is not None else self.min_deviation_pct)

        candidates: list[dict[str, Any]] = []
        for r in readings:
            bid = int(r["building_id"])
            actual = float(r["consumption_kwh"])
            ts = pd.to_datetime(r["timestamp"], utc=True)
            hour = ts.hour
            dow = ts.day_of_week
            is_wk = int(dow >= 5)

            spec = BUILDING_MAP.get(bid)
            open_flag = is_scheduled_open(spec, hour, dow) if spec else (8 <= hour < 18 and not is_wk)
            btype = spec.building_type if spec else "academic"

            # Prefer caller-supplied predicted_kwh as expected baseline if available
            base_mean, base_std = self._baseline_for(bid, is_wk, hour)
            expected = float(r["expected_kwh"]) if r.get("expected_kwh") is not None else base_mean
            # Ensure denominator is reasonable
            expected_safe = max(expected, 15.0)
            deviation = actual - expected
            dev_pct = (deviation / expected_safe) * 100.0
            z_score = deviation / max(base_std, expected_safe * 0.08, 6.5)

            # Optional IsolationForest confirmation score
            iso_score: float | None = None
            if self.isolation_model is not None:
                try:
                    x_iso = pd.DataFrame(
                        [
                            {
                                "building_id": bid,
                                "hour": hour,
                                "is_weekend": is_wk,
                                "is_scheduled_open": int(open_flag),
                                "consumption_kwh": actual,
                            }
                        ]
                    )
                    iso_score = round(float(-self.isolation_model.score_samples(x_iso)[0]), 4)
                except Exception:
                    iso_score = None

            # Trigger only if statistically unusual AND practically meaningful (avoids noisy alerts)
            if abs(z_score) >= threshold and abs(dev_pct) >= min_pct:
                a_type = self._classify_type(open_flag, bool(is_wk), dev_pct, hour, btype)
                severity = self._classify_severity(abs(z_score), abs(dev_pct), open_flag)
                sched_label = "scheduled_open" if open_flag else ("weekend_closed" if is_wk else "after_hours_closed")
                direction = "above" if deviation > 0 else "below"
                hint = (
                    f"{actual:.1f} kWh observed vs {expected:.1f} kWh expected "
                    f"({abs(dev_pct):.1f}% {direction} contextual baseline, z={z_score:+.2f}) during {sched_label.replace('_', ' ')}."
                )

                candidates.append(
                    AnomalyCandidate(
                        building_id=bid,
                        timestamp=ts.isoformat().replace("+00:00", "Z"),
                        anomaly_type=a_type,
                        actual_kwh=round(actual, 2),
                        expected_kwh=round(expected, 2),
                        deviation_kwh=round(deviation, 2),
                        deviation_percentage=round(dev_pct, 2),
                        z_score=round(z_score, 2),
                        severity=severity,
                        schedule_state=sched_label,
                        isolation_score=iso_score,
                        explanation_hint=hint,
                        is_synthetic=bool(r.get("is_synthetic", True)),
                    ).to_dict()
                )

        # Sort highest severity / z-score first
        sev_rank = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        candidates.sort(key=lambda c: (sev_rank.get(c["severity"], 0), abs(c["z_score"])), reverse=True)
        return candidates
