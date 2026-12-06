"""SQLite repository keeping historical and simulated records separate."""
import pandas as pd
import sqlite3
import uuid
from datetime import datetime, timezone
from config import DB_PATH, ROOT

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con=sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with connect() as con:
        con.executescript((ROOT/"database"/"schema.sql").read_text(encoding="utf-8"))
        columns={row[1] for row in con.execute("PRAGMA table_info(historical_readings)")}
        if "upload_id" not in columns:
            con.execute("ALTER TABLE historical_readings ADD COLUMN upload_id TEXT")
        # Older releases stored every CSV row under this explicit source label but
        # did not retain filenames. Keep those rows removable as one named batch.
        legacy=con.execute("SELECT COUNT(*) FROM historical_readings WHERE source='user-uploaded historical CSV' AND upload_id IS NULL").fetchone()[0]
        if legacy:
            upload_id="legacy-uploads"
            con.execute("INSERT OR IGNORE INTO upload_batches(upload_id,filename,imported_at,record_count) VALUES(?,?,?,?)",(upload_id,"Previously uploaded data (original filenames unavailable)",datetime.now(timezone.utc).isoformat(),legacy))
            con.execute("UPDATE historical_readings SET upload_id=? WHERE source='user-uploaded historical CSV' AND upload_id IS NULL",(upload_id,))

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

def save_uploaded_historical(df, filename):
    """Save one CSV batch and link only rows newly inserted by that batch."""
    if df.empty: return {"upload_id":None,"records":0}
    upload_id=uuid.uuid4().hex
    stations=df[["station","latitude","longitude","source"]].drop_duplicates("station")
    with connect() as con:
        con.execute("INSERT INTO upload_batches(upload_id,filename,imported_at,record_count) VALUES(?,?,?,0)",(upload_id,str(filename),datetime.now(timezone.utc).isoformat()))
        for r in stations.itertuples(index=False):
            con.execute("INSERT INTO monitoring_stations(station_id,station_name,latitude,longitude,data_source) VALUES(?,?,?,?,?) ON CONFLICT(station_id) DO UPDATE SET latitude=COALESCE(excluded.latitude,latitude),longitude=COALESCE(excluded.longitude,longitude)",(str(r.station),str(r.station),r.latitude,r.longitude,str(r.source)))
        data=df.copy(); data["station_id"]=data.station.astype(str)
        cols=["station_id","timestamp","pm25","pm10","temperature","humidity","source","latitude","longitude","upload_id"]
        records=[]
        for row in data[cols[:-1]].itertuples(index=False,name=None):
            records.append(tuple(None if pd.isna(v) else (v.isoformat() if hasattr(v,"isoformat") else v.item() if hasattr(v,"item") else v) for v in row)+(upload_id,))
        con.executemany(f"INSERT OR IGNORE INTO historical_readings ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",records)
        inserted=con.execute("SELECT COUNT(*) FROM historical_readings WHERE upload_id=?",(upload_id,)).fetchone()[0]
        con.execute("UPDATE upload_batches SET record_count=? WHERE upload_id=?",(inserted,upload_id))
    return {"upload_id":upload_id,"records":inserted}

def list_upload_batches():
    with connect() as con:
        return pd.read_sql_query("SELECT upload_id,filename,imported_at,record_count FROM upload_batches ORDER BY imported_at DESC",con)

def remove_upload_batch(upload_id):
    """Delete only one tracked upload and its linked historical rows."""
    with connect() as con:
        batch=con.execute("SELECT COUNT(*) FROM upload_batches WHERE upload_id=?",(upload_id,)).fetchone()[0]
        if not batch: return {"files":0,"records":0}
        records=con.execute("SELECT COUNT(*) FROM historical_readings WHERE upload_id=?",(upload_id,)).fetchone()[0]
        con.execute("DELETE FROM historical_readings WHERE upload_id=?",(upload_id,))
        con.execute("DELETE FROM upload_batches WHERE upload_id=?",(upload_id,))
    return {"files":1,"records":records}

def remove_all_upload_batches():
    """Delete user-uploaded files and only the records linked to those batches."""
    with connect() as con:
        files=con.execute("SELECT COUNT(*) FROM upload_batches").fetchone()[0]
        records=con.execute("SELECT COUNT(*) FROM historical_readings WHERE upload_id IS NOT NULL").fetchone()[0]
        con.execute("DELETE FROM historical_readings WHERE upload_id IS NOT NULL")
        con.execute("DELETE FROM upload_batches")
    return {"files":files,"records":records}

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

def save_openaq_observations(df):
    """Save actual OpenAQ readings without touching CSV or simulated data."""
    if df is None or df.empty:
        return 0

    required = {
        "location_id", "sensor_id", "station", "pollutant",
        "timestamp", "value", "source", "fetched_at"
    }

    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing OpenAQ columns: {sorted(missing)}")

    columns = [
        "location_id", "sensor_id", "station", "city", "pollutant",
        "timestamp", "value", "unit", "latitude", "longitude",
        "source", "fetched_at",
    ]

    data = df.copy()

    for column in columns:
        if column not in data.columns:
            data[column] = None

    records = []
    for row in data[columns].itertuples(index=False, name=None):
        clean = []
        for value in row:
            if pd.isna(value):
                clean.append(None)
            elif hasattr(value, "item"):
                clean.append(value.item())
            else:
                clean.append(value)
        records.append(tuple(clean))

    sql = f"""
        INSERT OR IGNORE INTO openaq_readings
        ({",".join(columns)})
        VALUES ({",".join("?" for _ in columns)})
    """

    with connect() as con:
        before = con.total_changes
        con.executemany(sql, records)
        return con.total_changes - before


def load_openaq_observations():
    """Load only real OpenAQ observations."""
    with connect() as con:
        df = pd.read_sql_query(
            """
            SELECT location_id, sensor_id, station, city, pollutant,
                   timestamp, value, unit, latitude, longitude,
                   source, fetched_at
            FROM openaq_readings
            ORDER BY timestamp DESC
            """,
            con,
        )

    if not df.empty:
        df["timestamp"] = pd.to_datetime(
            df["timestamp"], utc=True, errors="coerce"
        )
        df["fetched_at"] = pd.to_datetime(
            df["fetched_at"], utc=True, errors="coerce"
        )

    return df
