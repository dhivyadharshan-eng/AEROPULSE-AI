
import os

from modules.openaq_collector import run_collection


def scheduled_collection():

    api_key = os.getenv("OPENAQ_API_KEY")

    if not api_key:
        raise RuntimeError("OPENAQ_API_KEY is missing.")

    latitude = float(
        os.getenv("DEFAULT_LATITUDE", "13.0827")
    )

    longitude = float(
        os.getenv("DEFAULT_LONGITUDE", "80.2707")
    )

    radius = float(
        os.getenv("DEFAULT_RADIUS_KM", "10")
    )

    days = int(
        os.getenv("COLLECTION_DAYS", "1")
    )

    return run_collection(
        api_key=api_key,
        latitude=latitude,
        longitude=longitude,
        radius_km=radius,
        days=days
    )


if __name__ == "__main__":

    result = scheduled_collection()

    print(result)
