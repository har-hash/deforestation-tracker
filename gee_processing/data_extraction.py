"""
data_extraction.py
-----------------
Converts detected deforestation areas into structured incident records.
Extracts polygons, calculates metadata, and prepares data for DSA storage.
"""

import ee
import uuid
from datetime import datetime
from shapely.geometry import shape, mapping
import json

def extract_incidents(loss_mask, region, detection_result, min_area_sqm=1000):
    """
    Extract individual deforestation incidents from loss mask.
    Converts raster to vector polygons with metadata.
    
    Args:
        loss_mask (ee.Image): Binary mask of detected deforestation
        region (ee.Geometry): Area of interest
        detection_result (dict): Results from change_detection
        min_area_sqm (int): Minimum area threshold
        
    Returns:
        list: List of incident dictionaries (GeoJSON-like format)
    """
    try:
        print("[INFO] Extracting deforestation incidents...")
        
        # Convert loss mask to vector polygons
        vectors = loss_mask.selfMask().reduceToVectors(
            geometry=region,
            scale=10,  # Sentinel-2 resolution
            geometryType='polygon',
            eightConnected=True,
            maxPixels=1e13,
            bestEffort=True,
            tileScale=4
        )
        
        # Add area and metadata to each polygon
        def add_metadata(feature):
            area_sqm = feature.geometry().area()
            area_hectares = area_sqm.divide(10000)
            
            # Calculate centroid for location reference
            centroid = feature.geometry().centroid()
            coords = centroid.coordinates()
            
            return feature.set({
                'area_sqm': area_sqm,
                'area_hectares': area_hectares,
                'centroid_lon': coords.get(0),
                'centroid_lat': coords.get(1)
            })
        
        vectors_with_metadata = vectors.map(add_metadata)
        
        # Filter by minimum area
        filtered_vectors = vectors_with_metadata.filter(
            ee.Filter.gte('area_sqm', min_area_sqm)
        )
        
        # Get feature count
        count = filtered_vectors.size().getInfo()
        print(f"[INFO] Found {count} deforestation incidents")
        
        if count == 0:
            return []
        
        # Convert to Python list (limit to reasonable number for processing)
        max_features = min(count, 500)  # Limit to prevent timeout
        feature_list = filtered_vectors.toList(max_features)
        
        incidents = []
        detection_date = detection_result.get('dates', {}).get('recent', datetime.now().strftime('%Y-%m-%d'))
        
        for i in range(max_features):
            try:
                feature = ee.Feature(feature_list.get(i))
                geom_info = feature.geometry().getInfo()
                props_info = feature.toDictionary().getInfo()
                
                # Create structured incident
                incident = create_incident_record(
                    geometry=geom_info,
                    properties=props_info,
                    detection_date=detection_date,
                    detection_result=detection_result
                )
                
                incidents.append(incident)
                
            except Exception as e:
                print(f"[WARNING] Failed to extract feature {i}: {e}")
                continue
        
        print(f"[INFO] Successfully extracted {len(incidents)} incidents")
        return incidents
        
    except Exception as e:
        print(f"[ERROR] Failed to extract incidents: {e}")
        return []


def create_incident_record(geometry, properties, detection_date, detection_result):
    """
    Create a standardized incident record.
    
    Args:
        geometry (dict): GeoJSON geometry
        properties (dict): Feature properties from GEE
        detection_date (str): Date of detection
        detection_result (dict): Full detection results
        
    Returns:
        dict: Standardized incident record
    """
    try:
        # Generate unique ID
        incident_id = str(uuid.uuid4())
        
        # Extract key properties
        area_hectares = properties.get('area_hectares', 0)
        area_sqm = properties.get('area_sqm', 0)
        centroid_lon = properties.get('centroid_lon', 0)
        centroid_lat = properties.get('centroid_lat', 0)
        
        # Calculate severity score (1-5 based on area)
        severity = calculate_severity(area_hectares)
        
        # Calculate NDVI change at centroid if available
        ndvi_change = extract_ndvi_change_at_point(
            detection_result.get('ndvi_change'),
            centroid_lon,
            centroid_lat
        )
        
        # Create incident record
        incident = {
            'id': incident_id,
            'type': 'Feature',
            'geometry': geometry,
            'properties': {
                'id': incident_id,
                'date_detected': detection_date,
                'timestamp': datetime.now().isoformat(),
                'area_hectares': float(area_hectares),
                'area_sqm': float(area_sqm),
                'severity': severity,
                'severity_label': get_severity_label(severity),
                'centroid': {
                    'lon': float(centroid_lon),
                    'lat': float(centroid_lat)
                },
                'ndvi_change': ndvi_change,
                'detection_method': 'NDVI_comparison',
                'sensor': 'Sentinel-2',
                'status': 'unverified',
                'confidence': 'medium'  # Can be enhanced with ML
            }
        }
        
        return incident
        
    except Exception as e:
        print(f"[ERROR] Failed to create incident record: {e}")
        return None


def calculate_severity(area_hectares):
    """
    Calculate severity score (1-5) based on deforestation area.
    
    Args:
        area_hectares (float): Deforested area in hectares
        
    Returns:
        int: Severity score (1=low, 5=critical)
    """
    if area_hectares >= 50:
        return 5  # Critical
    elif area_hectares >= 20:
        return 4  # High
    elif area_hectares >= 10:
        return 3  # Medium
    elif area_hectares >= 5:
        return 2  # Low-Medium
    else:
        return 1  # Low


def get_severity_label(severity):
    """
    Convert severity score to human-readable label.
    
    Args:
        severity (int): Severity score (1-5)
        
    Returns:
        str: Severity label
    """
    labels = {
        5: 'CRITICAL',
        4: 'HIGH',
        3: 'MEDIUM',
        2: 'LOW-MEDIUM',
        1: 'LOW'
    }
    return labels.get(severity, 'UNKNOWN')


def extract_ndvi_change_at_point(ndvi_change_image, lon, lat):
    """
    Extract NDVI change value at specific coordinates.
    
    Args:
        ndvi_change_image (ee.Image): NDVI change image
        lon (float): Longitude
        lat (float): Latitude
        
    Returns:
        float: NDVI change value (or None if extraction fails)
    """
    try:
        if ndvi_change_image is None:
            return None
        
        point = ee.Geometry.Point([lon, lat])
        value = ndvi_change_image.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=point,
            scale=10
        ).getInfo()
        
        return value.get('NDVI_CHANGE', None)
        
    except Exception as e:
        print(f"[WARNING] Failed to extract NDVI change: {e}")
        return None


def export_incidents_geojson(incidents, output_path='detected_incidents.geojson'):
    """
    Export incidents to GeoJSON file.
    
    Args:
        incidents (list): List of incident records
        output_path (str): Output file path
        
    Returns:
        bool: Success status
    """
    try:
        geojson = {
            'type': 'FeatureCollection',
            'features': incidents,
            'metadata': {
                'total_incidents': len(incidents),
                'generated': datetime.now().isoformat(),
                'source': 'Google Earth Engine - Sentinel-2'
            }
        }
        
        with open(output_path, 'w') as f:
            json.dump(geojson, f, indent=2)
        
        print(f"[INFO] Exported {len(incidents)} incidents to {output_path}")
        return True
        
    except Exception as e:
        print(f"[ERROR] Failed to export GeoJSON: {e}")
        return False


def batch_extract_by_regions(regions_dict, baseline_start, baseline_end, 
                             recent_start, recent_end):
    """
    Extract incidents for multiple regions in batch.
    
    Args:
        regions_dict (dict): Dictionary of {region_name: ee.Geometry}
        baseline_start (str): Baseline period start
        baseline_end (str): Baseline period end
        recent_start (str): Recent period start
        recent_end (str): Recent period end
        
    Returns:
        dict: Dictionary of {region_name: [incidents]}
    """
    from .change_detection import detect_deforestation
    
    try:
        all_incidents = {}
        
        for region_name, region_geom in regions_dict.items():
            print(f"\n[INFO] Processing region: {region_name}")
            
            # Run detection
            detection_result = detect_deforestation(
                baseline_start, baseline_end,
                recent_start, recent_end,
                region_geom
            )
            
            if detection_result is None:
                print(f"[WARNING] No results for {region_name}")
                all_incidents[region_name] = []
                continue
            
            # Extract incidents
            incidents = extract_incidents(
                detection_result['loss_mask'],
                region_geom,
                detection_result
            )
            
            # Add region name to each incident
            for incident in incidents:
                incident['properties']['region'] = region_name
            
            all_incidents[region_name] = incidents
            print(f"[INFO] {region_name}: {len(incidents)} incidents")
        
        total = sum(len(inc) for inc in all_incidents.values())
        print(f"\n[INFO] Total incidents across all regions: {total}")
        
        return all_incidents
        
    except Exception as e:
        print(f"[ERROR] Batch extraction failed: {e}")
        return {}


def aggregate_incidents_by_grid(incidents, grid_size_km=10):
    """
    Aggregate incidents into spatial grid cells for heatmap visualization.
    
    Args:
        incidents (list): List of incident records
        grid_size_km (float): Grid cell size in kilometers
        
    Returns:
        dict: Dictionary of {grid_id: aggregated_data}
    """
    try:
        from shapely.geometry import Point
        import math
        
        grid_cells = {}
        
        for incident in incidents:
            centroid = incident['properties']['centroid']
            lon, lat = centroid['lon'], centroid['lat']
            
            # Calculate grid cell ID
            grid_x = math.floor(lon / (grid_size_km / 111))  # Approx km per degree
            grid_y = math.floor(lat / (grid_size_km / 111))
            grid_id = f"{grid_x}_{grid_y}"
            
            # Aggregate data
            if grid_id not in grid_cells:
                grid_cells[grid_id] = {
                    'grid_id': grid_id,
                    'center_lon': (grid_x + 0.5) * (grid_size_km / 111),
                    'center_lat': (grid_y + 0.5) * (grid_size_km / 111),
                    'incident_count': 0,
                    'total_area_hectares': 0,
                    'max_severity': 0,
                    'incident_ids': []
                }
            
            cell = grid_cells[grid_id]
            cell['incident_count'] += 1
            cell['total_area_hectares'] += incident['properties']['area_hectares']
            cell['max_severity'] = max(cell['max_severity'], incident['properties']['severity'])
            cell['incident_ids'].append(incident['id'])
        
        print(f"[INFO] Aggregated {len(incidents)} incidents into {len(grid_cells)} grid cells")
        return grid_cells
        
    except Exception as e:
        print(f"[ERROR] Failed to aggregate incidents: {e}")
        return {}


def filter_incidents_by_criteria(incidents, min_severity=None, min_area=None, 
                                 date_start=None, date_end=None):
    """
    Filter incidents based on multiple criteria.
    
    Args:
        incidents (list): List of incident records
        min_severity (int): Minimum severity score
        min_area (float): Minimum area in hectares
        date_start (str): Start date filter (YYYY-MM-DD)
        date_end (str): End date filter (YYYY-MM-DD)
        
    Returns:
        list: Filtered incidents
    """
    try:
        filtered = incidents.copy()
        
        # Filter by severity
        if min_severity is not None:
            filtered = [inc for inc in filtered 
                       if inc['properties']['severity'] >= min_severity]
        
        # Filter by area
        if min_area is not None:
            filtered = [inc for inc in filtered 
                       if inc['properties']['area_hectares'] >= min_area]
        
        # Filter by date range
        if date_start or date_end:
            def in_date_range(incident):
                date_str = incident['properties']['date_detected']
                date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                
                if date_start and date_obj < datetime.strptime(date_start, '%Y-%m-%d'):
                    return False
                if date_end and date_obj > datetime.strptime(date_end, '%Y-%m-%d'):
                    return False
                return True
            
            filtered = [inc for inc in filtered if in_date_range(inc)]
        
        print(f"[INFO] Filtered {len(incidents)} → {len(filtered)} incidents")
        return filtered
        
    except Exception as e:
        print(f"[ERROR] Failed to filter incidents: {e}")
        return incidents


def calculate_statistics(incidents):
    """
    Calculate summary statistics for incident collection.
    
    Args:
        incidents (list): List of incident records
        
    Returns:
        dict: Summary statistics
    """
    try:
        if not incidents:
            return {
                'total_incidents': 0,
                'total_area_hectares': 0,
                'avg_area_hectares': 0,
                'severity_distribution': {}
            }
        
        total_area = sum(inc['properties']['area_hectares'] for inc in incidents)
        avg_area = total_area / len(incidents)
        
        # Severity distribution
        severity_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for incident in incidents:
            severity = incident['properties']['severity']
            severity_counts[severity] = severity_counts.get(severity, 0) + 1
        
        stats = {
            'total_incidents': len(incidents),
            'total_area_hectares': round(total_area, 2),
            'avg_area_hectares': round(avg_area, 2),
            'min_area_hectares': round(min(inc['properties']['area_hectares'] for inc in incidents), 2),
            'max_area_hectares': round(max(inc['properties']['area_hectares'] for inc in incidents), 2),
            'severity_distribution': severity_counts
        }
        
        print(f"[INFO] Statistics calculated for {len(incidents)} incidents")
        return stats
        
    except Exception as e:
        print(f"[ERROR] Failed to calculate statistics: {e}")
        return {}