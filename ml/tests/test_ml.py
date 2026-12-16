"""Unit tests for the standalone CampusMind AI ML package."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ml.data_generator import generate_campus_dataset
from ml.detector import ContextualAnomalyDetector
from ml.features import FEATURE_COLUMNS, engineer_features
from ml.predictor import CampusEnergyPredictor
from ml.train import train_model


def test_dataset_and_leakage_free_features():
    df = generate_campus_dataset(days=20, seed=7, inject_demo_anomalies=True)
    assert len(df) > 2000
    assert set(df["building_id"].unique()) == {1, 2, 3, 4, 5}
    assert df["is_synthetic"].all()

    feats = engineer_features(df, drop_na_lags=True)
    for col in FEATURE_COLUMNS:
        assert col in feats.columns
    # Verify shift(1) never equals current value identically across every row
    assert not (feats["lag_1h"].dropna() == feats["consumption_kwh"].loc[feats["lag_1h"].dropna().index]).all()


def test_train_predict_and_detect_roundtrip(tmp_path: Path):
    df = generate_campus_dataset(days=30, seed=11, inject_demo_anomalies=True)
    metrics = train_model(df=df, artifact_dir=tmp_path, test_ratio=0.2)

    assert metrics["overall"]["r2"] > 0.75
    assert metrics["overall"]["mae_kwh"] > 0
    assert len(metrics["per_building"]) == 5

    predictor = CampusEnergyPredictor(artifact_dir=tmp_path).load()
    pred = predictor.predict_next_hour(
        {
            "building_id": 2,
            "timestamp": "2026-12-16T21:00:00Z",
            "temperature_c": 22.8,
            "lag_1h": 115.0,
            "lag_24h": 100.0,
            "lag_168h": 99.0,
        }
    )
    assert pred["building_id"] == 2
    assert pred["model_name"] == "RandomForestRegressor"
    assert 40.0 < pred["predicted_consumption_kwh"] < 200.0

    horizon = predictor.predict_horizon(2, datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc), hours=24)
    assert len(horizon) == 24

    detector = ContextualAnomalyDetector(baselines=predictor.baselines, z_threshold=2.5)
    anomalies = detector.detect(
        [
            # Canonical CS Block 240 kWh at 9:30 PM -> MUST flag!
            {"building_id": 2, "timestamp": "2026-12-16T21:30:00Z", "consumption_kwh": 240.0, "expected_kwh": 100.0},
            # Normal daytime Academic Block peak -> MUST NOT flag!
            {"building_id": 1, "timestamp": "2026-12-16T13:00:00Z", "consumption_kwh": 205.0, "expected_kwh": 200.0},
        ]
    )
    assert len(anomalies) == 1
    assert anomalies[0]["building_id"] == 2
    assert anomalies[0]["anomaly_type"] == "after_hours_usage"
    assert anomalies[0]["severity"] in ("high", "critical")
    assert anomalies[0]["deviation_percentage"] == 140.0
