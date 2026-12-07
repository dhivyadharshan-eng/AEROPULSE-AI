
import pandas as pd


def compare_models(results):

    if not results:
        return pd.DataFrame()

    rows = []

    for name, result in results.items():

        rows.append({

            "Model": name,

            "MAE": round(result["mae"], 3),

            "RMSE": round(result["rmse"], 3),

            "R2": round(result["r2"], 3)

        })

    return pd.DataFrame(rows).sort_values(
        "RMSE"
    )
