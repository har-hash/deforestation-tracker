"""
ndvi_analysis.py
---------------
Calculates NDVI (Normalized Difference Vegetation Index) from satellite imagery.
NDVI = (NIR - Red) / (NIR + Red)
Used to measure vegetation health and detect deforestation.
"""

import ee
from config import NDVI_THRESHOLD

def calculate_ndvi(image):
    """
    Calculate NDVI for a single image.
    
    For Sentinel-2:
    - B8 = NIR (Near Infrared)
    - B4 = Red
    
    Args:
        image (ee.Image): Input satellite image
        
    Returns:
        ee.Image: Image with added NDVI band
    """
    try:
        # Sentinel-2 bands
        nir = image.select('B8')
        red = image.select('B4')
        
        # Calculate NDVI
        ndvi = nir.subtract(red).divide(nir.add(red)).rename('NDVI')
        
        # Add NDVI band to original image
        return image.addBands(ndvi)
    
    except Exception as e:
        print(f"[ERROR] Failed to calculate NDVI: {e}")
        return None


def calculate_ndvi_collection(image_collection):
    """
    Calculate NDVI for an entire image collection.
    
    Args:
        image_collection (ee.ImageCollection): Collection of satellite images
        
    Returns:
        ee.ImageCollection: Collection with NDVI band added to each image
    """
    try:
        ndvi_collection = image_collection.map(calculate_ndvi)
        print(f"[INFO] NDVI calculated for collection.")
        return ndvi_collection
    
    except Exception as e:
        print(f"[ERROR] Failed to calculate NDVI for collection: {e}")
        return None


def get_median_ndvi(image_collection):
    """
    Calculate median NDVI across time series.
    Useful for baseline comparison.
    
    Args:
        image_collection (ee.ImageCollection): Collection with NDVI bands
        
    Returns:
        ee.Image: Median NDVI image
    """
    try:
        median_ndvi = image_collection.select('NDVI').median()
        print("[INFO] Median NDVI calculated.")
        return median_ndvi
    
    except Exception as e:
        print(f"[ERROR] Failed to calculate median NDVI: {e}")
        return None


def classify_vegetation(ndvi_image, threshold=None):
    """
    Classify pixels as forest/non-forest based on NDVI threshold.
    
    Args:
        ndvi_image (ee.Image): Image containing NDVI band
        threshold (float): NDVI threshold value (default from config)
        
    Returns:
        ee.Image: Binary mask (1 = forest, 0 = non-forest)
    """
    if threshold is None:
        threshold = NDVI_THRESHOLD
    
    try:
        # Forest mask: NDVI >= threshold
        forest_mask = ndvi_image.select('NDVI').gte(threshold)
        print(f"[INFO] Vegetation classified with threshold {threshold}.")
        return forest_mask
    
    except Exception as e:
        print(f"[ERROR] Failed to classify vegetation: {e}")
        return None


def analyze_ndvi_change(baseline_collection, recent_collection):
    """
    Detect NDVI changes between two time periods.
    
    Args:
        baseline_collection (ee.ImageCollection): Historical reference images
        recent_collection (ee.ImageCollection): Recent images to compare
        
    Returns:
        dict: Contains baseline NDVI, recent NDVI, and change image
    """
    try:
        # Calculate median NDVI for both periods
        baseline_ndvi = get_median_ndvi(baseline_collection)
        recent_ndvi = get_median_ndvi(recent_collection)
        
        # Calculate change (negative values indicate vegetation loss)
        ndvi_change = recent_ndvi.subtract(baseline_ndvi).rename('NDVI_CHANGE')
        
        print("[INFO] NDVI change analysis complete.")
        
        return {
            'baseline_ndvi': baseline_ndvi,
            'recent_ndvi': recent_ndvi,
            'ndvi_change': ndvi_change
        }
    
    except Exception as e:
        print(f"[ERROR] Failed to analyze NDVI change: {e}")
        return None


def get_ndvi_statistics(ndvi_image, geometry):
    """
    Calculate NDVI statistics for a given area.
    
    Args:
        ndvi_image (ee.Image): Image with NDVI band
        geometry (ee.Geometry): Area of interest
        
    Returns:
        dict: Statistics (mean, min, max, std dev)
    """
    try:
        stats = ndvi_image.select('NDVI').reduceRegion(
            reducer=ee.Reducer.mean().combine(
                reducer2=ee.Reducer.minMax(),
                sharedInputs=True
            ).combine(
                reducer2=ee.Reducer.stdDev(),
                sharedInputs=True
            ),
            geometry=geometry,
            scale=10,  # Sentinel-2 resolution
            maxPixels=1e9
        ).getInfo()
        
        print("[INFO] NDVI statistics calculated.")
        return stats
    
    except Exception as e:
        print(f"[ERROR] Failed to calculate NDVI statistics: {e}")
        return None


def export_ndvi_image(ndvi_image, description, region, scale=10):
    """
    Export NDVI image to Google Drive.
    
    Args:
        ndvi_image (ee.Image): Image to export
        description (str): Export task description
        region (ee.Geometry): Export region
        scale (int): Export resolution in meters
        
    Returns:
        ee.batch.Task: Export task
    """
    try:
        task = ee.batch.Export.image.toDrive(
            image=ndvi_image.select('NDVI'),
            description=description,
            region=region,
            scale=scale,
            maxPixels=1e13
        )
        task.start()
        print(f"[INFO] Export task started: {description}")
        return task
    
    except Exception as e:
        print(f"[ERROR] Failed to export NDVI image: {e}")
        return None