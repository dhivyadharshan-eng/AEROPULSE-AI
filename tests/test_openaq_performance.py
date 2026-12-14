from modules.openaq_client import OpenAQClient


def test_collect_area_uses_bounded_parallel_fetch_path():
    client = OpenAQClient(api_key="test-key")
    locations = [
        {"id": 1, "name": "Station A", "locality": "Chennai", "coordinates": {"latitude": 13.0, "longitude": 80.0}},
        {"id": 2, "name": "Station B", "locality": "Chennai", "coordinates": {"latitude": 13.1, "longitude": 80.1}},
    ]
    client.find_locations = lambda latitude, longitude, radius: locations
    client.get_location_sensors = lambda location_id: [
        {"id": location_id * 100, "parameter": {"name": "pm25", "units": "µg/m³"}}
    ]
    client.get_measurements = lambda sensor_id, days=7: [
        {
            "period": {"datetimeFrom": {"utc": "2026-12-14T10:00:00Z"}},
            "value": float(sensor_id) / 10,
        }
    ]

    try:
        records = client.collect_area(13.0, 80.0, max_locations=2, max_sensors=2)
    finally:
        client.close()

    assert len(records) == 2
    assert {row["sensor_id"] for row in records} == {100, 200}
    assert {row["source"] for row in records} == {"OpenAQ API v3"}
