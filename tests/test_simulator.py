from modules.iot_simulator import generate_readings
def test_simulator_is_reproducible_and_labeled():
    a=generate_readings(9,seed=5); b=generate_readings(9,seed=5)
    assert a.pm25.tolist()==b.pm25.tolist()
    assert set(a.source)=={"SIMULATED IoT"}
    assert a.station.nunique()==3
