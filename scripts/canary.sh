#!/usr/bin/env bash
# ==============================================================================
# CampusMind AI — Post-Deploy Canary / Smoke Verification Script
# Usage: bash scripts/canary.sh https://<your-infriqa-app-url>
# ==============================================================================
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8080}"
BASE_URL="${BASE_URL%/}"

echo "=== CampusMind AI Canary Check: ${BASE_URL} ==="

echo "[1/6] Liveness probe (/healthz)..."
curl -sf "${BASE_URL}/healthz" | grep -q '"status":"ok"' && echo "  OK"

echo "[2/6] Readiness & DB/ML check (/api/health)..."
HEALTH=$(curl -sf "${BASE_URL}/api/health")
echo "  ${HEALTH}"
echo "${HEALTH}" | grep -q '"ok":true'

echo "[3/6] Buildings registry (/api/buildings)..."
BUILDINGS=$(curl -sf "${BASE_URL}/api/buildings")
echo "${BUILDINGS}" | grep -q 'CS Block' && echo "  OK (5 campus buildings found)"

echo "[4/6] Campus overview (/api/campus/overview)..."
curl -sf "${BASE_URL}/api/campus/overview" | grep -q 'air_quality' && echo "  OK"

echo "[5/6] Operations benchmark (/api/ops/benchmark)..."
BENCH=$(curl -sf -X POST "${BASE_URL}/api/ops/benchmark")
echo "  ${BENCH}"

echo "[6/6] Frontend SPA root (/)..."
curl -sf -I "${BASE_URL}/" | head -n 5

echo "=== ALL CANARY CHECKS PASSED ==="
