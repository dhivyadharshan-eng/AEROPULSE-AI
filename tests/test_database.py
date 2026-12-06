import pandas as pd
def test_database_roundtrip(tmp_path,monkeypatch):
    import database.db as db
    monkeypatch.setattr(db,"DB_PATH",tmp_path/"test.sqlite3")
    db.init_db()
    frame=pd.DataFrame([{"station":"T1","timestamp":pd.Timestamp("2024-01-01",tz="UTC"),"pm25":10.0,"pm10":20.0,"temperature":None,"humidity":None,"source":"test","latitude":None,"longitude":None}])
    assert db.save_historical(frame)==1
    assert len(db.load_historical())==1
