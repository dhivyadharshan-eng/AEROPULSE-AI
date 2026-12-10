
"""AEROPULSE AI — Phase 4E Model Evaluation."""

import numpy as np
import pandas as pd


def compare_models(results):
    """Compare existing forecasting model results."""

    if not results:
        return pd.DataFrame()

    rows = []

    for name, result in results.items():

        rows.append({
            "Model": name,
            "MAE": round(float(result["mae"]), 3),
            "RMSE": round(float(result["rmse"]), 3),
            "R2": round(float(result["r2"]), 3),
        })

    return pd.DataFrame(rows).sort_values(
        "RMSE",
        ascending=True,
    ).reset_index(drop=True)


def calculate_metrics(actual, predicted):
    """Calculate forecasting evaluation metrics."""

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    if len(actual) != len(predicted):
        raise ValueError("Actual and predicted lengths differ.")

    if len(actual) < 2:
        raise ValueError("At least two observations are required.")

    valid = np.isfinite(actual) & np.isfinite(predicted)

    actual = actual[valid]
    predicted = predicted[valid]

    if len(actual) < 2:
        raise ValueError("Insufficient valid observations.")

    errors = actual - predicted

    mse = np.mean(errors ** 2)

    return {
        "mae": float(np.mean(np.abs(errors))),
        "mse": float(mse),
        "rmse": float(np.sqrt(mse)),
        "r2": (
            float(1 - np.sum(errors ** 2) /
                  np.sum((actual - actual.mean()) ** 2))
            if np.sum((actual - actual.mean()) ** 2) > 0
            else np.nan
        ),
    }


def build_prediction_comparison(actual, predicted, timestamps=None):
    """Create actual-versus-predicted comparison data."""

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    if len(actual) != len(predicted):
        raise ValueError("Actual and predicted lengths differ.")

    if timestamps is not None and len(timestamps) != len(actual):
        raise ValueError("Timestamp length does not match predictions.")

    result = pd.DataFrame({
        "Actual": actual,
        "Predicted": predicted,
    })

    if timestamps is not None:
        result.insert(0, "Timestamp", timestamps)

    result["Error"] = result["Actual"] - result["Predicted"]
    result["Absolute Error"] = result["Error"].abs()

    return result.replace([np.inf, -np.inf], np.nan).dropna(
        subset=["Actual", "Predicted"]
    )


def get_best_model(comparison):
    """Return the lowest-RMSE successful model."""

    if comparison is None or comparison.empty:
        return None

    valid = comparison.dropna(subset=["RMSE"])

    if valid.empty:
        return None

    return valid.iloc[0]["Model"]
