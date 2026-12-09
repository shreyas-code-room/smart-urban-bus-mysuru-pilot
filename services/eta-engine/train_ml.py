"""
Offline ETA ML Training & Evaluation Pipeline (`services/eta-engine/train_ml.py`).
Compares Baseline Linear Regression, Random Forest Regression, and XGBoost Regression
using a strict time-based train/test split (no trip leakage) on synthetic Mysuru pilot trip logs.
Saves transparent MAE, MedAE, and RMSE metrics to data/processed/ml_evaluation_report.json.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, median_absolute_error, root_mean_squared_error
from xgboost import XGBRegressor

ROOT_DIR = Path(__file__).resolve().parents[2]
REPORT_PATH = ROOT_DIR / "data" / "processed" / "ml_evaluation_report.json"


def generate_synthetic_trip_dataset(n_trips: int = 120, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for trip_idx in range(n_trips):
        day = trip_idx % 7
        hour = int(rng.choice([8, 9, 10, 12, 14, 17, 18, 19, 21]))
        peak = 1 if hour in (8, 9, 10, 17, 18, 19) else 0
        traffic_state = int(rng.choice([0, 1, 2], p=[0.55, 0.30, 0.15] if peak else [0.80, 0.15, 0.05]))
        route_idx = trip_idx % 3

        for seg_idx in range(1, 5):
            dist_m = float(rng.uniform(700.0, 2600.0))
            base_speed = 26.0 - 4.0 * traffic_state - 2.5 * peak + rng.normal(0, 1.8)
            speed_kmh = float(np.clip(base_speed, 5.5, 36.0))
            dwell_s = float(rng.choice([15, 20, 25, 30]))
            hist_seg_time = dist_m / (24.0 / 3.6)

            # True observed travel time in seconds with realistic non-linear congestion tail
            congestion_factor = 1.0 + 0.35 * traffic_state + 0.18 * peak * (traffic_state > 0)
            actual_eta_s = (dist_m / (speed_kmh / 3.6)) * congestion_factor + dwell_s + rng.normal(0, 12.0)
            rows.append(
                {
                    "trip_id": trip_idx,
                    "route_idx": route_idx,
                    "segment_idx": seg_idx,
                    "distance_to_stop_m": round(dist_m, 1),
                    "current_speed_kmh": round(speed_kmh, 2),
                    "hour_of_day": hour,
                    "day_of_week": day,
                    "hist_segment_time_s": round(hist_seg_time, 1),
                    "traffic_state": traffic_state,
                    "dwell_time_s": dwell_s,
                    "actual_eta_s": max(20.0, round(float(actual_eta_s), 1)),
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    df = generate_synthetic_trip_dataset(n_trips=120)
    features = [
        "route_idx",
        "segment_idx",
        "distance_to_stop_m",
        "current_speed_kmh",
        "hour_of_day",
        "day_of_week",
        "hist_segment_time_s",
        "traffic_state",
        "dwell_time_s",
    ]
    # Strict trip-ordered time split (first 80% trips train, last 20% trips test -> zero trip leakage)
    split_trip = int(df["trip_id"].max() * 0.8)
    train_df = df[df["trip_id"] <= split_trip]
    test_df = df[df["trip_id"] > split_trip]

    X_train, y_train = train_df[features], train_df["actual_eta_s"]
    X_test, y_test = test_df[features], test_df["actual_eta_s"]

    candidates = [
        ("Linear Regression (Baseline)", LinearRegression()),
        ("Random Forest Regressor", RandomForestRegressor(n_estimators=120, max_depth=8, random_state=42)),
        ("XGBoost Regressor", XGBRegressor(n_estimators=120, max_depth=5, learning_rate=0.08, random_state=42)),
    ]

    results = []
    for name, model in candidates:
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        mae = round(float(mean_absolute_error(y_test, preds)), 2)
        medae = round(float(median_absolute_error(y_test, preds)), 2)
        rmse = round(float(root_mean_squared_error(y_test, preds)), 2)
        results.append({"model_name": name, "mae_seconds": mae, "medae_seconds": medae, "rmse_seconds": rmse})

    best = min(results, key=lambda x: x["mae_seconds"])
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_source": "SYNTHETIC_MYSURU_PILOT_TRIPS",
        "evaluation_period": "120 Synthetic Mysuru Corridor Trips (80/20 Time-Ordered Split)",
        "trips_evaluated": int(test_df["trip_id"].nunique()),
        "samples_evaluated": int(len(test_df)),
        "features": features,
        "best_model_name": best["model_name"],
        "best_mae_seconds": best["mae_seconds"],
        "best_medae_seconds": best["medae_seconds"],
        "best_rmse_seconds": best["rmse_seconds"],
        "models": results,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"ML benchmark report written to {REPORT_PATH}: best={best['model_name']} MAE={best['mae_seconds']}s")


if __name__ == "__main__":
    main()
