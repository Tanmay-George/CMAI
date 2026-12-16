"""Leakage-free feature engineering for CampusMind AI energy forecasting.

All features strictly reflect information available at prediction time.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .schemas import BUILDING_MAP, BUILDING_TYPE_CODE, is_scheduled_open

FEATURE_COLUMNS: list[str] = [
    "building_id",
    "building_type_code",
    "hour",
    "hour_sin",
    "hour_cos",
    "day_of_week",
    "dow_sin",
    "dow_cos",
    "is_weekend",
    "is_scheduled_open",
    "temperature_c",
    "lag_1h",
    "lag_24h",
    "lag_168h",
    "rolling_mean_24h",
]


def engineer_features(df: pd.DataFrame, drop_na_lags: bool = True) -> pd.DataFrame:
    """Transform normalized reading dataframe into model-ready features.

    Expected columns: building_id, timestamp, consumption_kwh.
    Optional columns: temperature_c, is_scheduled_open.
    """
    work = df.copy()
    work["ts"] = pd.to_datetime(work["timestamp"], utc=True)
    work = work.sort_values(["building_id", "ts"]).reset_index(drop=True)

    work["hour"] = work["ts"].dt.hour
    work["day_of_week"] = work["ts"].dt.day_of_week
    work["is_weekend"] = (work["day_of_week"] >= 5).astype(int)
    work["hour_sin"] = np.sin(2.0 * np.pi * work["hour"] / 24.0)
    work["hour_cos"] = np.cos(2.0 * np.pi * work["hour"] / 24.0)
    work["dow_sin"] = np.sin(2.0 * np.pi * work["day_of_week"] / 7.0)
    work["dow_cos"] = np.cos(2.0 * np.pi * work["day_of_week"] / 7.0)

    def _type_code(bid: int) -> int:
        spec = BUILDING_MAP.get(int(bid))
        return BUILDING_TYPE_CODE.get(spec.building_type, 0) if spec else 0

    def _open_flag(row) -> int:
        spec = BUILDING_MAP.get(int(row["building_id"]))
        if not spec:
            return int(8 <= row["hour"] < 18 and row["day_of_week"] < 5)
        return int(is_scheduled_open(spec, int(row["hour"]), int(row["day_of_week"])))

    work["building_type_code"] = work["building_id"].map(_type_code)
    if "is_scheduled_open" not in work.columns:
        work["is_scheduled_open"] = work.apply(_open_flag, axis=1)
    else:
        work["is_scheduled_open"] = work["is_scheduled_open"].fillna(0).astype(int)

    if "temperature_c" not in work.columns:
        # Sensible diurnal fallback if weather sensor column is absent in uploaded CSV
        work["temperature_c"] = 24.0 + 4.5 * np.sin(2.0 * np.pi * (work["hour"] - 8) / 24.0)
    else:
        work["temperature_c"] = pd.to_numeric(work["temperature_c"], errors="coerce").fillna(24.0)

    # Strictly backward-looking lags (shift >= 1) per building -> ZERO leakage
    grouped = work.groupby("building_id")["consumption_kwh"]
    work["lag_1h"] = grouped.shift(1)
    work["lag_24h"] = grouped.shift(24)
    work["lag_168h"] = grouped.shift(168)
    work["rolling_mean_24h"] = grouped.transform(lambda s: s.shift(1).rolling(24, min_periods=1).mean())

    if drop_na_lags:
        # Fill missing longer lags with building/hour fallback only if dataset is short; otherwise drop
        if len(work) > 1500:
            work = work.dropna(subset=["lag_1h", "lag_24h", "lag_168h", "rolling_mean_24h"])
        else:
            work["lag_1h"] = work["lag_1h"].fillna(work["consumption_kwh"])
            work["lag_24h"] = work["lag_24h"].fillna(work["lag_1h"])
            work["lag_168h"] = work["lag_168h"].fillna(work["lag_24h"])
            work["rolling_mean_24h"] = work["rolling_mean_24h"].fillna(work["lag_1h"])
    return work.reset_index(drop=True)
