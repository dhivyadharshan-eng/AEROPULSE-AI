"""Station-level statistical hotspot ranking."""
import pandas as pd
def rank_hotspots(df, threshold=60):
    if df.empty or "pm25" not in df: return pd.DataFrame()
    d=df.dropna(subset=["station","pm25"]).copy()
    if d.empty: return pd.DataFrame()
    result=d.groupby("station").agg(observations=("pm25","size"),mean_pm25=("pm25","mean"),median_pm25=("pm25","median"),max_pm25=("pm25","max"),high_observations=("pm25",lambda s:int((s>=threshold).sum())),high_frequency=("pm25",lambda s:float((s>=threshold).mean()))).reset_index()
    for c in ["latitude","longitude"]:
        if c in d: result=result.merge(d.groupby("station")[c].mean().reset_index(),on="station",how="left")
    return result.sort_values(["high_frequency","mean_pm25"],ascending=False).reset_index(drop=True)
