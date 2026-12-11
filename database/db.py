
import pandas as pd
from datetime import datetime, timezone

from openaq_client import OpenAQClient
from database.db import save_openaq_observations


def collect_and_save_openaq():

    client = None

    try:
        client = OpenAQClient()

        observations = client.collect_area(
            latitude=13.0827,
            longitude=80.2707,
            radius=10000,
            days=7,
            max_locations=20,
            max_sensors=100
        )

        if not observations:
            print("No OpenAQ observations found.")
            return 0

        df = pd.DataFrame(observations)

        df["fetched_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        saved_count = save_openaq_observations(df)

        print("Collected:", len(df))
        print("Saved:", saved_count)

        return saved_count

    except Exception as error:
        print("OpenAQ collection error:", error)
        return 0

    finally:
        if client:
            client.close()
