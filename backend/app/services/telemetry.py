"""Simulated auxiliary campus telemetry (Air Quality, Water Flow, Sustainability).

Clearly labelled as SIMULATED DEMO TELEMETRY — never claimed as live sensor feeds.
Matches the reference Digital Twin dashboard cards (Air Quality, Water Flow, Energy Saved).
"""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any


def get_simulated_air_quality() -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    wave = math.sin(now.hour / 24.0 * 2 * math.pi)
    aqi = int(round(42 + 4 * wave))
    co2 = int(round(450 + 28 * wave))
    pm25 = round(12.0 + 1.8 * wave, 1)
    return {
        "aqi": aqi,
        "rating": "Good" if aqi <= 50 else "Moderate",
        "co2_ppm": co2,
        "pm25_ug_m3": pm25,
        "humidity_pct": 54,
        "is_simulated": True,
        "label": "Simulated Campus Telemetry",
        "by_building": [
            {"building_id": 1, "building_name": "Academic Block", "aqi": aqi - 2, "co2_ppm": co2 + 12, "pm25_ug_m3": round(pm25 - 0.6, 1), "comfort_status": "Optimal"},
            {"building_id": 2, "building_name": "CS Block", "aqi": aqi + 3, "co2_ppm": co2 + 38, "pm25_ug_m3": round(pm25 + 0.9, 1), "comfort_status": "Good"},
            {"building_id": 3, "building_name": "Engineering Lab", "aqi": aqi + 7, "co2_ppm": co2 + 52, "pm25_ug_m3": round(pm25 + 2.4, 1), "comfort_status": "Monitored"},
            {"building_id": 4, "building_name": "Library", "aqi": aqi + 5, "co2_ppm": co2 + 86, "pm25_ug_m3": round(pm25 + 1.2, 1), "comfort_status": "High Occupancy"},
            {"building_id": 5, "building_name": "Hostel", "aqi": aqi - 1, "co2_ppm": co2 + 22, "pm25_ug_m3": round(pm25 - 0.3, 1), "comfort_status": "Optimal"},
        ],
    }


def get_simulated_water_flow() -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    wave = math.cos(now.hour / 24.0 * 2 * math.pi)
    main_lps = round(150.0 + 8.5 * wave, 1)
    greywater_lps = round(45.0 + 2.4 * wave, 1)
    cooling_loop_lps = round(62.0 + 4.1 * wave, 1)
    recycling_pct = round((greywater_lps / max(main_lps, 1.0)) * 100.0, 1)
    return {
        "main_lps": main_lps,
        "greywater_lps": greywater_lps,
        "cooling_loop_lps": cooling_loop_lps,
        "recycling_ratio_pct": recycling_pct,
        "pressure_bar": 3.4,
        "leak_alerts": 0,
        "is_simulated": True,
        "label": "Simulated Campus Telemetry",
    }


def get_chiller_status() -> list[dict[str, Any]]:
    return [
        {"id": "CH-1", "name": "Chiller 1 · Workshop Wing", "building": "Engineering Lab", "cop": 4.4, "load_pct": 64, "status": "operational", "note": "Normal operating envelope"},
        {"id": "CH-2", "name": "Chiller 2 · Server & Lab Loop", "building": "CS Block", "cop": 4.1, "load_pct": 89, "status": "warning", "note": "Elevated after-hours draw detected — review ticket"},
        {"id": "CH-3", "name": "Chiller 3 · Central Plant", "building": "Academic Block", "cop": 3.6, "load_pct": 72, "status": "maintenance_due", "note": "Maintenance Due — coil calibration & filter inspection"},
        {"id": "CH-4", "name": "Chiller 4 · Zone B Reading Hall", "building": "Library", "cop": 4.2, "load_pct": 84, "status": "warning", "note": "High foot traffic load in Library Zone B"},
    ]
