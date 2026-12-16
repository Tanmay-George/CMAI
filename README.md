# CampusMind AI — Smart University Operations Digital Twin

**Autonomous Campus Energy Anomaly Investigation & Maintenance Platform**
`DETECT → INVESTIGATE → RECOMMEND → RESOLVE → VERIFY`

Built for the **Infriqa Design. Build. Operate. Challenge** (ready to push to GitHub and deploy directly via root `Dockerfile` on Infriqa Managed).

---

## Transparency & Data Disclosure

- **Synthetic / Demo Data:** Seeded energy readings (5 buildings, 30–90 days hourly), indoor air quality (`AQI`, `CO₂`, `PM2.5`), water/greywater flow, and chiller telemetry are **clearly labelled synthetic/simulated demo data** — never claimed as live physical sensors.
- **AI Hypotheses vs Verified Facts:** Anomaly investigations strictly separate server-verified `observed_facts` from `possible_causes` (hypotheses). No equipment fault is treated as confirmed until verified by a human technician.
- **Real Measured Metrics Only:** All ML evaluation numbers (MAE, RMSE, R², precision/recall) and Operations benchmark timings are measured live from code execution — never fabricated.
- **Deployment Status:** This repository is production-ready for Infriqa deployment; do not claim a live Infriqa URL until deployed and verified via `scripts/canary.sh`.

---

## Features Across 8 Connected Views

1. **Overview (Campus Digital Twin):** Interactive 5-building isometric digital twin with pulsing health pins, floating glassmorphic **Energy** trend, **Air Quality**, **Water Flow** radial gauge, **Active Anomaly** spotlight, 5-step operational loop strip, and live alert ticker.
2. **Buildings & Forecasts:** Per-building load profiles, schedules, chiller zones, simulated AQI, recent anomalies, tickets, and 24-hour `RandomForestRegressor` forecasts.
3. **Utilities & CSV Ingestion:** Drag-and-drop validated CSV upload (with downloadable clean + malformed test CSVs), row-level rejection audits, simulated chiller plant status, and batch 24h forecast runner.
4. **AI Investigation Center:** Contextual anomaly queue, severity filters, 1-click demo scenario triggers (including the canonical **CS Block 240 kWh at 9:30 PM vs 100 kWh expected**), actual-vs-expected chart, structured **Observed Facts vs Hypotheses**, recommended technician checks, OpenAI-compatible LLM integration with **deterministic safe fallback** (`Force Fallback` drill toggle).
5. **Maintenance Workflow:** Ticket CRUD, duplicate-ticket protection (`HTTP 409`), team assignment, resolution notes, `open → in_progress → resolved → verified` workflow, and post-resolution baseline verification chart.
6. **Sustainability & Telemetry:** Energy comparison vs illustrative static baseline, estimated CO₂e avoided (`0.716 kg/kWh`), solar rooftop offset, greywater recycling radial gauge, and building comfort matrix.
7. **ML Evaluation & Analytics:** Real chronological 80/20 holdout MAE / RMSE / R² overall & per building, feature importances, live z-score sensitivity tuner, and documented limitations.
8. **Operations & Infriqa Ops (`/operations`):** Live `/api/health` & `/api/ops` diagnostics, service topology graph, LLM fallback rate tracker, persisted API request logs, and live **SQL Index Optimization Benchmark** (`EXPLAIN QUERY PLAN`).

---

## Real Measured ML Performance (Chronological 80/20 Holdout)

| Metric | Value | Notes |
|---|---|---|
| Model | `RandomForestRegressor` (120 trees) | Standalone `ml/` package, zero FastAPI/React deps |
| Overall MAE | **3.33 kWh** | 1,984 unseen holdout hourly rows (synthetic) |
| Overall RMSE | **5.18 kWh** | Strict chronological split (no future leakage) |
| Overall R² | **0.9902** | Synthetic clean schedules; real meters have higher noise |
| Anomaly Recall / Precision | **1.00 / 1.00** | 11/11 injected scenarios caught, 0 normal-peak FPs (`z≥2.5`) |

Full per-building breakdown & limitations: [`docs/ML_METHODOLOGY.md`](docs/ML_METHODOLOGY.md).

---

## Repository Structure

```text
campusmind-ai/
├── Dockerfile                # Multi-stage unified build for Infriqa Managed (PORT=8080)
├── docker-compose.yml        # Local PostgreSQL 16 + unified app
├── infriqa.yaml              # Declarative Infriqa service/env/healthcheck manifest
├── render.yaml               # Portable Render blueprint
├── .env.example              # Environment variable template (no secrets committed)
├── .github/workflows/ci.yml  # CI: ML + backend pytest & Vite production build
├── ml/                       # Member 1 — Standalone ML package + trained artifacts (~9 MB)
├── backend/                  # Member 2 — FastAPI, SQLAlchemy, AI Agent, Ops & tests
├── frontend/                 # Member 3 — React 18 + Vite + Tailwind + Recharts UI
├── sample_data/              # Clean demo upload CSV & malformed validation test CSV
├── scripts/                  # canary.sh & benchmark_ops.py
└── docs/                     # Architecture, ML methodology, Infriqa deploy & Ops runbook
```

---

## Quick Start (Local)

### Option A — Docker Compose (PostgreSQL 16 + Unified App)
```bash
cp .env.example .env
docker compose up --build
# Open http://localhost:8080
# API Docs: http://localhost:8080/docs
# Health: http://localhost:8080/api/health
```

### Option B — Local Python + Vite Dev Mode
```bash
# 1. Backend (runs on :8080, auto-creates SQLite DB & seeds 30d demo data)
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8080 --reload

# 2. Frontend (separate terminal, runs on :5173 with /api proxy to :8080)
cd frontend
npm install
npm run dev
```

### Run Tests & Re-Train ML
```bash
python3 -m pytest -v                   # ML unit tests + FastAPI integration tests
python3 -m ml.train --days 90          # Reproduce artifacts & model_metrics.json
bash scripts/canary.sh http://127.0.0.1:8080
```

---

## Deploying to Infriqa

See the full step-by-step guide in [`docs/INFRIQA_DEPLOYMENT.md`](docs/INFRIQA_DEPLOYMENT.md):
1. Push this repo to GitHub.
2. Open [Infriqa](https://infriqa.ai/) and paste your public GitHub URL.
3. Deploy via the root `Dockerfile` (`PORT=8080`, healthcheck `/healthz`).
4. Optionally attach Managed PostgreSQL (`DATABASE_URL`) and `LLM_API_KEY` (works safely without either!).
5. Run `bash scripts/canary.sh https://<your-infriqa-url>` to capture live verification evidence.

---

## Documentation Index

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — System design, data contracts, cloud fit & security
- [`docs/ML_METHODOLOGY.md`](docs/ML_METHODOLOGY.md) — Features, chronological split, measured metrics & limitations
- [`docs/INFRIQA_DEPLOYMENT.md`](docs/INFRIQA_DEPLOYMENT.md) — Infriqa Managed & GitHub deployment guide
- [`docs/OPERATIONS_RUNBOOK.md`](docs/OPERATIONS_RUNBOOK.md) — 3 real Ops experiments & 4–5 min walkthrough script
