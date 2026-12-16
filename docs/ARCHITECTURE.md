# Architecture & Design — CampusMind AI

> **Design Pillar (25%):** Application architecture, AI/agent workflow, data contracts, cloud fit, cost, and security.

## 1. Problem & Value Proposition

University campuses operate diverse buildings (academic blocks, computing clusters, laboratories, libraries, hostels) with wildly different schedules. Static dashboards show raw kWh spikes without context—forcing facilities teams to guess whether a reading is normal daytime demand or after-hours waste.

**CampusMind AI** closes the full operational loop:

```text
Ingest (CSV / Synthetic) → Predict (Expected Baseline) → Detect (Contextual Anomaly)
    → Investigate (Evidence-Grounded AI Agent) → Resolve & Verify (Ticket + Post-Fix Chart)
```

## 2. System Architecture

```mermaid
flowchart LR
    U[Operator / Judge Browser] -->|HTTPS Same-Origin JSON| SPA[React 18 + Vite Digital Twin UI]
    SPA -->|/api/* & /healthz| API[FastAPI Orchestrator\nPort 8080]
    API --> ML[Standalone ML Package\nRandomForestRegressor + Contextual Detector]
    API --> AG[AI Investigation Agent\nOpenAI-Compatible LLM + Rule Engine Fallback]
    API --> DB[(PostgreSQL 16 Managed\nor SQLite Local Fallback)]
    API --> OBS[Ops & Telemetry\nStructured JSON Logs · /api/ops · EXPLAIN Benchmark]
```

### Deployment Topology Decision (Infriqa Fit)

We provide **two clean deployment topologies** from one repository:
1. **Primary (Recommended for Infriqa Managed Free Tier):** Unified multi-stage root `Dockerfile` — Stage 1 builds the React/Vite SPA (`node:20-alpine`), Stage 2 runs FastAPI (`python:3.12-slim`) serving `/api/*`, `/healthz`, `/docs`, AND the compiled SPA on `PORT=8080`.
   - Zero cross-origin/CORS friction in production.
   - Fits cleanly within Infriqa's single active managed app Free tier.
   - Automatically connects to managed PostgreSQL when `DATABASE_URL` is injected, or falls back gracefully to SQLite.
2. **Optional Multi-Service Topology:** Separate `backend/Dockerfile`, `frontend/Dockerfile` (Nginx), and `docker-compose.yml` (PostgreSQL 16 + app) for multi-container environments.

## 3. Data Entities & Indexes

| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `buildings` | 5 campus buildings, schedules, chiller zones, twin coordinates | `id` PK, `code` unique |
| `energy_readings` | Time-series hourly kWh readings + weather/occupancy context | `UNIQUE(building_id, timestamp)`, `ix_energy_building_ts` |
| `predictions` | Persisted 24h–168h RandomForest forecasts & bounds | `ix_pred_building_ts` |
| `anomalies` | Contextual anomalies (`severity`, `z_score`, `status`) | `ix_anomaly_building_status`, `ix_anomaly_detected_at` |
| `investigations` | Structured AI/fallback reports (facts separated from hypotheses) | `anomaly_id` FK |
| `maintenance_tickets` | Work orders (`open → in_progress → resolved → verified`) | `ticket_code` unique, `ix_ticket_status_priority` |
| `ingestion_runs` | Audit log of every CSV upload (success, partial, failed) | `created_at` |
| `request_logs` | Persisted API latency & HTTP status telemetry for `/api/ops` | `ix_req_logs_created` |

## 4. Security & Reliability Controls

- **Zero secrets in code or browser bundle:** All API keys and DB credentials come from environment variables (`LLM_API_KEY`, `DATABASE_URL`).
- **Non-root container execution:** Runtime runs as `appuser` (UID 1001).
- **Path-traversal guard:** Static SPA fallback resolves paths strictly inside `frontend/dist`.
- **CSV input hardening:** `.csv` extension check, 10 MB size cap, strict column checks, numeric range bounds (`[0, 10000]` kWh), per-row error capture without crashing the service.
- **Security headers:** `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Response-Time-Ms`.
- **AI grounding & fallback:** LLM NEVER receives raw database access and NEVER fabricates facts—`observed_facts` are always server-generated from persisted SQL records, and any LLM failure/timeout/`LLM_DISABLED=true` falls back deterministically to `rule-engine-v1`.
