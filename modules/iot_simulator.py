"""Structured, reproducible virtual sensor generator."""
import numpy as np
import pandas as pd
DEFAULT_STATIONS=[{"station":"VIRTUAL-01","latitude":28.61,"longitude":77.21,"baseline":42},{"station":"VIRTUAL-02","latitude":28.54,"longitude":77.25,"baseline":58},{"station":"VIRTUAL-03","latitude":28.67,"longitude":77.14,"baseline":31}]

def generate_readings(count=12, seed=42, stations=None, start=None):
    rng=np.random.default_rng(seed); stations=stations or DEFAULT_STATIONS
    now=pd.Timestamp.now(tz="UTC") if start is None else pd.Timestamp(start)
    rows=[]
    for i in range(int(count)):
        st=stations[i%len(stations)]; ts=now-pd.Timedelta((count-i-1)*15,unit="min"); hour=ts.hour
        commute=12 if 7<=hour<=10 or 17<=hour<=21 else 0
        seasonal=float(5*np.sin(2*np.pi*(ts.day_of_year/365)))
        pm25=max(2,float(st["baseline"]+commute+seasonal+rng.normal(0,5)+(rng.uniform(15,35) if rng.random()<.06 else 0)))
        temp=24+8*np.sin((hour-6)*np.pi/12)+rng.normal(0,1.5)
        humidity=float(np.clip(62-(temp-24)*1.3+rng.normal(0,5),20,95))
        rows.append({"station":st["station"],"timestamp":ts,"pm25":pm25,"pm10":max(pm25,float(pm25*1.65+rng.normal(0,5))),"temperature":temp,"humidity":humidity,"device_status":"online","latitude":st.get("latitude"),"longitude":st.get("longitude"),"source":"SIMULATED IoT"})
    return pd.DataFrame(rows)
