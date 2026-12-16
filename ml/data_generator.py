"""Deterministic synthetic dataset generator for CampusMind AI.

Generates realistic hourly electricity consumption (kWh) for 5 campus buildings
plus weather/occupancy context and clearly labelled anomaly scenarios, including
the canonical CS Block after-hours spike (240 kWh vs ~100 kWh expected).

NOTE: All generated readings are SYNTHETIC DEMO DATA, never live sensor feeds.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd

from .schemas import FIVE_CAMPUS_BUILDINGS, BuildingSpec, is_scheduled_open


def _hourly_load_shape(spec: BuildingSpec, hour: int, dow: int, rng: np.random.Generator) -> float:
    """Return normalized occupancy/load multiplier in [0, 1.15]."""
    is_weekend = dow >= 5
    if spec.building_type == "residential":
        # Hostels peak morning (7-9) and evening (19-23)
        if 7 <= hour <= 9:
            return 0.78 if not is_weekend else 0.72
        if 10 <= hour <= 16:
            return 0.28 if not is_weekend else 0.62
        if 18 <= hour <= 23:
            return 0.96
        return 0.14

    if spec.building_type == "library":
        if is_scheduled_open(spec, hour, dow):
            center = 15.0 if not is_weekend else 14.0
            bell = float(np.exp(-0.5 * ((hour - center) / 4.2) ** 2))
            return 0.35 + 0.62 * bell
        return 0.08

    if spec.building_type == "computing":
        if is_scheduled_open(spec, hour, dow):
            bell = float(np.exp(-0.5 * ((hour - 14.0) / 4.0) ** 2))
            return (0.45 + 0.55 * bell) * (0.72 if is_weekend else 1.0)
        # Keep baseline around 100 kWh at 21:00-22:00 for the canonical demo scenario
        return 0.08 if hour in (20, 21, 22) else 0.04

    # academic & laboratory
    if is_scheduled_open(spec, hour, dow):
        bell = float(np.exp(-0.5 * ((hour - 13.5) / 3.4) ** 2))
        return (0.42 + 0.60 * bell) * (0.55 if is_weekend else 1.0)
    return 0.05 + float(rng.uniform(0.0, 0.02))


def generate_campus_dataset(
    end_time: datetime | None = None,
    days: int = 90,
    seed: int = 42,
    inject_demo_anomalies: bool = True,
) -> pd.DataFrame:
    """Generate `days` of hourly readings ending at `end_time` (UTC, rounded to hour)."""
    if end_time is None:
        end_time = datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc)
    else:
        end_time = end_time.replace(minute=0, second=0, microsecond=0)
        if end_time.tzinfo is None:
            end_time = end_time.replace(tzinfo=timezone.utc)

    start_time = end_time - timedelta(days=days)
    rng = np.random.default_rng(seed)
    timestamps = [start_time + timedelta(hours=i) for i in range(days * 24 + 1)]

    # Smooth outdoor temperature curve (Bengaluru-like mild climate, 18-32 C)
    n_hours = len(timestamps)
    temps = np.zeros(n_hours)
    for i, ts in enumerate(timestamps):
        seasonal = 24.5 + 2.6 * np.sin(2 * np.pi * (ts.timetuple().tm_yday - 80) / 365.0)
        diurnal = 5.0 * np.sin(2 * np.pi * (ts.hour - 8) / 24.0)
        temps[i] = seasonal + diurnal + rng.normal(0.0, 0.8)

    rows: list[dict] = []
    for spec in FIVE_CAMPUS_BUILDINGS:
        prev_kwh = spec.base_kwh_idle + 10.0
        for i, ts in enumerate(timestamps):
            dow = ts.weekday()
            hour = ts.hour
            is_weekend = int(dow >= 5)
            open_flag = int(is_scheduled_open(spec, hour, dow))
            load_shape = _hourly_load_shape(spec, hour, dow, rng)
            temp_c = round(float(temps[i]), 2)
            # Mild cooling load above 23 C
            cooling_factor = max(0.0, temp_c - 23.0) * (1.8 + 1.4 * open_flag)

            expected = (
                spec.base_kwh_idle
                + (spec.base_kwh_active - spec.base_kwh_idle) * load_shape
                + cooling_factor
            )
            # Slight inertia for realism
            noise = float(rng.normal(0.0, max(3.0, expected * 0.032)))
            kwh = max(18.0, 0.86 * (expected + noise) + 0.14 * prev_kwh)
            occupancy = int(
                np.clip(
                    spec.capacity_people * (0.04 + 0.82 * load_shape + rng.normal(0, 0.03)),
                    5,
                    spec.capacity_people,
                )
            )
            prev_kwh = kwh

            rows.append(
                {
                    "building_id": spec.id,
                    "building_code": spec.code,
                    "building_name": spec.name,
                    "building_type": spec.building_type,
                    "timestamp": ts.isoformat().replace("+00:00", "Z"),
                    "consumption_kwh": round(float(kwh), 2),
                    "temperature_c": temp_c,
                    "occupancy_est": occupancy,
                    "is_scheduled_open": open_flag,
                    "is_weekend": is_weekend,
                    "is_synthetic": True,
                    "scenario_label": "normal",
                }
            )

    df = pd.DataFrame(rows)

    if inject_demo_anomalies:
        df = _inject_scenarios(df, end_time)

    return df


def _set_point(
    df: pd.DataFrame,
    building_id: int,
    target_ts: datetime,
    kwh: float,
    label: str,
) -> None:
    iso = target_ts.replace(minute=0, second=0, microsecond=0).isoformat().replace("+00:00", "Z")
    mask = (df["building_id"] == building_id) & (df["timestamp"] == iso)
    if mask.any():
        df.loc[mask, "consumption_kwh"] = round(float(kwh), 2)
        df.loc[mask, "scenario_label"] = label


def _inject_scenarios(df: pd.DataFrame, end_time: datetime) -> pd.DataFrame:
    """Inject realistic, labelled test scenarios for the demo and ML validation."""
    # Canonical Scenario 1: CS Block (id=2) at ~21:00 yesterday -> 240 kWh vs ~100 kWh expected
    yesterday_21 = (end_time - timedelta(days=1)).replace(hour=21, minute=0, second=0, microsecond=0)
    _set_point(df, 2, yesterday_21, 240.0, "after_hours_usage")
    _set_point(df, 2, yesterday_21 + timedelta(hours=1), 226.4, "after_hours_usage")
    _set_point(df, 2, yesterday_21 - timedelta(hours=1), 182.5, "after_hours_usage")

    # Scenario 2: Academic Block (id=1) Chiller 3 drift — elevated 4 days ago, resolved 2 days ago!
    four_days_ago_14 = (end_time - timedelta(days=4)).replace(hour=14, minute=0, second=0, microsecond=0)
    for h_off, val in [(0, 296.0), (1, 312.5), (2, 304.2)]:
        _set_point(df, 1, four_days_ago_14 + timedelta(hours=h_off), val, "hvac_drift_resolved")

    # Scenario 3: Engineering Lab (id=3) unexpected Sunday/weekend machine run
    days_since_sun = (end_time.weekday() + 1) % 7
    last_sunday = (end_time - timedelta(days=days_since_sun or 7)).replace(hour=15, minute=0, second=0, microsecond=0)
    _set_point(df, 3, last_sunday, 224.8, "weekend_equipment_run")
    _set_point(df, 3, last_sunday + timedelta(hours=1), 211.0, "weekend_equipment_run")

    # Scenario 4: Library (id=4) high foot-traffic / HVAC surge (current morning/afternoon)
    lib_ts = (end_time - timedelta(hours=3)).replace(minute=0, second=0, microsecond=0)
    _set_point(df, 4, lib_ts, 219.5, "occupancy_hvac_surge")

    # Scenario 5: Hostel (id=5) minor late-night peak (moderate anomaly)
    hostel_ts = (end_time - timedelta(days=2)).replace(hour=2, minute=0, second=0, microsecond=0)
    _set_point(df, 5, hostel_ts, 162.4, "overnight_spike")

    # Earlier subtle historical spike for training/evaluation robustness
    hist_cs = (end_time - timedelta(days=10)).replace(hour=22, minute=0, second=0, microsecond=0)
    _set_point(df, 2, hist_cs, 232.0, "after_hours_usage")

    # Historical Academic Block normal weekday peak check (should NOT be flagged when compared to daytime baseline)
    norm_peak = end_time - timedelta(days=2)
    while norm_peak.weekday() >= 5:
        norm_peak -= timedelta(days=1)
    norm_peak = norm_peak.replace(hour=13, minute=0, second=0, microsecond=0)
    _set_point(df, 1, norm_peak, 206.0, "normal_peak")

    return df


def build_sample_upload_csv(output_path: str, end_time: datetime | None = None) -> None:
    """Create a small, clean uploadable CSV containing the CS Block 240 kWh demo scenario."""
    if end_time is None:
        end_time = datetime(2026, 12, 16, 21, 0, tzinfo=timezone.utc)
    rows = []
    # 12 hours of CS Block readings leading into the 21:30 240 kWh spike
    hourly_vals = [
        (10, 184.2, 25.1, 610),
        (11, 198.6, 26.4, 720),
        (12, 207.4, 27.5, 760),
        (13, 214.1, 28.6, 790),
        (14, 218.8, 29.0, 810),
        (15, 205.3, 28.4, 740),
        (16, 191.0, 27.2, 650),
        (17, 174.5, 26.1, 520),
        (18, 152.3, 25.0, 390),
        (19, 134.8, 24.1, 240),
        (20, 192.0, 23.4, 95),
        (21, 240.0, 22.8, 42),  # Canonical demo spike: 240 kWh at 21:30 against ~100 kWh expected
    ]
    base_date = end_time.date()
    for hour, kwh, temp, occ in hourly_vals:
        minute = 30 if hour == 21 else 0
        ts = datetime(base_date.year, base_date.month, base_date.day, hour, minute, tzinfo=timezone.utc)
        rows.append(
            {
                "building_id": 2,
                "building_name": "CS Block",
                "timestamp": ts.isoformat().replace("+00:00", "Z"),
                "consumption_kwh": kwh,
                "temperature_c": temp,
                "occupancy_est": occ,
                "source": "synthetic_demo_csv",
            }
        )
    # Add 2 quick rows for Academic Block & Library to show multi-building upload
    rows.append(
        {
            "building_id": 1,
            "building_name": "Academic Block",
            "timestamp": datetime(base_date.year, base_date.month, base_date.day, 21, 0, tzinfo=timezone.utc)
            .isoformat()
            .replace("+00:00", "Z"),
            "consumption_kwh": 74.2,
            "temperature_c": 22.8,
            "occupancy_est": 20,
            "source": "synthetic_demo_csv",
        }
    )
    rows.append(
        {
            "building_id": 4,
            "building_name": "Library",
            "timestamp": datetime(base_date.year, base_date.month, base_date.day, 21, 0, tzinfo=timezone.utc)
            .isoformat()
            .replace("+00:00", "Z"),
            "consumption_kwh": 112.4,
            "temperature_c": 22.8,
            "occupancy_est": 340,
            "source": "synthetic_demo_csv",
        }
    )
    pd.DataFrame(rows).to_csv(output_path, index=False)


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Generate synthetic CampusMind dataset.")
    parser.add_argument("--out", default="ml/artifacts/synthetic_campus_90d.csv")
    parser.add_argument("--days", type=int, default=90)
    args = parser.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    dataset = generate_campus_dataset(days=args.days)
    dataset.to_csv(out_path, index=False)
    print(f"Generated {len(dataset)} rows -> {out_path}")
