"""Flexible CSV mapping, validation and conservative cleaning."""
import pandas as pd
REQUIRED={"timestamp","station","pm25"}
OPTIONAL={"pm10","latitude","longitude","temperature","humidity"}

def normalize_csv(raw, mapping):
    missing=REQUIRED-{k for k,v in mapping.items() if v and v!="(not available)"}
    if missing: raise ValueError("Map required columns: "+", ".join(sorted(missing)))
    out=pd.DataFrame(index=raw.index)
    for key,col in mapping.items():
        if key in REQUIRED|OPTIONAL and col and col!="(not available)": out[key]=raw[col]
        elif key in OPTIONAL: out[key]=pd.NA
    for key in OPTIONAL:
        if key not in out: out[key]=pd.NA
    out["timestamp"]=pd.to_datetime(out.timestamp,errors="coerce",utc=True)
    out["station"]=out.station.astype("string").str.strip()
    for c in ["pm25","pm10","latitude","longitude","temperature","humidity"]:
        out[c]=pd.to_numeric(out[c],errors="coerce")
    for c in ["pm25","pm10"]: out.loc[out[c]<0,c]=pd.NA
    out.loc[~out.latitude.between(-90,90),"latitude"]=pd.NA
    out.loc[~out.longitude.between(-180,180),"longitude"]=pd.NA
    out["source"]="user-uploaded historical CSV"
    before=len(out); duplicate_count=int(out.duplicated(["station","timestamp","pm25"]).sum())
    out=out.dropna(subset=["timestamp","station","pm25"]).drop_duplicates(["station","timestamp","pm25"])
    issues={"rows_received":before,"invalid_required_rows_removed":before-len(out)-duplicate_count,"duplicates_removed":duplicate_count,"missing_by_field":raw.isna().sum().to_dict()}
    return out.reset_index(drop=True),issues
