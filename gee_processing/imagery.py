"""
imagery.py
----------
Module for fetching satellite images from Google Earth Engine (GEE)
based on geographic coordinates and time range.
"""

import ee
from datetime import datetime, timedelta
from config import GEE_SERVICE_ACCOUNT, GEE_PRIVATE_KEY

# --- Initialize Google Earth Engine ---
def initialize_gee():
    """Authenticate and initialize the GEE API using service account credentials."""
    try:
        credentials = ee.ServiceAccountCredentials(GEE_SERVICE_ACCOUNT, GEE_PRIVATE_KEY)
        ee.Initialize(credentials)
        print("[INFO] Google Earth Engine initialized successfully.")
    except Exception as e:
        print(f"[ERROR] Failed to initialize GEE: {e}")


# --- Fetch Satellite Imagery ---
def fetch_satellite_data(lat, lon, start_date=None, end_date=None, radius_km=5):
    """
    Fetch recent satellite imagery from Sentinel-2 around given coordinates.

    Args:
        lat (float): Latitude of area of interest.
        lon (float): Longitude of area of interest.
        start_date (str): Start date (YYYY-MM-DD). Defaults to 30 days ago.
        end_date (str): End date (YYYY-MM-DD). Defaults to today.
        radius_km (int): Radius of interest in kilometers.

    Returns:
        ee.ImageCollection: Filtered satellite image collection.
    """
    if start_date is None:
        start_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    if end_date is None:
        end_date = datetime.now().strftime("%Y-%m-%d")

    try:
        initialize_gee()

        point = ee.Geometry.Point(lon, lat)
        area = point.buffer(radius_km * 1000)  # Convert km to meters

        # Sentinel-2 Surface Reflectance Dataset
        collection = (
            ee.ImageCollection("COPERNICUS/S2_SR")
            .filterBounds(area)
            .filterDate(start_date, end_date)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 10))
        )

        print(f"[INFO] Fetched {collection.size().getInfo()} images from {start_date} to {end_date}.")
        return collection

    except Exception as e:
        print(f"[ERROR] Failed to fetch imagery: {e}")
        return None
