# Operations Runbook & Hackathon Evidence Guide — CampusMind AI

> **Operate Pillar (30%):** Live health monitoring, diagnostics, fault/fallback drills, measured optimization, and recovery verification.

## Three Reproducible Operations Experiments

### Experiment 1: Malformed Record Validation Failure & Clean Retry
1. Go to **Utilities → CSV Meter Data Ingestion**.
2. Download **Malformed Test CSV** (`sample_data/campus_malformed_test.csv`) containing negative kWh, invalid building ID (`99`), and unparseable timestamp.
3. Upload it → Observe controlled `failed` status (`rows_rejected: 3`, exact row-level error messages logged to `ingestion_runs`, HTTP server stays healthy!).
4. Download **Sample Clean CSV** (`sample_data/campus_demo_upload.csv`) and upload → Observe `success` status with inserted/updated rows and clean audit entry!

### Experiment 2: LLM Outage / Chaos Drill (Zero-Downtime Fallback)
1. In **Investigation**, check **Force Fallback** (or set `LLM_DISABLED=true` in Infriqa environment variables and redeploy).
2. Click **Run AI Investigation** on the CS Block anomaly.
3. Verify:
   - `engine_mode` returns `"deterministic_fallback"` (`rule-engine-v1`).
   - Observed facts, hypotheses, recommended checks, and ticket creation ALL continue working with zero HTTP 500 errors.
   - `/api/ops` tracks exact `fallback_rate_pct` so operators detect unintended LLM degradation immediately.

### Experiment 3: Measured Query Optimization (Full Scan vs Composite Index)
1. Open **Operations → Live Query Index Benchmark** and click **Run Live Benchmark** (or run `python3 scripts/benchmark_ops.py --url <URL>`).
2. Records **actual live execution timings** comparing an unoptimized full-table scan filtered in Python vs SQL query backed by composite index `ix_energy_building_ts (building_id, timestamp)` + `EXPLAIN QUERY PLAN` + single ML inference latency!

## 4–5 Minute Walkthrough Video Script

- **0:00–0:40** — Explain the campus energy waste problem & why CampusMind AI focuses on the full operational loop rather than static charts.
- **0:40–1:20** — Show **Overview** (5-building interactive Digital Twin, Energy saved vs static ref, simulated AQI & Water Flow, bottom ticker).
- **1:20–2:20** — Trigger **+ CS Block 240 kWh @ 9:30 PM** in **Investigation**; run AI Investigation; highlight separated **Observed Facts** vs **Hypotheses** + deterministic fallback reliability.
- **2:20–3:10** — Click **Create Ticket**, jump to **Maintenance**, show duplicate-ticket protection, transition to **Resolved / Verified**, and show the post-resolution baseline verification chart.
- **3:10–3:50** — Explain **Analytics** (chronological split MAE/RMSE/R², feature importances, z-score tuner) and **Architecture** (standalone `ml/` -> FastAPI -> React SPA).
- **3:50–4:40** — Show **Infriqa** deployment, `/api/health`, `/operations` topology, persisted request logs, and run the **Live Query Index Benchmark** + malformed CSV retry!
