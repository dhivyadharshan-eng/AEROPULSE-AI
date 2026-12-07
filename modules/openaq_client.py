
import requests
from datetime import datetime, timedelta, timezone


BASE_URL = "https://api.openaq.org/v3"


class OpenAQError(Exception):
    pass


class OpenAQClient:
    def __init__(self, api_key):
        if not api_key:
            raise OpenAQError("OpenAQ API key is missing.")

        self.session = requests.Session()
        self.session.headers.update({
            "X-API-Key": api_key,
            "Accept": "application/json"
        })

    def get(self, endpoint, params=None):
        url = f"{BASE_URL}{endpoint}"

        try:
            response = self.session.get(
                url, params=params, timeout=30
            )

            if response.status_code == 401:
                raise OpenAQError("Invalid or missing OpenAQ API key.")

            if response.status_code == 403:
                raise OpenAQError("OpenAQ access forbidden. Check API permissions.")

            if response.status_code == 429:
                raise OpenAQError("OpenAQ rate limit reached. Try again later.")

            response.raise_for_status()
            return response.json()

        except requests.Timeout as exc:
            raise OpenAQError("OpenAQ request timed out.") from exc
        except requests.RequestException as exc:
            raise OpenAQError(f"OpenAQ network error: {exc}") from exc

    def find_locations(self, latitude, longitude, radius=10000,
                       limit=100):
        params = {
            "coordinates": f"{latitude},{longitude}",
            "radius": radius,
            "limit": min(limit, 1000),
            "page": 1
        }

        data = self.get("/locations", params)
        return data.get("results", [])

    def get_location_sensors(self, location_id):
        data = self.get(
            f"/locations/{location_id}/sensors",
            {"limit": 100, "page": 1}
        )
        return data.get("results", [])

    def get_measurements(self, sensor_id, days=7, max_pages=5):
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=days)

        params = {
            "datetime_from": start.isoformat(),
            "datetime_to": end.isoformat(),
            "limit": 1000,
            "page": 1
        }

        results = []

        for page in range(1, max_pages + 1):
            params["page"] = page

            data = self.get(
                f"/sensors/{sensor_id}/measurements",
                params
            )

            records = data.get("results", [])
            if not records:
                break

            results.extend(records)

            meta = data.get("meta", {})
            found = meta.get("found")

            if found is not None:
                try:
                    if page * params["limit"] >= int(found):
                        break
                except (TypeError, ValueError):
                    pass

            if len(records) < params["limit"]:
                break

        return results

    def collect_area(self, latitude, longitude,
                     radius=10000, days=7,
                     max_locations=20, max_sensors=30):

        locations = self.find_locations(
            latitude, longitude, radius
        )

        collected = []

        for location in locations[:max_locations]:
            location_id = location.get("id")

            if not location_id:
                continue

            sensors = self.get_location_sensors(location_id)

            for sensor in sensors:
                if len(collected) >= max_sensors:
                    return collected

                sensor_id = sensor.get("id")
                if not sensor_id:
                    continue

                parameter = sensor.get("parameter") or {}

                measurements = self.get_measurements(
                    sensor_id, days=days
                )

                for measurement in measurements:
                    period = measurement.get("period") or {}
                    datetime_info = period.get("datetimeFrom") or {}
                    timestamp = (
                        datetime_info.get("utc")
                        or measurement.get("datetime", {}).get("utc")
                    )

                    if not timestamp:
                        continue

                    coordinates = (
                        measurement.get("coordinates")
                        or location.get("coordinates")
                        or {}
                    )

                    collected.append({
                        "location_id": location_id,
                        "location_name": location.get("name"),
                        "locality": location.get("locality"),
                        "latitude": coordinates.get("latitude"),
                        "longitude": coordinates.get("longitude"),
                        "sensor_id": sensor_id,
                        "parameter": parameter.get("name"),
                        "unit": parameter.get("units"),
                        "value": measurement.get("value"),
                        "datetime_utc": timestamp,
                        "source": "OpenAQ API v3"
                    })

        return collected
