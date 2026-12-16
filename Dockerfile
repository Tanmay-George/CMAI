# ==============================================================================
# CampusMind AI — Unified Production Dockerfile for Infriqa Managed Deployment
# Stage 1: Build React/Vite frontend SPA
# Stage 2: Python 3.12 FastAPI backend serving /api/* + /healthz + built SPA
# ==============================================================================

FROM node:20-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
COPY frontend/ ./
# Empty VITE_API_URL keeps browser requests same-origin (/api/...) with zero CORS issues
ENV VITE_API_URL=""
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NODE_ENV=production \
    ENVIRONMENT=production \
    PORT=8080

WORKDIR /app

# Create non-root runtime user
RUN groupadd --gid 1001 appgroup && useradd --uid 1001 --gid appgroup --shell /bin/bash --create-home appuser

# Install Python dependencies
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --upgrade pip && pip install -r backend/requirements.txt

# Copy standalone ML package (including trained artifacts), backend, sample data & built SPA
COPY ml/ ./ml/
COPY backend/ ./backend/
COPY sample_data/ ./sample_data/
COPY --from=frontend-builder /build/frontend/dist ./frontend/dist

# Ensure writable data directory for SQLite fallback when DATABASE_URL is unset
RUN mkdir -p /app/data && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
  CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8080'); urllib.request.urlopen(f'http://127.0.0.1:{port}/healthz', timeout=4)" || exit 1

CMD ["sh", "-c", "exec uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
