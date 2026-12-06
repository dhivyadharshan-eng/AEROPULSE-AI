import pandas as pd
def daily_trend(df, pollutant="pm25"):
    if df.empty or pollutant not in df: return pd.DataFrame()
    d=df.dropna(subset=["timestamp",pollutant]).set_index("timestamp")
    return d[pollutant].resample("D").mean().dropna().to_frame(name=pollutant)
