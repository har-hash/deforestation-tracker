"""
change_detection.py
------------------
Detects deforestation by comparing vegetation indices across time periods.
Identifies areas where forest cover has been lost.
"""

import ee
from datetime import datetime, timedelta
from .ndvi_analysis import calculate_ndvi_collection, get_median_ndvi, classify_vegetation
from config import NDVI_THRESHOLD

def detect_deforestation(baseline_start, baseline_end, recent_start, recent_end, 
                        region, ndvi_threshold=None, min_area_sqm=1000):
    """
    Main deforestation detection function.
    Compares baseline period with recent period to find forest loss.
    
    Args:
        baseline_start (str): Baseline period start date (YYYY-MM-DD)
        baseline_end (str): Baseline period end date (YYYY-MM-DD)
        recent_start (str): Recent period start date (YYYY-MM-DD)
        recent_end (str): Recent period end date (YYYY-MM-DD)
        region (ee.Geometry): Area of interest
        ndvi_threshold (float): NDVI threshold for forest classification
        min_area_sqm (int): Minimum deforestation patch area in square meters
        
    Returns:
        dict: Contains loss_mask, loss_area, and statistics
    """
    if ndvi_threshold is None:
        ndvi_threshold = NDVI_THRESHOLD
    
    try:
        print(f"[INFO] Starting deforestation detection...")
        print(f"[INFO] Baseline: {baseline_start} to {baseline_end}")
        print(f"[INFO] Recent: {recent_start} to {recent_end}")
        
        # Fetch Sentinel-2 imagery for both periods
        baseline_collection = (
            ee.ImageCollection('COPERNICUS/S2_SR')
            .filterBounds(region)
            .filterDate(baseline_start, baseline_end)
            .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20))
        )
        
        recent_collection = (
            ee.ImageCollection('COPERNICUS/S2_SR')
            .filterBounds(region)
            .filterDate(recent_start, recent_end)
            .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20))
        )
        
        # Check if we have images
        baseline_count = baseline_collection.size().getInfo()
        recent_count = recent_collection.size().getInfo()
        
        if baseline_count == 0 or recent_count == 0:
            print(f"[WARNING] Insufficient imagery. Baseline: {baseline_count}, Recent: {recent_count}")
            return None
        
        print(f"[INFO] Images found - Baseline: {baseline_count}, Recent: {recent_count}")
        
        # Calculate NDVI for both periods
        baseline_ndvi_collection = calculate_ndvi_collection(baseline_collection)
        recent_ndvi_collection = calculate_ndvi_collection(recent_collection)
        
        # Get median NDVI for each period
        baseline_ndvi = get_median_ndvi(baseline_ndvi_collection)
        recent_ndvi = get_median_ndvi(recent_ndvi_collection)
        
        # Classify forest areas
        baseline_forest = classify_vegetation(baseline_ndvi, ndvi_threshold)
        recent_forest = classify_vegetation(recent_ndvi, ndvi_threshold)
        
        # Detect loss: areas that were forest but are no longer forest
        loss_mask = baseline_forest.And(recent_forest.Not())
        
        # Filter small patches
        loss_mask_filtered = filter_small_patches(loss_mask, min_area_sqm)
        
        # Calculate total loss area
        loss_area = calculate_loss_area(loss_mask_filtered, region)
        
        # Calculate NDVI change magnitude
        ndvi_change = recent_ndvi.subtract(baseline_ndvi).rename('NDVI_CHANGE')
        
        print(f"[INFO] Deforestation detected: {loss_area:.2f} hectares")
        
        return {
            'loss_mask': loss_mask_filtered,
            'loss_area_hectares': loss_area,
            'baseline_ndvi': baseline_ndvi,
            'recent_ndvi': recent_ndvi,
            'ndvi_change': ndvi_change,
            'baseline_forest': baseline_forest,
            'recent_forest': recent_forest,
            'region': region,
            'dates': {
                'baseline': f"{baseline_start} to {baseline_end}",
                'recent': f"{recent_start} to {recent_end}"
            }
        }
        
    except Exception as e:
        print(f"[ERROR] Deforestation detection failed: {e}")
        return None


def filter_small_patches(loss_mask, min_area_sqm):
    """
    Remove small isolated patches below minimum area threshold.
    
    Args:
        loss_mask (ee.Image): Binary mask of detected loss
        min_area_sqm (int): Minimum patch area in square meters
        
    Returns:
        ee.Image: Filtered loss mask
    """
    try:
        # Convert to vectors (patches)
        vectors = loss_mask.selfMask().reduceToVectors(
            geometry=loss_mask.geometry(),
            scale=10,
            geometryType='polygon',
            eightConnected=True,
            maxPixels=1e13
        )
        
        # Filter by area
        def area_filter(feature):
            area = feature.geometry().area()
            return feature.set('area', area)
        
        vectors_with_area = vectors.map(area_filter)
        filtered_vectors = vectors_with_area.filter(ee.Filter.gte('area', min_area_sqm))
        
        # Rasterize back
        filtered_mask = filtered_vectors.reduceToImage(
            properties=['area'],
            reducer=ee.Reducer.first()
        ).gt(0)
        
        print(f"[INFO] Filtered patches smaller than {min_area_sqm} sqm")
        return filtered_mask
        
    except Exception as e:
        print(f"[ERROR] Failed to filter small patches: {e}")
        return loss_mask


def calculate_loss_area(loss_mask, region):
    """
    Calculate total deforestation area in hectares.
    
    Args:
        loss_mask (ee.Image): Binary mask of loss
        region (ee.Geometry): Area of interest
        
    Returns:
        float: Total loss area in hectares
    """
    try:
        # Calculate area in square meters
        area_image = loss_mask.multiply(ee.Image.pixelArea())
        
        stats = area_image.reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=region,
            scale=10,
            maxPixels=1e13
        )
        
        area_sqm = stats.getInfo().get('remapped', 0)
        area_hectares = area_sqm / 10000  # Convert to hectares
        
        return area_hectares
        
    except Exception as e:
        print(f"[ERROR] Failed to calculate loss area: {e}")
        return 0


def detect_rapid_deforestation(region, lookback_months=6, threshold_hectares=10):
    """
    Detect rapid/recent deforestation events.
    Compares last N months with previous period.
    
    Args:
        region (ee.Geometry): Area of interest
        lookback_months (int): Number of months to analyze
        threshold_hectares (float): Minimum area to flag as rapid loss
        
    Returns:
        dict: Detection results with severity classification
    """
    try:
        # Define time periods
        end_date = datetime.now()
        recent_start = (end_date - timedelta(days=lookback_months*30)).strftime('%Y-%m-%d')
        recent_end = end_date.strftime('%Y-%m-%d')
        
        baseline_end = (end_date - timedelta(days=lookback_months*30)).strftime('%Y-%m-%d')
        baseline_start = (end_date - timedelta(days=lookback_months*60)).strftime('%Y-%m-%d')
        
        # Run detection
        result = detect_deforestation(
            baseline_start, baseline_end,
            recent_start, recent_end,
            region
        )
        
        if result is None:
            return None
        
        # Classify severity
        loss_area = result['loss_area_hectares']
        
        if loss_area >= threshold_hectares * 5:
            severity = 'CRITICAL'
        elif loss_area >= threshold_hectares * 2:
            severity = 'HIGH'
        elif loss_area >= threshold_hectares:
            severity = 'MEDIUM'
        else:
            severity = 'LOW'
        
        result['severity'] = severity
        result['is_rapid'] = loss_area >= threshold_hectares
        
        print(f"[INFO] Rapid deforestation check: {severity} ({loss_area:.2f} ha)")
        
        return result
        
    except Exception as e:
        print(f"[ERROR] Rapid deforestation detection failed: {e}")
        return None


def compare_multiple_periods(region, num_periods=4, period_months=6):
    """
    Analyze deforestation trend across multiple time periods.
    
    Args:
        region (ee.Geometry): Area of interest
        num_periods (int): Number of time periods to compare
        period_months (int): Duration of each period in months
        
    Returns:
        list: Deforestation data for each period
    """
    try:
        results = []
        end_date = datetime.now()
        
        for i in range(num_periods):
            # Calculate period dates
            period_end = end_date - timedelta(days=i * period_months * 30)
            period_start = period_end - timedelta(days=period_months * 30)
            
            baseline_end = period_start
            baseline_start = baseline_end - timedelta(days=period_months * 30)
            
            # Run detection
            result = detect_deforestation(
                baseline_start.strftime('%Y-%m-%d'),
                baseline_end.strftime('%Y-%m-%d'),
                period_start.strftime('%Y-%m-%d'),
                period_end.strftime('%Y-%m-%d'),
                region
            )
            
            if result:
                results.append({
                    'period': i + 1,
                    'start_date': period_start.strftime('%Y-%m-%d'),
                    'end_date': period_end.strftime('%Y-%m-%d'),
                    'loss_hectares': result['loss_area_hectares']
                })
        
        print(f"[INFO] Analyzed {len(results)} time periods")
        return results
        
    except Exception as e:
        print(f"[ERROR] Multi-period comparison failed: {e}")
        return []


def calculate_deforestation_rate(region, start_date, end_date):
    """
    Calculate average deforestation rate (hectares per month).
    
    Args:
        region (ee.Geometry): Area of interest
        start_date (str): Start date (YYYY-MM-DD)
        end_date (str): End date (YYYY-MM-DD)
        
    Returns:
        dict: Rate statistics
    """
    try:
        # Calculate baseline (6 months before start)
        baseline_end = datetime.strptime(start_date, '%Y-%m-%d')
        baseline_start = baseline_end - timedelta(days=180)
        
        result = detect_deforestation(
            baseline_start.strftime('%Y-%m-%d'),
            baseline_end.strftime('%Y-%m-%d'),
            start_date,
            end_date,
            region
        )
        
        if result is None:
            return None
        
        # Calculate time span in months
        date_start = datetime.strptime(start_date, '%Y-%m-%d')
        date_end = datetime.strptime(end_date, '%Y-%m-%d')
        months = (date_end - date_start).days / 30
        
        rate = result['loss_area_hectares'] / months if months > 0 else 0
        
        return {
            'total_loss_hectares': result['loss_area_hectares'],
            'months': months,
            'rate_hectares_per_month': rate,
            'rate_hectares_per_year': rate * 12
        }
        
    except Exception as e:
        print(f"[ERROR] Failed to calculate deforestation rate: {e}")
        return None


def export_loss_mask(loss_mask, region, description='deforestation_mask'):
    """
    Export deforestation mask to Google Drive.
    
    Args:
        loss_mask (ee.Image): Binary loss mask
        region (ee.Geometry): Export region
        description (str): Export task name
        
    Returns:
        ee.batch.Task: Export task
    """
    try:
        task = ee.batch.Export.image.toDrive(
            image=loss_mask.byte(),
            description=description,
            region=region,
            scale=10,
            maxPixels=1e13
        )
        task.start()
        print(f"[INFO] Export started: {description}")
        return task
        
    except Exception as e:
        print(f"[ERROR] Failed to export loss mask: {e}")
        return None
    