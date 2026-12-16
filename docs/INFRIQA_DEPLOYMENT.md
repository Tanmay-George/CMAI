# Infriqa Deployment Guide — CampusMind AI

This repository is engineered to push directly to GitHub and deploy cleanly on **[Infriqa](https://infriqa.ai/)** (Infriqa Managed / Azure Container Apps via root `Dockerfile`).

## Step 1: Push to GitHub

```bash
cd campusmind-ai
git init
git add .
git commit -m "Initial CampusMind AI release (ready for Infriqa)"
git branch -M main
git remote add origin https://github.com/<your-username>/campusmind-ai.git
git push -u origin main
```

> Verify `.env`, `data/*.db`, `node_modules/`, and `.venv/` are ignored (handled by `.gitignore`). `ml/artifacts/` **IS** committed (~9 MB) so Infriqa deploys with the trained model immediately ready!

## Step 2: Analyze & Deploy in Infriqa Studio

1. Open **[https://infriqa.ai/](https://infriqa.ai/)** and sign in.
2. Paste your public GitHub repository URL (`https://github.com/<your-username>/campusmind-ai`).
3. Review Infriqa's **AI App Deployment Plan**:
   - Runtime: **Docker** using root `./Dockerfile` (builds React/Vite SPA + runs FastAPI on port `8080`).
   - Database: Attach **Managed PostgreSQL** if available (auto-injects `DATABASE_URL`). If omitted, the container safely falls back to local SQLite (`./data/campusmind.db`) so demos always work!
   - Health check path: `/healthz` (readiness: `/api/health`).
4. Configure environment variables / secrets in Infriqa:

| Variable | Required | Recommended Value | Purpose |
|---|---|---|---|
| `PORT` | Yes | `8080` | HTTP listener port matching `Dockerfile` |
| `NODE_ENV` | Recommended | `production` | Keeps App Intelligence checks satisfied |
| `ENVIRONMENT` | Recommended | `production` | Runtime label shown in `/api/health` |
| `DATABASE_URL` | Optional (Recommended) | *(Infriqa managed Postgres URL)* | Persistent PostgreSQL; falls back to SQLite if unset |
| `SEED_ON_STARTUP` | Yes | `true` | Auto-seeds 5 buildings & 30d demo readings on empty DB |
| `CORS_ORIGINS` | Optional | `*` | Unified single-origin serving needs no cross-origin lock |
| `LLM_API_KEY` | Optional (Secret) | *(your OpenAI-compatible key)* | Enables live LLM investigations; blank uses deterministic fallback |
| `LLM_BASE_URL` | Optional | `https://api.openai.com/v1` | Override for OpenRouter / Groq / Azure OpenAI |
| `LLM_MODEL` | Optional | `gpt-4o-mini` | Model name for JSON investigation output |
| `LLM_DISABLED` | Optional | `false` | Set `true` to run the chaos/fallback drill! |

5. Approve & deploy on **Infriqa Managed**.

## Step 3: Verify Live Deployment

Once Infriqa gives you your live HTTPS URL (e.g. `https://campusmind-ai-dev.infriqa.ai`):

```bash
bash scripts/canary.sh https://<your-infriqa-url>
python3 scripts/benchmark_ops.py --url https://<your-infriqa-url>
```

Open these pages in a fresh browser session to verify:
- `/` — Interactive 5-building Campus Digital Twin + Energy / AQI / Water HUD cards
- `/investigation` — Click **+ CS Block 240 kWh @ 9:30 PM** → **Run AI Investigation** → **Create Ticket**
- `/maintenance` — Record resolution notes → **Mark Resolved** → **Verify Baseline Recovery**
- `/operations` — Check `/api/health`, DB dialect (`postgresql` on managed Postgres), request logs, and run **Live Benchmark**!

## Important Note About Re-Deploys & Secrets

- Infriqa preserves environment variables across redeploys. After running an `LLM_DISABLED=true` fallback drill, explicitly reset `LLM_DISABLED=false` before your next production deploy.
- Do **not** state that the app is "live on Infriqa" in submission forms until you have verified the public deployed URL yourself.

## Alternative Portable Deployment Paths

- **Docker Compose locally:** `docker compose up --build` (PostgreSQL 16 + unified app on `http://localhost:8080`).
- **Render Blueprint:** `render.yaml` is pre-configured for one-click Docker + managed Postgres.
- **Separate Frontend + Backend:** Use `backend/Dockerfile` + `frontend/Dockerfile` and set `VITE_API_URL` at frontend build time.
