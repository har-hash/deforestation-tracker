"""
GEE Processing Package
----------------------
Handles satellite data retrieval, NDVI computation,
and deforestation detection using Google Earth Engine (GEE).
"""

from .imagery import fetch_satellite_data
from .ndvi_analysis import calculate_ndvi
from .change_detection import detect_deforestation
from .data_extraction import extract_incidents

__all__ = [
    "fetch_satellite_data",
    "calculate_ndvi",
    "detect_deforestation",
    "extract_incidents"
]
