"""Train and evaluate the CampusMind AI RandomForestRegressor using a strict chronological split.

Outputs:
  - ml/artifacts/rf_energy_model.joblib
  - ml/artifacts/model_metrics.json (REAL measured holdout MAE, RMSE, R2 overall and per building)
  - ml/artifacts/contextual_baselines.json (per-building/hour/weekend normal baseline stats)
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from .data_generator import generate_campus_dataset
from .features import FEATURE_COLUMNS, engineer_features
from .schemas import BUILDING_MAP


def compute_contextual_baselines(df: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Compute robust normal baseline mean/std/median for (building_id, is_weekend, hour).

    Excludes known injected anomaly labels during baseline fitting when scenario_label exists.
    """
    work = df.copy()
    if "scenario_label" in work.columns:
        normal_mask = work["scenario_label"].isin(["normal", "normal_peak"])
        if normal_mask.sum() > 100:
            work = work[normal_mask]

    work["ts"] = pd.to_datetime(work["timestamp"], utc=True)
    work["hour"] = work["ts"].dt.hour
    work["is_weekend"] = (work["ts"].dt.day_of_week >= 5).astype(int)

    stats: dict[str, dict[str, float]] = {}
    for (bid, wk, hr), grp in work.groupby(["building_id", "is_weekend", "hour"]):
        vals = grp["consumption_kwh"].astype(float).values
        q1, q3 = float(np.percentile(vals, 25)), float(np.percentile(vals, 75))
        median = float(np.median(vals))
        mean = float(np.mean(vals))
        std = float(np.std(vals, ddof=1)) if len(vals) > 1 else max(6.0, mean * 0.08)
        # Guard against artificially tiny std causing false positives
        robust_std = max(std, 6.5, mean * 0.055)
        key = f"{int(bid)}:{int(wk)}:{int(hr)}"
        stats[key] = {
            "mean_kwh": round(mean, 2),
            "median_kwh": round(median, 2),
            "std_kwh": round(robust_std, 2),
            "iqr_kwh": round(max(q3 - q1, 5.0), 2),
            "sample_count": int(len(vals)),
        }
    return stats


def train_model(
    df: pd.DataFrame | None = None,
    artifact_dir: str | Path = "ml/artifacts",
    test_ratio: float = 0.2,
) -> dict:
    """Train RandomForestRegressor + optional IsolationForest + contextual baselines."""
    t0 = time.perf_counter()
    artifact_path = Path(artifact_dir)
    artifact_path.mkdir(parents=True, exist_ok=True)

    if df is None:
        df = generate_campus_dataset(days=90, seed=42, inject_demo_anomalies=True)

    # Train forecasting on normal operating data so spikes do not corrupt expected baseline
    train_source = df.copy()
    if "scenario_label" in train_source.columns:
        normal_df = train_source[train_source["scenario_label"].isin(["normal", "normal_peak"])].copy()
        if len(normal_df) > 2000:
            # Keep feature frame built over full timeline, then mask anomaly targets only in train
            feat_df = engineer_features(train_source, drop_na_lags=True)
            is_normal_target = feat_df["scenario_label"].isin(["normal", "normal_peak"])
        else:
            feat_df = engineer_features(train_source, drop_na_lags=True)
            is_normal_target = pd.Series(True, index=feat_df.index)
    else:
        feat_df = engineer_features(train_source, drop_na_lags=True)
        is_normal_target = pd.Series(True, index=feat_df.index)

    # Strict chronological split across unique timestamps (zero future leakage!)
    unique_ts = np.sort(feat_df["ts"].unique())
    split_idx = int(len(unique_ts) * (1.0 - test_ratio))
    split_ts = unique_ts[split_idx]

    train_mask = (feat_df["ts"] < split_ts) & is_normal_target
    test_mask = (feat_df["ts"] >= split_ts) & is_normal_target

    X_train = feat_df.loc[train_mask, FEATURE_COLUMNS]
    y_train = feat_df.loc[train_mask, "consumption_kwh"].astype(float)
    X_test = feat_df.loc[test_mask, FEATURE_COLUMNS]
    y_test = feat_df.loc[test_mask, "consumption_kwh"].astype(float)

    model = RandomForestRegressor(
        n_estimators=120,
        max_depth=16,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    mae = float(mean_absolute_error(y_test, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    r2 = float(r2_score(y_test, y_pred))

    # Per-building chronological holdout metrics
    per_building = []
    test_slice = feat_df.loc[test_mask].copy()
    test_slice["pred"] = y_pred
    for bid in sorted(test_slice["building_id"].unique()):
        sub = test_slice[test_slice["building_id"] == bid]
        spec = BUILDING_MAP.get(int(bid))
        per_building.append(
            {
                "building_id": int(bid),
                "building_name": spec.name if spec else f"Building {bid}",
                "samples": int(len(sub)),
                "mae_kwh": round(float(mean_absolute_error(sub["consumption_kwh"], sub["pred"])), 2),
                "rmse_kwh": round(float(np.sqrt(mean_squared_error(sub["consumption_kwh"], sub["pred"]))), 2),
                "r2": round(float(r2_score(sub["consumption_kwh"], sub["pred"])), 4),
            }
        )

    # Feature importances
    importances = sorted(
        [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in zip(FEATURE_COLUMNS, model.feature_importances_)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    # Residual std for uncertainty bounds
    residual_std = float(np.std(y_test - y_pred))

    # Fit optional lightweight IsolationForest on contextual deviation features (train only)
    train_iso_df = feat_df.loc[train_mask, ["building_id", "hour", "is_weekend", "is_scheduled_open", "consumption_kwh"]].copy()
    iso_forest = IsolationForest(n_estimators=80, contamination=0.02, random_state=42)
    iso_forest.fit(train_iso_df)

    # Fit contextual baseline lookup from train period only (avoid leaking test anomalies)
    baselines = compute_contextual_baselines(train_source[pd.to_datetime(train_source["timestamp"], utc=True) < split_ts])

    # Evaluate anomaly detector recall/precision against injected test scenarios!
    from .detector import ContextualAnomalyDetector

    detector = ContextualAnomalyDetector(
        baselines=baselines,
        z_threshold=2.5,
        isolation_model=iso_forest,
    )
    eval_slice = feat_df[feat_df["ts"] >= split_ts].copy()
    detected = detector.detect(eval_slice.to_dict(orient="records"))
    detected_keys = {(d["building_id"], d["timestamp"][:13]) for d in detected}

    injected_mask = ~eval_slice["scenario_label"].isin(["normal", "normal_peak"])
    normal_peak_mask = eval_slice["scenario_label"] == "normal_peak"

    injected_keys = {
        (int(r["building_id"]), str(r["timestamp"])[:13])
        for _, r in eval_slice[injected_mask].iterrows()
    }
    tp = len(injected_keys & detected_keys)
    fn = len(injected_keys - detected_keys)
    fp_normal_peak = sum(
        1
        for _, r in eval_slice[normal_peak_mask].iterrows()
        if (int(r["building_id"]), str(r["timestamp"])[:13]) in detected_keys
    )
    total_normal_rows = int((~injected_mask).sum())
    fp_total = len(detected_keys - injected_keys)
    precision = tp / (tp + fp_total) if (tp + fp_total) > 0 else 1.0
    recall = tp / len(injected_keys) if injected_keys else 1.0

    # Save artifacts
    model_bundle = {
        "model": model,
        "isolation_forest": iso_forest,
        "feature_columns": FEATURE_COLUMNS,
        "residual_std_kwh": round(residual_std, 2),
        "model_name": "RandomForestRegressor",
        "trained_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    joblib.dump(model_bundle, artifact_path / "rf_energy_model.joblib", compress=3)

    with open(artifact_path / "contextual_baselines.json", "w", encoding="utf-8") as f:
        json.dump(baselines, f, indent=2)

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    metrics = {
        "model_name": "RandomForestRegressor",
        "split_method": "chronological_holdout_80_20",
        "dataset_disclosure": "Synthetic 5-building hourly campus dataset (90 days, seeded & reproducible) — NOT live meter data.",
        "reference_benchmarks": "Schema aligned with ASHRAE Great Energy Predictor III & Building Data Genome Project 2.",
        "trained_at": model_bundle["trained_at"],
        "train_period_end": pd.Timestamp(split_ts).isoformat().replace("+00:00", "Z"),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "overall": {
            "mae_kwh": round(mae, 2),
            "rmse_kwh": round(rmse, 2),
            "r2": round(r2, 4),
            "residual_std_kwh": round(residual_std, 2),
        },
        "per_building": per_building,
        "feature_importances": importances,
        "anomaly_evaluation": {
            "z_threshold": 2.5,
            "injected_scenarios_in_holdout": len(injected_keys),
            "true_positives": tp,
            "false_negatives": fn,
            "false_positives_on_holdout": fp_total,
            "normal_peak_false_positives": fp_normal_peak,
            "normal_holdout_samples": total_normal_rows,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "fpr_percent": round((fp_total / max(total_normal_rows, 1)) * 100.0, 2),
        },
        "training_duration_ms": elapsed_ms,
        "limitations": [
            "Trained on synthetic hourly data simulating typical university schedules and mild Bengaluru weather.",
            "Sudden unscheduled events (exams, maintenance shutdowns) require operator confirmation.",
            "Predictions estimate expected usage; anomalies represent deviations, not confirmed hardware faults.",
        ],
    }
    with open(artifact_path / "model_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train CampusMind AI forecasting model.")
    parser.add_argument("--artifacts", default="ml/artifacts")
    parser.add_argument("--days", type=int, default=90)
    args = parser.parse_args()

    df = generate_campus_dataset(days=args.days, seed=42, inject_demo_anomalies=True)
    Path(args.artifacts).mkdir(parents=True, exist_ok=True)
    df.to_csv(Path(args.artifacts) / "synthetic_campus_90d.csv", index=False)
    result = train_model(df=df, artifact_dir=args.artifacts)
    print(json.dumps(result["overall"], indent=2))
    print("Per-building:", json.dumps(result["per_building"], indent=2))
    print("Anomaly eval:", json.dumps(result["anomaly_evaluation"], indent=2))
