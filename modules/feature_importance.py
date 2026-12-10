
"""AEROPULSE AI — Phase 4F Feature Importance Analysis.
"""

import numpy as np
import pandas as pd

from sklearn.inspection import permutation_importance


def calculate_feature_importance(
    models,
    X_test,
    y_test,
    n_repeats=10,
):
    """Calculate permutation importance for fitted models."""

    if not models:
        return pd.DataFrame()

    if X_test is None or X_test.empty:
        return pd.DataFrame()

    y_test = np.asarray(y_test, dtype=float)

    if len(y_test) != len(X_test) or len(y_test) < 2:
        return pd.DataFrame()

    valid = (
        np.isfinite(y_test)
        & np.isfinite(X_test.to_numpy(dtype=float)).all(axis=1)
    )

    X_valid = X_test.loc[valid]
    y_valid = y_test[valid]

    if len(X_valid) < 2:
        return pd.DataFrame()

    rows = []

    for model_name, model in models.items():

        result = permutation_importance(
            model,
            X_valid,
            y_valid,
            scoring="neg_mean_squared_error",
            n_repeats=n_repeats,
            random_state=42,
            n_jobs=1,
        )

        for index, feature in enumerate(X_valid.columns):

            rows.append({
                "Model": model_name,
                "Feature": feature,
                "Importance": float(
                    result.importances_mean[index]
                ),
                "Std": float(
                    result.importances_std[index]
                ),
            })

    if not rows:
        return pd.DataFrame()

    importance_df = pd.DataFrame(rows)

    importance_df["Rank"] = (
        importance_df.groupby("Model")["Importance"]
        .rank(method="min", ascending=False)
        .astype(int)
    )

    return importance_df.sort_values(
        ["Model", "Rank"]
    ).reset_index(drop=True)


def calculate_linear_coefficients(model, features):
    """Extract signed coefficients from Linear Regression."""

    if not hasattr(model, "coef_"):
        return pd.DataFrame()

    coefficients = np.asarray(model.coef_).flatten()

    if len(coefficients) != len(features):
        return pd.DataFrame()

    result = pd.DataFrame({
        "Feature": list(features),
        "Coefficient": coefficients,
    })

    result["Absolute Coefficient"] = (
        result["Coefficient"].abs()
    )

    result["Direction"] = np.where(
        result["Coefficient"] >= 0,
        "Positive",
        "Negative",
    )

    result = result.sort_values(
        "Absolute Coefficient",
        ascending=False,
    )

    return result.reset_index(drop=True)


def summarize_feature_importance(importance_df):
    """Calculate average importance across evaluated models."""

    if importance_df is None or importance_df.empty:
        return pd.DataFrame()

    summary = (
        importance_df.groupby("Feature", as_index=False)
        .agg(
            Average_Importance=("Importance", "mean"),
            Average_Std=("Std", "mean"),
        )
    )

    return summary.sort_values(
        "Average_Importance",
        ascending=False,
    ).reset_index(drop=True)
