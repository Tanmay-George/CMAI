"""CampusMind AI — FastAPI Application Entry Point.

Serves:
  - /api/*       REST endpoints (buildings, energy, predictions, anomalies, agents, tickets, campus, ops)
  - /healthz     Minimal liveness probe for Infriqa / Azure Container Apps / Docker
  - /*           Built React/Vite SPA static assets (unified single-container deployment)
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from pathlib import Path
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import SessionLocal, init_db
from .ml_adapter import get_ml_service
from .models import RequestLog
from .routers import agents, anomalies, buildings, campus, energy, health, predictions, tickets
from .seed import seed_database
from .services.ops_tracker import get_ops_tracker

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
)
logger = logging.getLogger("campusmind.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s (env=%s, port=%d)", settings.app_name, settings.app_version, settings.environment, settings.port)
    init_db()
    get_ml_service()  # Warm ML model once at startup
    if settings.seed_on_startup:
        db = SessionLocal()
        try:
            summary = seed_database(db)
            logger.info("Startup seed result: %s", summary)
        except Exception as exc:
            logger.exception("Startup seeding failed (service remains available): %s", exc)
        finally:
            db.close()
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title="CampusMind AI API",
    description=(
        "Autonomous Campus Energy Anomaly Investigation & Maintenance Platform. "
        "Note: Seeded and simulated telemetry are clearly labelled as synthetic demo data."
    ),
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=settings.cors_origins != "*",
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def observability_and_security_middleware(request: Request, call_next):
    t0 = time.perf_counter()
    error_detail = None
    try:
        response = await call_next(request)
    except Exception as exc:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        error_detail = f"{type(exc).__name__}: {str(exc)[:180]}"
        logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, error_detail)
        get_ops_tracker().record(request.method, request.url.path, 500, latency_ms, error_detail)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    path = request.url.path

    # Add baseline security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Response-Time-Ms"] = str(latency_ms)

    # Record API metrics (skip noisy static assets & probes)
    if path.startswith("/api/") and not path.startswith("/api/ops/logs"):
        get_ops_tracker().record(request.method, path, response.status_code, latency_ms, error_detail)
        # Persist logs to DB best-effort (never break request on logging error)
        try:
            db = SessionLocal()
            db.add(
                RequestLog(
                    method=request.method,
                    path=path[:200],
                    status_code=response.status_code,
                    latency_ms=latency_ms,
                    error_detail=f"HTTP {response.status_code}" if response.status_code >= 400 else None,
                )
            )
            db.commit()
            db.close()
        except Exception:
            pass

    return response


# Register routers
app.include_router(health.router)
app.include_router(buildings.router)
app.include_router(energy.router)
app.include_router(predictions.router)
app.include_router(anomalies.router)
app.include_router(agents.router)
app.include_router(tickets.router)
app.include_router(campus.router)


# Optional unified SPA static serving (when frontend/dist exists inside Docker or prod build)
_dist_dir = Path(settings.frontend_dist_dir)
if _dist_dir.exists() and (_dist_dir / "index.html").exists():
    assets_dir = _dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "API endpoint not found"})
        candidate = (_dist_dir / full_path).resolve()
        # Prevent path traversal outside frontend/dist
        if full_path and str(candidate).startswith(str(_dist_dir.resolve())) and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_dist_dir / "index.html"))
else:

    @app.get("/", include_in_schema=False)
    async def root_info():
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/api/health",
            "note": "Frontend build not found in frontend/dist; run Vite dev server or build frontend.",
        }
