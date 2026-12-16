"""Integration tests for CampusMind AI FastAPI backend."""

from __future__ import annotations

import os
from pathlib import Path

# Configure isolated SQLite test database BEFORE importing app
os.environ["DATABASE_URL"] = "sqlite:///./data/test_campusmind.db"
os.environ["SEED_ON_STARTUP"] = "true"
os.environ["SEED_DAYS"] = "10"
os.environ["LLM_DISABLED"] = "true"

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture(scope="module")
def client():
    test_db = Path("./data/test_campusmind.db")
    if test_db.exists():
        test_db.unlink()
    with TestClient(app) as c:
        yield c
    if test_db.exists():
        test_db.unlink()


def test_health_and_ops(client: TestClient):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    rh = client.get("/api/health")
    assert rh.status_code == 200
    body = rh.json()
    assert body["checks"]["database"]["ok"] is True
    assert body["checks"]["ml_model"]["ok"] is True
    assert body["checks"]["llm_provider"]["active_mode"] == "deterministic_fallback"

    ro = client.get("/api/ops")
    assert ro.status_code == 200
    assert ro.json()["counts"]["buildings"] == 5

    rb = client.post("/api/ops/benchmark")
    assert rb.status_code == 200
    assert rb.json()["total_readings_scanned"] > 0
    assert rb.json()["indexed_query_ms"] >= 0


def test_buildings_and_overview(client: TestClient):
    rb = client.get("/api/buildings")
    assert rb.status_code == 200
    items = rb.json()["items"]
    assert len(items) == 5
    names = {b["name"] for b in items}
    assert "CS Block" in names and "Academic Block" in names

    detail = client.get("/api/buildings/2")
    assert detail.status_code == 200
    assert detail.json()["building"]["name"] == "CS Block"

    ov = client.get("/api/campus/overview")
    assert ov.status_code == 200
    assert ov.json()["air_quality"]["is_simulated"] is True
    assert ov.json()["water_flow"]["is_simulated"] is True

    sus = client.get("/api/campus/sustainability")
    assert sus.status_code == 200
    assert sus.json()["co2_avoided_kg"] >= 0


def test_csv_upload_validation_and_retry(client: TestClient):
    # 1. Missing columns -> 422 rejected
    bad_cols = b"foo,bar\n1,2\n"
    r_bad = client.post("/api/energy/upload", files={"file": ("bad_cols.csv", bad_cols, "text/csv")})
    assert r_bad.status_code == 422

    # 2. Malformed rows -> recorded cleanly as failed/partial without crashing
    malformed = (
        "building_id,timestamp,consumption_kwh,temperature_c\n"
        "2,2026-12-16T21:30:00Z,-45.2,22.8\n"
        "99,not-a-date,180.0,23.1\n"
    ).encode("utf-8")
    r_mal = client.post("/api/energy/upload", files={"file": ("malformed.csv", malformed, "text/csv")})
    assert r_mal.status_code == 200
    assert r_mal.json()["status"] == "failed"
    assert r_mal.json()["rows_rejected"] == 2

    # 3. Clean retry -> inserted cleanly!
    clean = (
        "building_id,timestamp,consumption_kwh,temperature_c,source\n"
        "2,2026-12-16T21:30:00Z,240.0,22.8,synthetic_demo_csv\n"
        "1,2026-12-16T21:00:00Z,74.2,22.8,synthetic_demo_csv\n"
    ).encode("utf-8")
    r_ok = client.post("/api/energy/upload", files={"file": ("clean_retry.csv", clean, "text/csv")})
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "success"
    assert r_ok.json()["rows_inserted"] + r_ok.json()["rows_updated"] == 2


def test_full_operational_loop_anomaly_to_verified_ticket(client: TestClient):
    # 1. Simulate CS Block 240 kWh @ 21:30
    rs = client.post("/api/anomalies/simulate", json={"scenario": "cs_block_after_hours"})
    assert rs.status_code == 200
    anom = rs.json()
    assert anom["actual_kwh"] == 240.0
    assert anom["expected_kwh"] == 100.0
    assert anom["deviation_percentage"] == 140.0
    anom_id = anom["id"]

    # 2. Investigate with AI Agent (safe deterministic fallback)
    ri = client.post("/api/agents/investigate", json={"anomaly_id": anom_id, "force_fallback": True})
    assert ri.status_code == 200
    inv = ri.json()
    assert inv["engine_mode"] == "deterministic_fallback"
    assert len(inv["observed_facts"]) >= 4
    assert len(inv["possible_causes"]) >= 2
    assert len(inv["recommended_checks"]) >= 3
    assert "hypotheses" in inv["disclaimer"].lower()

    # 3. Create maintenance ticket
    rt = client.post(
        "/api/tickets",
        json={
            "building_id": 2,
            "anomaly_id": anom_id,
            "title": "Inspect CS Block after-hours HVAC & lab plug loads",
            "priority": "critical",
            "assigned_team": "Electrical & HVAC Ops",
        },
    )
    assert rt.status_code == 201
    ticket = rt.json()
    tid = ticket["id"]

    # 4. Duplicate ticket protection -> 409 Conflict
    r_dup = client.post(
        "/api/tickets",
        json={
            "building_id": 2,
            "anomaly_id": anom_id,
            "title": "Duplicate ticket attempt",
            "priority": "high",
        },
    )
    assert r_dup.status_code == 409

    # 5. Transition to resolved + verified
    rp = client.patch(
        f"/api/tickets/{tid}",
        json={"status": "verified", "resolution_notes": "Reset AHU setback schedule; verified return to baseline."},
    )
    assert rp.status_code == 200
    assert rp.json()["status"] == "verified"

    # 6. Fetch baseline verification chart payload
    rv = client.get(f"/api/tickets/{tid}/verification")
    assert rv.status_code == 200
    assert rv.json()["ticket_code"] == ticket["ticket_code"]


def test_predictions_and_metrics(client: TestClient):
    rp = client.post("/api/predictions/run", json={"building_id": 2, "horizon_hours": 24})
    assert rp.status_code == 200
    assert rp.json()["predictions_generated"] == 24

    rm = client.get("/api/predictions/metrics")
    assert rm.status_code == 200
    assert rm.json()["overall"]["r2"] > 0.9
    assert len(rm.json()["per_building"]) == 5
