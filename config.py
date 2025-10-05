"""
Configuration file for the Illegal Deforestation Tracker project.
Stores API keys, environment settings, and global constants.
"""

import os

# --- Flask Configuration ---
SECRET_KEY = os.environ.get("SECRET_KEY", "dev_secret_key")
DEBUG = True
PORT = 5000

# --- Google Earth Engine (GEE) Configuration ---
GEE_SERVICE_ACCOUNT = os.environ.get("GEE_SERVICE_ACCOUNT", "your-service-account@project.iam.gserviceaccount.com")
GEE_PRIVATE_KEY = os.environ.get("GEE_PRIVATE_KEY", "gee_private_key.json")

# --- API Keys (if integrating Google Maps, etc.) ---
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "your-google-maps-api-key")

# --- File Paths ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "static", "data")

# --- Application Settings ---
NDVI_THRESHOLD = 0.3       # NDVI drop threshold for deforestation detection
ALERT_PRIORITY_LEVEL = 0.7 # Threshold for high-priority alerts
CACHE_TTL = 3600           # Cache timeout in seconds (1 hour)
