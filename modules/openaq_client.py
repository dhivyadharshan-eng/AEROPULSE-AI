
import os
import time
import logging
import requests

from datetime import datetime, timedelta, timezone
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.openaq.org/v3"

logger = logging.getLogger(__name__)


class OpenAQError(Exception):
    pass


class OpenAQClient:

    def __init__(self, api_key=None):

        self.api_key = (
            api_key or os.getenv("OPENAQ_API_KEY")
        )

        if not self.api_key:
            raise OpenAQError("OPENAQ_API_KEY is missing.")

        self.session = requests.Session()

        self.session.headers.update({
            "X-API-Key": self.api_key,
            "Accept": "application/json"
        })

        self.limit = min(
            int(os.getenv("OPENAQ_PAGE_LIMIT", "1000")),
            1000
        )

        self.max_pages = int(
            os.getenv("OPENAQ_MAX_PAGES", "100")
        )

    def get(self, endpoint, params=None):

        url = f"{BASE_URL}{endpoint}"

        for attempt in range(5):

            try:

                response = self.session.get(
                    url,
                    params=params,
                    timeout=40
                )

                if response.status_code in (401, 403):
                    raise OpenAQError(
                        "OpenAQ authentication failed. "
                        "Check your API key."
                    )

                if response.status_code == 429:

                    retry_after = response.headers.get(
                        "Retry-After"
                    )

                    delay = (
                        float(retry_after)
                        if retry_after
                        else min(2 ** attempt, 60)
                    )

                    logger.warning("Rate limit reached.")
                    time.sleep(delay)
                    continue

                if response.status_code >= 500:

                    if attempt == 4:
                        response.raise_for_status()

                    time.sleep(min(2 ** attempt, 30))
                    continue

                response.raise_for_status()

                return response.json()

            except OpenAQError:
                raise

            except requests.RequestException as exc:

                if attempt == 4:
                    raise OpenAQError(
                        f"OpenAQ request failed: {exc}"
                    ) from exc

                time.sleep(min(2 ** attempt, 30))

        raise OpenAQError("Maximum retries exceeded.")

    def paginate(self, endpoint, params=None):

        params = dict(params or {})

        params["limit"] = self.limit

        results = []

        for page in range(1, self.max_pages + 1):

            params["page"] = page

            response = self.get(endpoint, params)

            batch = response.get("results", [])

            if not batch:
                break

            results.extend(batch)

            found = (response.get("meta") or {}).get("found")

            if found is not None:
                try:
                    if len(results) >= int(found):
                        break
                except (ValueError, TypeError):
                    pass

            if len(batch) < self.limit:
                break

        return results

    def find_locations(
        self,
        latitude,
        longitude,
        radius=10000
    ):

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

        if not 1 <= radius <= 25000:
            raise ValueError("Radius must be 1–25000 metres.")

        return self.paginate(
            "/locations",
            {
                "coordinates": f"{latitude},{longitude}",
                "radius": radius,
                "iso": "IN"
            }
        )

    def get_location_sensors(self, location_id):

        return self.paginate(
            f"/locations/{location_id}/sensors"
        )

    def get_measurements(
        self,
        sensor_id,
        days=7,
        start_time=None,
        end_time=None
    ):

        end = end_time or datetime.now(timezone.utc)

        start = start_time or (
            end - timedelta(days=days)
        )

        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("Use timezone-aware datetimes.")

        if start >= end:
            raise ValueError("Invalid measurement date range.")

        return self.paginate(
            f"/sensors/{sensor_id}/measurements",
            {
                "datetime_from": start.isoformat(),
                "datetime_to": end.isoformat()
            }
        )

    def collect_area(
        self,
        latitude,
        longitude,
        radius=10000,
        days=7,
        max_locations=20,
        max_sensors=100
    ):

        locations = self.find_locations(
            latitude,
            longitude,
            radius
        )

        collected = []

        sensor_count = 0

        for location in locations[:max_locations]:

            location_id = location.get("id")

            if not location_id:
                continue

            sensors = self.get_location_sensors(
                location_id
            )

            for sensor in sensors:

                if sensor_count >= max_sensors:
                    return collected

                sensor_id = sensor.get("id")

                if not sensor_id:
                    continue

                sensor_count += 1

                parameter = sensor.get("parameter") or {}

                measurements = self.get_measurements(
                    sensor_id,
                    days=days
                )

                coordinates = (
                    location.get("coordinates") or {}
                )

                for measurement in measurements:

                    period = measurement.get("period") or {}

                    date_info = (
                        period.get("datetimeFrom") or {}
                    )

                    timestamp = (
                        date_info.get("utc")
                        or (
                            measurement.get("datetime") or {}
                        ).get("utc")
                    )

                    if not timestamp:
                        continue

                    value = measurement.get("value")

                    try:
                        value = float(value)
                    except (ValueError, TypeError):
                        continue

                    if not (-float("inf") < value < float("inf")):
                        continue

                    point = (
                        measurement.get("coordinates")
                        or coordinates
                    )

                    collected.append({

                        "location_id": location_id,

                        "sensor_id": sensor_id,

                        "station": location.get("name")
                        or f"Station {location_id}",

                        "city": location.get("locality"),

                        "pollutant": parameter.get("name"),

                        "timestamp": timestamp,

                        "value": value,

                        "unit": parameter.get("units"),

                        "latitude": point.get("latitude"),

                        "longitude": point.get("longitude"),

                        "source": "OpenAQ API v3",

                    })

        return collected

    def close(self):
        self.session.close()
