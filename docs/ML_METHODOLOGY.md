# ML Methodology & Measured Evaluation — CampusMind AI

> **Data Transparency Disclosure:** All training and demo telemetry in this repository is **synthetic hourly data** simulating 5 university buildings over 90 days (10,805 rows, seeded deterministically with `seed=42`). Schema and operating patterns are modeled after public benchmarks (*ASHRAE Great Energy Predictor III* and *Building Data Genome Project 2*). It is **not** live campus meter data.

## 1. Standalone Package (`ml/`)

The `ml/` module has zero dependencies on FastAPI or React:
- `ml/schemas.py` — `BuildingSpec`, `PredictionResult`, `AnomalyCandidate`, operating schedules
- `ml/data_generator.py` — Deterministic 5-building dataset + injected scenarios
- `ml/features.py` — Leakage-free backward-looking feature engineering
- `ml/train.py` — Chronological 80/20 split training + artifact & metric serialization
- `ml/predictor.py` — `CampusEnergyPredictor` (next-hour + recursive 24h/168h horizon)
- `ml/detector.py` — `ContextualAnomalyDetector` (building/hour/weekend baseline z-score + optional `IsolationForest`)

## 2. Leakage-Free Feature Set

All 15 features exist strictly at prediction time:
- Building identity & type: `building_id`, `building_type_code`
- Cyclical time encodings: `hour`, `hour_sin`, `hour_cos`, `day_of_week`, `dow_sin`, `dow_cos`
- Schedule context: `is_weekend`, `is_scheduled_open`
- Weather context: `temperature_c` (diurnal fallback if omitted on CSV upload)
- Backward-only lags (`shift >= 1`): `lag_1h`, `lag_24h`, `lag_168h`, `rolling_mean_24h`

## 3. Actual Measured Chronological Holdout Metrics

Measured directly by `python -m ml.train --artifacts ml/artifacts --days 90` (strict chronological split — final 20% unseen timestamps):

| Scope | MAE (kWh) | RMSE (kWh) | R² | Test Samples |
|---|---:|---:|---:|---:|
| **Overall Campus** | **3.33** | **5.18** | **0.9902** | **1,984** |
| Academic Block | 3.19 | 4.36 | 0.9929 | 396 |
| CS Block | 3.74 | 7.61 | 0.9786 | 395 |
| Engineering Lab | 3.47 | 4.99 | 0.9948 | 397 |
| Library | 3.15 | 4.04 | 0.9888 | 398 |
| Hostel | 3.10 | 4.04 | 0.9825 | 398 |

### Contextual Anomaly Detection (Holdout Window, `z ≥ 2.5`, `min_dev ≥ 28%`)

- Injected scenario timestamps in holdout: **11**
- True positives detected: **11** (Recall: **1.00**)
- False positives on holdout (1,984 normal rows): **0** (Precision: **1.00**, FPR: **0.00%**)
- Normal weekday daytime peak false positives: **0** (proves contextual comparison avoids flagging busy occupied hours!)

## 4. Known Limitations

1. Real-world campus meters contain unscheduled events (exams, construction, outages), missing packets, and non-stationary weather variance that would lower R² compared to clean synthetic data.
2. High-deviation flags indicate **statistical deviations**, never confirmed hardware faults. Human inspection is mandatory.
3. Baseline lookups are fitted from normal operating history; major building retrofits require re-training (`python -m ml.train`).
