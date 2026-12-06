
import pandas as pd

from modules.iot_simulator import generate_readings


def test_simulator_is_reproducible_and_labeled():

    start = pd.Timestamp("2026-12-01 12:00:00", tz="UTC")

    a = generate_readings(24, seed=5, start=start)
    b = generate_readings(24, seed=5, start=start)

    assert a.pm25.tolist() == b.pm25.tolist()
    assert set(a.source) == {"SIMULATED IoT"}
    assert a.station.nunique() == 3


def test_simulator_generates_geographical_coordinates():

    data = generate_readings(
        30,
        seed=42,
        start=pd.Timestamp("2026-12-01", tz="UTC")
    )

    assert data.latitude.notna().all()
    assert data.longitude.notna().all()

    assert data.latitude.between(-90, 90).all()
    assert data.longitude.between(-180, 180).all()


def test_simulator_uses_15_minute_intervals():

    start = pd.Timestamp("2026-12-01", tz="UTC")

    data = generate_readings(12, seed=42, start=start)

    differences = data.timestamp.diff().dropna()

    assert (differences == pd.Timedelta(minutes=15)).all()


def test_simulated_pollutant_values_are_valid():

    data = generate_readings(100, seed=42)

    assert (data.pm25 > 0).all()
    assert (data.pm10 >= data.pm25).all()
    assert data.device_status.eq("online").all()
