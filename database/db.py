"""SQLite repository keeping historical and simulated records separate."""
import pandas as pd
import sqlite3
from config import DB_PATH, ROOT

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con=sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with connect() as con:
        con.executescript((ROOT/"database"/"schema.sql").read_text(encoding="utf-8"))

def _save(frame, table, cols):
    if frame.empty: return 0
    records=[]
    for row in frame[cols].itertuples(index=False,name=None):
        records.append(tuple(None if pd.isna(v) else (v.isoformat() if hasattr(v,"isoformat") else v.item() if hasattr(v,"item") else v) for v in row))
    sql=f"INSERT OR IGNORE INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})"
    with connect() as con:
        before=con.total_changes
        con.executemany(sql,records)
        return con.total_changes-before

def save_historical(df):
    stations=df[["station","latitude","longitude","source"]].drop_duplicates("station")
    with connect() as con:
        for r in stations.itertuples(index=False):
            con.execute("INSERT INTO monitoring_stations(station_id,station_name,latitude,longitude,data_source) VALUES(?,?,?,?,?) ON CONFLICT(station_id) DO UPDATE SET latitude=COALESCE(excluded.latitude,latitude),longitude=COALESCE(excluded.longitude,longitude)",(str(r.station),str(r.station),r.latitude,r.longitude,str(r.source)))
    data=df.copy(); data["station_id"]=data.station.astype(str)
    return _save(data,"historical_readings",["station_id","timestamp","pm25","pm10","temperature","humidity","source","latitude","longitude"])

def save_simulated(df):
    d=df.copy(); d["station_id"]=d.station.astype(str)
    return _save(d,"simulated_readings",["station_id","timestamp","pm25","pm10","temperature","humidity","device_status","latitude","longitude"])

def load_historical():
    with connect() as con:
        d=pd.read_sql_query("SELECT station_id,timestamp,pm25,pm10,temperature,humidity,source,latitude,longitude FROM historical_readings ORDER BY timestamp",con)
    if not d.empty:
        d["station"]=d.pop("station_id"); d["timestamp"]=pd.to_datetime(d.timestamp,utc=True,errors="coerce")
    return d

def load_simulated():
    with connect() as con:
        d=pd.read_sql_query("SELECT station_id,timestamp,pm25,pm10,temperature,humidity,device_status,latitude,longitude FROM simulated_readings ORDER BY timestamp",con)
    if not d.empty:
        d["station"]=d.pop("station_id"); d["timestamp"]=pd.to_datetime(d.timestamp,utc=True,errors="coerce"); d["source"]="SIMULATED IoT"
    return d
