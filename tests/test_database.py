import pandas as pd
def test_database_roundtrip(tmp_path,monkeypatch):
    import database.db as db
    monkeypatch.setattr(db,"DB_PATH",tmp_path/"test.sqlite3")
    db.init_db()
    frame=pd.DataFrame([{"station":"T1","timestamp":pd.Timestamp("2024-01-01",tz="UTC"),"pm25":10.0,"pm10":20.0,"temperature":None,"humidity":None,"source":"test","latitude":None,"longitude":None}])
    assert db.save_historical(frame)==1
    assert len(db.load_historical())==1

def test_uploaded_file_removal_is_scoped_and_preserves_other_sources(tmp_path,monkeypatch):
    import database.db as db
    monkeypatch.setattr(db,"DB_PATH",tmp_path/"uploads.sqlite3")
    db.init_db()
    uploaded=pd.DataFrame([
        {"station":"U1","timestamp":pd.Timestamp("2024-01-01",tz="UTC"),"pm25":11.0,"pm10":20.0,"temperature":None,"humidity":None,"source":"user-uploaded historical CSV","latitude":None,"longitude":None},
        {"station":"U2","timestamp":pd.Timestamp("2024-01-02",tz="UTC"),"pm25":12.0,"pm10":21.0,"temperature":None,"humidity":None,"source":"user-uploaded historical CSV","latitude":None,"longitude":None},
    ])
    first=db.save_uploaded_historical(uploaded,"first.csv")
    second=db.save_uploaded_historical(uploaded.assign(station=["U3","U4"]),"second.csv")
    built_in=uploaded.assign(station=["B1","B2"],source="built-in historical")
    assert db.save_historical(built_in)==2
    assert db.remove_upload_batch(first["upload_id"])=={"files":1,"records":2}
    remaining=db.load_historical()
    assert set(remaining.station)=={"U3","U4","B1","B2"}
    assert db.remove_all_upload_batches()=={"files":1,"records":2}
    remaining=db.load_historical()
    assert set(remaining.station)=={"B1","B2"}
    assert db.list_upload_batches().empty

def test_init_migrates_previously_uploaded_rows(tmp_path,monkeypatch):
    import sqlite3
    import database.db as db
    path=tmp_path/"legacy.sqlite3"
    monkeypatch.setattr(db,"DB_PATH",path)
    with sqlite3.connect(path) as con:
        con.executescript((db.ROOT/"database"/"schema.sql").read_text(encoding="utf-8"))
        con.execute("INSERT INTO monitoring_stations(station_id,station_name,data_source) VALUES('OLD','OLD','user-uploaded historical CSV')")
        con.execute("INSERT INTO historical_readings(station_id,timestamp,pm25,source) VALUES('OLD','2024-01-01T00:00:00+00:00',8,'user-uploaded historical CSV')")
    db.init_db()
    batch=db.list_upload_batches().iloc[0]
    assert batch.filename.startswith("Previously uploaded data")
    assert db.remove_upload_batch(batch.upload_id)=={"files":1,"records":1}
    assert db.load_historical().empty


def test_openaq_bulk_insert_preserves_deduplication(tmp_path, monkeypatch):
    import database.db as db

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "openaq.sqlite3")
    db.init_db()
    observations = pd.DataFrame([
        {
            "location_id": 10, "sensor_id": 101, "station": "Station A",
            "city": "Chennai", "pollutant": "pm25",
            "timestamp": "2026-12-14T10:00:00Z", "value": 24.5,
            "unit": "µg/m³", "latitude": 13.08, "longitude": 80.27,
            "source": "OpenAQ API v3",
        },
        {
            "location_id": 10, "sensor_id": 101, "station": "Station A",
            "city": "Chennai", "pollutant": "pm25",
            "timestamp": "2026-12-14T11:00:00Z", "value": 25.5,
            "unit": "µg/m³", "latitude": 13.08, "longitude": 80.27,
            "source": "OpenAQ API v3",
        },
    ])

    assert db.save_openaq_observations(observations) == 2
    assert db.save_openaq_observations(observations) == 0
    loaded = db.load_openaq_observations()
    assert len(loaded) == 2
    assert set(loaded["sensor_id"]) == {101}
