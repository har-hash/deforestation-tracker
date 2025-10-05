"""
detection_service.py
-------------------
Main service for orchestrating deforestation detection pipeline.
Coordinates GEE processing, incident extraction, and DSA storage.
"""

import ee
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Tuple
import json

from gee_processing.imagery import fetch_satellite_data, initialize_gee
from gee_processing.ndvi_analysis import calculate_ndvi_collection, analyze_ndvi_change
from gee_processing.change_detection import detect_deforestation, detect_rapid_deforestation
from gee_processing.data_extraction import extract_incidents, export_incidents_geojson
from models.incident import Incident, IncidentValidator
from data_structures.rtree import DeforestationRTree
from data_structures.interval_tree import TemporalIndex
from data_structures.graph import SpreadGraph
from data_structures.priority_queue import AlertPriorityQueue


class DetectionService:
    """
    Service layer for deforestation detection.
    Orchestrates the entire detection pipeline from satellite imagery to structured incidents.
    """
    
    def __init__(
        self,
        rtree: Optional[DeforestationRTree] = None,
        temporal_index: Optional[TemporalIndex] = None,
        graph: Optional[SpreadGraph] = None,
        alert_queue: Optional[AlertPriorityQueue] = None
    ):
        """
        Initialize detection service.
        
        Args:
            rtree: Spatial index (created if None)
            temporal_index: Temporal index (created if None)
            graph: Spread graph (created if None)
            alert_queue: Alert priority queue (created if None)
        """
        # Initialize or use provided data structures
        self.rtree = rtree or DeforestationRTree()
        self.temporal_index = temporal_index or TemporalIndex()
        self.graph = graph or SpreadGraph()
        self.alert_queue = alert_queue or AlertPriorityQueue()
        
        # Initialize GEE
        try:
            initialize_gee()
            self.gee_initialized = True
        except Exception as e:
            print(f"[WARNING] GEE initialization failed: {e}")
            self.gee_initialized = False
        
        print("[INFO] DetectionService initialized")
    
    def run_detection(
        self,
        aoi: Optional[Dict[str, Any]] = None,
        baseline_start: Optional[str] = None,
        baseline_end: Optional[str] = None,
        recent_start: Optional[str] = None,
        recent_end: Optional[str] = None,
        min_area_sqm: int = 1000,
        auto_store: bool = True
    ) -> Dict[str, Any]:
        """
        Run complete deforestation detection pipeline.
        
        Args:
            aoi: Area of interest (GeoJSON geometry or None for default)
            baseline_start: Baseline period start (YYYY-MM-DD)
            baseline_end: Baseline period end (YYYY-MM-DD)
            recent_start: Recent period start (YYYY-MM-DD)
            recent_end: Recent period end (YYYY-MM-DD)
            min_area_sqm: Minimum patch area in square meters
            auto_store: Automatically store incidents in DSA structures
            
        Returns:
            Detection results dictionary
        """
        try:
            if not self.gee_initialized:
                return {
                    'status': 'error',
                    'message': 'GEE not initialized',
                    'incidents': []
                }
            
            print("[INFO] Starting deforestation detection pipeline...")
            
            # Set default dates if not provided
            if not recent_end:
                recent_end = datetime.now().strftime('%Y-%m-%d')
            
            if not recent_start:
                recent_start = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d')
            
            if not baseline_end:
                baseline_end = recent_start
            
            if not baseline_start:
                baseline_start = (datetime.strptime(baseline_end, '%Y-%m-%d') - 
                                 timedelta(days=365)).strftime('%Y-%m-%d')
            
            # Default AOI (Amazon region)
            if not aoi:
                aoi = ee.Geometry.Rectangle([-63.0, -10.0, -54.0, -2.0])
            else:
                # Convert GeoJSON to ee.Geometry
                if isinstance(aoi, dict):
                    if 'coordinates' in aoi:
                        aoi = ee.Geometry(aoi)
                    else:
                        aoi = ee.Geometry.Rectangle(aoi.get('bbox', [-63.0, -10.0, -54.0, -2.0]))
            
            print(f"[INFO] Detection parameters:")
            print(f"  Baseline: {baseline_start} to {baseline_end}")
            print(f"  Recent: {recent_start} to {recent_end}")
            print(f"  Min area: {min_area_sqm} sqm")
            
            # Run detection
            detection_result = detect_deforestation(
                baseline_start=baseline_start,
                baseline_end=baseline_end,
                recent_start=recent_start,
                recent_end=recent_end,
                region=aoi,
                min_area_sqm=min_area_sqm
            )
            
            if not detection_result:
                return {
                    'status': 'error',
                    'message': 'Detection failed or no data available',
                    'incidents': []
                }
            
            # Extract incidents
            print("[INFO] Extracting incidents...")
            incidents_list = extract_incidents(
                loss_mask=detection_result['loss_mask'],
                region=aoi,
                detection_result=detection_result,
                min_area_sqm=min_area_sqm
            )
            
            print(f"[INFO] Extracted {len(incidents_list)} incidents")
            
            # Validate incidents
            valid_incidents = []
            validation_errors = []
            
            for inc_data in incidents_list:
                try:
                    incident = Incident.from_dict(inc_data)
                    is_valid, errors = IncidentValidator.validate(incident)
                    
                    if is_valid:
                        valid_incidents.append(incident)
                    else:
                        validation_errors.append({
                            'incident_id': incident.id,
                            'errors': errors
                        })
                except Exception as e:
                    validation_errors.append({
                        'incident_id': inc_data.get('id', 'unknown'),
                        'errors': [str(e)]
                    })
            
            print(f"[INFO] Validated {len(valid_incidents)}/{len(incidents_list)} incidents")
            
            # Store in DSA structures if requested
            if auto_store and valid_incidents:
                stored_count = self.store_incidents(valid_incidents)
                print(f"[INFO] Stored {stored_count} incidents in DSA structures")
            
            return {
                'status': 'success',
                'detection_info': {
                    'baseline_period': f"{baseline_start} to {baseline_end}",
                    'recent_period': f"{recent_start} to {recent_end}",
                    'total_area_lost_hectares': detection_result.get('loss_area_hectares', 0)
                },
                'incidents': [inc.to_dict() for inc in valid_incidents],
                'total_incidents': len(valid_incidents),
                'validation_errors': validation_errors if validation_errors else None
            }
            
        except Exception as e:
            print(f"[ERROR] Detection pipeline failed: {e}")
            import traceback
            traceback.print_exc()
            return {
                'status': 'error',
                'message': str(e),
                'incidents': []
            }
    
    def run_rapid_detection(
        self,
        aoi: Optional[Dict[str, Any]] = None,
        lookback_months: int = 6,
        threshold_hectares: float = 10,
        auto_store: bool = True
    ) -> Dict[str, Any]:
        """
        Run rapid deforestation detection (recent activity).
        
        Args:
            aoi: Area of interest
            lookback_months: Months to look back
            threshold_hectares: Minimum area to flag
            auto_store: Auto-store in DSA
            
        Returns:
            Detection results
        """
        try:
            if not self.gee_initialized:
                return {
                    'status': 'error',
                    'message': 'GEE not initialized',
                    'incidents': []
                }
            
            print(f"[INFO] Running rapid detection (last {lookback_months} months)...")
            
            # Default AOI
            if not aoi:
                aoi = ee.Geometry.Rectangle([-63.0, -10.0, -54.0, -2.0])
            else:
                if isinstance(aoi, dict) and 'coordinates' in aoi:
                    aoi = ee.Geometry(aoi)
            
            # Run rapid detection
            result = detect_rapid_deforestation(
                region=aoi,
                lookback_months=lookback_months,
                threshold_hectares=threshold_hectares
            )
            
            if not result:
                return {
                    'status': 'error',
                    'message': 'Rapid detection failed',
                    'incidents': []
                }
            
            # Extract incidents
            incidents_list = extract_incidents(
                loss_mask=result['loss_mask'],
                region=aoi,
                detection_result=result
            )
            
            # Convert to Incident objects
            incidents = [Incident.from_dict(inc) for inc in incidents_list]
            
            # Store if requested
            if auto_store and incidents:
                self.store_incidents(incidents)
            
            return {
                'status': 'success',
                'severity': result.get('severity', 'UNKNOWN'),
                'is_rapid': result.get('is_rapid', False),
                'total_area_lost_hectares': result.get('loss_area_hectares', 0),
                'incidents': [inc.to_dict() for inc in incidents],
                'total_incidents': len(incidents)
            }
            
        except Exception as e:
            print(f"[ERROR] Rapid detection failed: {e}")
            return {
                'status': 'error',
                'message': str(e),
                'incidents': []
            }
    
    def store_incidents(self, incidents: List[Incident]) -> int:
        """
        Store incidents in all DSA structures.
        
        Args:
            incidents: List of Incident objects
            
        Returns:
            Number of incidents stored
        """
        try:
            count = 0
            
            for incident in incidents:
                incident_dict = incident.to_dict()
                
                # Store in R-Tree
                if self.rtree.insert(incident_dict):
                    count += 1
                
                # Store in Temporal Index
                self.temporal_index.insert_incident(incident_dict)
                
                # Add to Alert Queue
                self.alert_queue.enqueue(incident_dict)
            
            # Build/update graph
            if count > 0:
                all_incidents = self.rtree.get_all()
                self.graph.build_graph(all_incidents)
            
            print(f"[INFO] Stored {count} incidents across all data structures")
            return count
            
        except Exception as e:
            print(f"[ERROR] Failed to store incidents: {e}")
            return 0
    
    def detect_for_region(
        self,
        region_name: str,
        bbox: Tuple[float, float, float, float],
        **kwargs
    ) -> Dict[str, Any]:
        """
        Run detection for a named region.
        
        Args:
            region_name: Name of region (for metadata)
            bbox: Bounding box (minx, miny, maxx, maxy)
            **kwargs: Additional arguments for run_detection
            
        Returns:
            Detection results
        """
        try:
            # Create AOI from bbox
            aoi = ee.Geometry.Rectangle(list(bbox))
            
            # Run detection
            result = self.run_detection(aoi=aoi, **kwargs)
            
            # Add region info to incidents
            if result['status'] == 'success':
                for incident in result['incidents']:
                    if 'properties' not in incident:
                        incident['properties'] = {}
                    incident['properties']['region'] = region_name
            
            return result
            
        except Exception as e:
            print(f"[ERROR] Region detection failed: {e}")
            return {
                'status': 'error',
                'message': str(e),
                'incidents': []
            }
    
    def detect_batch_regions(
        self,
        regions: Dict[str, Tuple[float, float, float, float]],
        **kwargs
    ) -> Dict[str, Dict[str, Any]]:
        """
        Run detection for multiple regions.
        
        Args:
            regions: {region_name: (minx, miny, maxx, maxy)}
            **kwargs: Additional arguments for run_detection
            
        Returns:
            {region_name: detection_results}
        """
        results = {}
        
        for region_name, bbox in regions.items():
            print(f"\n[INFO] Processing region: {region_name}")
            result = self.detect_for_region(region_name, bbox, **kwargs)
            results[region_name] = result
        
        # Summary
        total_incidents = sum(
            r.get('total_incidents', 0) for r in results.values()
        )
        print(f"\n[INFO] Batch detection complete: {total_incidents} total incidents across {len(regions)} regions")
        
        return results
    
    def export_results(
        self,
        output_path: str = 'detection_results.geojson',
        incidents: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """
        Export detection results to GeoJSON file.
        
        Args:
            output_path: Output file path
            incidents: Incident list (or use all from R-Tree)
            
        Returns:
            Success status
        """
        try:
            if incidents is None:
                incidents = self.rtree.get_all()
            
            return export_incidents_geojson(incidents, output_path)
            
        except Exception as e:
            print(f"[ERROR] Export failed: {e}")
            return False
    
    def get_detection_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about detected incidents.
        
        Returns:
            Statistics dictionary
        """
        try:
            rtree_stats = self.rtree.get_statistics()
            temporal_stats = self.temporal_index.get_statistics()
            graph_stats = self.graph.get_statistics()
            alert_stats = self.alert_queue.get_statistics()
            
            return {
                'spatial_index': rtree_stats,
                'temporal_index': temporal_stats,
                'spread_graph': graph_stats,
                'alert_queue': alert_stats,
                'summary': {
                    'total_incidents': rtree_stats.get('total_incidents', 0),
                    'total_area_lost_hectares': rtree_stats.get('total_area_hectares', 0),
                    'date_range': temporal_stats.get('time_bounds'),
                    'clusters_detected': graph_stats.get('num_clusters', 0)
                }
            }
            
        except Exception as e:
            print(f"[ERROR] Statistics calculation failed: {e}")
            return {}
    
    def clear_all_data(self):
        """Clear all stored incidents from data structures."""
        self.rtree.clear()
        self.temporal_index.clear()
        self.graph.clear()
        self.alert_queue.clear()
        print("[INFO] All detection data cleared")