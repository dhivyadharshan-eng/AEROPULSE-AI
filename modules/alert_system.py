import pandas as pd
def make_alerts(df,threshold=60,source="Historical observation"):
    cols=["station","source","value","threshold","severity","timestamp","message"]
    if df.empty or "pm25" not in df: return pd.DataFrame(columns=cols)
    d=df.dropna(subset=["pm25"]); d=d.loc[d.pm25>=threshold].copy()
    if d.empty: return pd.DataFrame(columns=cols)
    d["source"]=source; d["value"]=d.pm25; d["threshold"]=threshold; d["severity"]="High"
    d["message"]=d.pm25.map(lambda v:f"PM2.5 {v:.1f} µg/m³ meets/exceeds configured threshold {threshold:.1f} µg/m³")
    return d[cols].sort_values("timestamp",ascending=False)
