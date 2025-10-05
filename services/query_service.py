"""
query_service.py
----------------
Service for querying deforestation incidents across multiple DSA structures.
Provides unified interface for spatial, temporal, and combined queries.
"""

from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime, timedelta
from models.incident import Incident
from data_structures.rtree import DeforestationRTree
from data_structures.interval_tree import TemporalIndex
from data_structures.graph import SpreadGraph
from data_structures.priority_queue import AlertPriorityQueue
from data_structures.trie import RegionTrie


class QueryService:
    """
    Unified query interface for deforestation data.
    Coordinates queries across spatial, temporal, and graph structures.
    """
    
    def __init__(
        self,
        rtree: Optional[DeforestationRTree] = None,
        temporal_index: Optional[TemporalIndex] = None,
        graph: Optional[SpreadGraph] = None,
        alert_queue: Optional[AlertPriorityQueue] = None,
        region_trie: Optional[RegionTrie] = None
    ):
        """
        Initialize query service.
        
        Args:
            rtree: Spatial index
            temporal_index: Temporal index
            graph: Spread graph
            alert_queue: Alert priority queue
            region_trie: Region search trie
        """
        self.rtree = rtree or DeforestationRTree()
        self.temporal_index = temporal_index or TemporalIndex()
        self.graph = graph or SpreadGraph()
        self.alert_queue = alert_queue or AlertPriorityQueue()
        self.region_trie = region_trie or RegionTrie()
        
        print("[INFO] QueryService initialized")
    
    def query_by_bbox(
        self,
        bbox: Tuple[float, float, float, float]
    ) -> List[Dict[str, Any]]:
        """
        Query incidents within bounding box.
        
        Args:
            bbox: (minx, miny, maxx, maxy)
        
        Returns:
            List of incidents
        """
        try:
            incidents = self.rtree.query_bbox(bbox)
            print(f"[INFO] Bbox query returned {len(incidents)} incidents")
            return incidents
        except Exception as e:
            print(f"[ERROR] Bbox query failed: {e}")
            return []
    
    def query_by_point(
        self,
        lon: float,
        lat: float,
        radius_km: float = 10.0
    ) -> List[Dict[str, Any]]:
        """
        Query incidents near a point.
        
        Args:
            lon: Longitude
            lat: Latitude
            radius_km: Search radius in kilometers
        
        Returns:
            List of incidents with distances
        """
        try:
            incidents = self.rtree.query_point(lon, lat, radius_km)
            print(f"[INFO] Point query returned {len(incidents)} incidents within {radius_km}km")
            return incidents
        except Exception as e:
            print(f"[ERROR] Point query failed: {e}")
            return []
    
    def query_by_date_range(
        self,
        start_date: str,
        end_date: str
    ) -> List[Dict[str, Any]]:
        """
        Query incidents within date range.
        
        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
        
        Returns:
            List of incidents
        """
        try:
            incidents = self.temporal_index.query_incidents(start_date, end_date)
            print(f"[INFO] Date range query returned {len(incidents)} incidents")
            return incidents
        except Exception as e:
            print(f"[ERROR] Date range query failed: {e}")
            return []
    
    def query_recent(self, days: int = 30) -> List[Dict[str, Any]]:
        """
        Query incidents from last N days.
        
        Args:
            days: Number of days to look back
        
        Returns:
            List of recent incidents
        """
        try:
            incident_ids = self.temporal_index.query_recent(days)
            incidents = [self.temporal_index.get_by_id(iid) for iid in incident_ids]
            incidents = [inc for inc in incidents if inc is not None]
            print(f"[INFO] Recent query (last {days} days) returned {len(incidents)} incidents")
            return incidents
        except Exception as e:
            print(f"[ERROR] Recent query failed: {e}")
            return []
    
    def query_combined(
        self,
        bbox: Optional[Tuple[float, float, float, float]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        min_severity: Optional[int] = None,
        min_area: Optional[float] = None,
        region_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Combined query with multiple filters.
        Uses intersection of results from different indices.
        
        Args:
            bbox: Bounding box filter
            start_date: Start date filter
            end_date: End date filter
            min_severity: Minimum severity (1-5)
            min_area: Minimum area in hectares
            region_name: Region name filter
        
        Returns:
            Filtered incidents
        """
        try:
            print("[INFO] Running combined query...")
            
            # Start with all incidents or spatial subset
            if bbox:
                candidates = set(inc['id'] for inc in self.rtree.query_bbox(bbox))
                print(f"[INFO] Spatial filter: {len(candidates)} candidates")
            else:
                candidates = set(inc['id'] for inc in self.rtree.get_all())
                print(f"[INFO] No spatial filter: {len(candidates)} total incidents")
            
            # Apply temporal filter
            if start_date and end_date:
                temporal_ids = set(self.temporal_index.query(start_date, end_date))
                candidates = candidates.intersection(temporal_ids)
                print(f"[INFO] After temporal filter: {len(candidates)} incidents")
            
            # Retrieve full incident data
            incidents = []
            for inc_id in candidates:
                incident = self.rtree.get_by_id(inc_id)
                if incident:
                    incidents.append(incident)
            
            # Apply attribute filters
            if min_severity is not None:
                incidents = [
                    inc for inc in incidents
                    if inc.get('properties', {}).get('severity', 0) >= min_severity
                ]
                print(f"[INFO] After severity filter: {len(incidents)} incidents")
            
            if min_area is not None:
                incidents = [
                    inc for inc in incidents
                    if inc.get('properties', {}).get('area_hectares', 0) >= min_area
                ]
                print(f"[INFO] After area filter: {len(incidents)} incidents")
            
            if region_name:
                region_lower = region_name.lower()
                incidents = [
                    inc for inc in incidents
                    if region_lower in inc.get('properties', {}).get('region', '').lower()
                ]
                print(f"[INFO] After region filter: {len(incidents)} incidents")
            
            print(f"[INFO] Combined query returned {len(incidents)} incidents")
            return incidents
            
        except Exception as e:
            print(f"[ERROR] Combined query failed: {e}")
            return []
    
    def query_nearest(
        self,
        lon: float,
        lat: float,
        k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Find K nearest incidents to a point.
        
        Args:
            lon: Longitude
            lat: Latitude
            k: Number of nearest neighbors
        
        Returns:
            List of incidents with distances
        """
        try:
            results = self.rtree.nearest(lon, lat, k)
            print(f"[INFO] K-NN query returned {len(results)} nearest incidents")
            return results
        except Exception as e:
            print(f"[ERROR] K-NN query failed: {e}")
            return []
    
    def query_by_region(self, region_name: str) -> List[Dict[str, Any]]:
        """
        Query incidents in a specific region.
        
        Args:
            region_name: Region name (supports prefix matching)
        
        Returns:
            List of incidents
        """
        try:
            # Search region in trie
            region_data = self.region_trie.search(region_name)
            
            if not region_data:
                # Try prefix search
                matches = self.region_trie.starts_with(region_name)
                if matches:
                    print(f"[INFO] Found {len(matches)} matching regions")
                    # Get incidents from all matching regions
                    all_incidents = []
                    for region, _ in matches:
                        region_incidents = self._get_incidents_by_region_name(region)
                        all_incidents.extend(region_incidents)
                    return all_incidents
                else:
                    print(f"[WARNING] Region '{region_name}' not found")
                    return []
            else:
                return self._get_incidents_by_region_name(region_name)
                
        except Exception as e:
            print(f"[ERROR] Region query failed: {e}")
            return []
    
    def _get_incidents_by_region_name(self, region_name: str) -> List[Dict[str, Any]]:
        """Helper to get incidents for exact region name."""
        all_incidents = self.rtree.get_all()
        region_lower = region_name.lower()
        return [
            inc for inc in all_incidents
            if region_lower in inc.get('properties', {}).get('region', '').lower()
        ]
    
    def query_clusters(
        self,
        min_cluster_size: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Get deforestation clusters using graph analysis.
        
        Args:
            min_cluster_size: Minimum incidents per cluster
        
        Returns:
            List of cluster information
        """
        try:
            clusters = self.graph.find_clusters_dfs()
            
            cluster_info = []
            for i, cluster_ids in enumerate(clusters):
                if len(cluster_ids) >= min_cluster_size:
                    info = self.graph.get_cluster_info(cluster_ids)
                    info['cluster_id'] = i
                    cluster_info.append(info)
            
            print(f"[INFO] Found {len(cluster_info)} clusters (min size: {min_cluster_size})")
            return cluster_info
            
        except Exception as e:
            print(f"[ERROR] Cluster query failed: {e}")
            return []
    
    def query_spread_patterns(
        self,
        min_cluster_size: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Detect deforestation spread patterns.
        
        Args:
            min_cluster_size: Minimum cluster size
        
        Returns:
            List of detected patterns
        """
        try:
            patterns = self.graph.detect_spread_patterns(min_cluster_size)
            print(f"[INFO] Detected {len(patterns)} spread patterns")
            return patterns
        except Exception as e:
            print(f"[ERROR] Pattern detection failed: {e}")
            return []
    
    def query_top_alerts(self, n: int = 10) -> List[Dict[str, Any]]:
        """
        Get top N priority alerts.
        
        Args:
            n: Number of alerts to retrieve
        
        Returns:
            List of high-priority incidents
        """
        try:
            alerts = self.alert_queue.get_top_n(n, remove=False)
            print(f"[INFO] Retrieved top {len(alerts)} alerts")
            return alerts
        except Exception as e:
            print(f"[ERROR] Alert query failed: {e}")
            return []
    
    def query_critical_alerts(self) -> List[Dict[str, Any]]:
        """
        Get all critical severity incidents.
        
        Returns:
            List of critical incidents
        """
        try:
            critical = self.alert_queue.get_critical_alerts()
            print(f"[INFO] Found {len(critical)} critical alerts")
            return critical
        except Exception as e:
            print(f"[ERROR] Critical alert query failed: {e}")
            return []
    
    def query_by_severity(self, min_severity: int) -> List[Dict[str, Any]]:
        """
        Query incidents by minimum severity.
        
        Args:
            min_severity: Minimum severity (1-5)
        
        Returns:
            Filtered incidents
        """
        try:
            all_incidents = self.rtree.get_all()
            filtered = [
                inc for inc in all_incidents
                if inc.get('properties', {}).get('severity', 0) >= min_severity
            ]
            print(f"[INFO] Found {len(filtered)} incidents with severity >= {min_severity}")
            return filtered
        except Exception as e:
            print(f"[ERROR] Severity query failed: {e}")
            return []
    
    def search_regions(self, prefix: str, max_results: int = 10) -> List[str]:
        """
        Autocomplete search for region names.
        
        Args:
            prefix: Search prefix
            max_results: Maximum results to return
        
        Returns:
            List of matching region names
        """
        try:
            suggestions = self.region_trie.autocomplete(prefix, max_results)
            print(f"[INFO] Found {len(suggestions)} region suggestions for '{prefix}'")
            return suggestions
        except Exception as e:
            print(f"[ERROR] Region search failed: {e}")
            return []
    
    def get_incident_by_id(self, incident_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve specific incident by ID.
        
        Args:
            incident_id: Incident ID
        
        Returns:
            Incident data or None
        """
        return self.rtree.get_by_id(incident_id)
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get overall query statistics.
        
        Returns:
            Statistics dictionary
        """
        try:
            return {
                'spatial_index': self.rtree.get_statistics(),
                'temporal_index': self.temporal_index.get_statistics(),
                'graph': self.graph.get_statistics(),
                'alert_queue': self.alert_queue.get_statistics(),
                'region_trie': self.region_trie.get_statistics()
            }
        except Exception as e:
            print(f"[ERROR] Statistics retrieval failed: {e}")
            return {}
    
    def export_query_results(
        self,
        incidents: List[Dict[str, Any]],
        output_path: str = 'query_results.json'
    ) -> bool:
        """
        Export query results to file.
        
        Args:
            incidents: List of incidents to export
            output_path: Output file path
        
        Returns:
            Success status
        """
        try:
            import json
            
            export_data = {
                'type': 'FeatureCollection',
                'features': incidents,
                'metadata': {
                    'total_incidents': len(incidents),
                    'query_timestamp': datetime.now().isoformat(),
                    'statistics': self._calculate_query_stats(incidents)
                }
            }
            
            with open(output_path, 'w') as f:
                json.dump(export_data, f, indent=2)
            
            print(f"[INFO] Exported {len(incidents)} incidents to {output_path}")
            return True
            
        except Exception as e:
            print(f"[ERROR] Export failed: {e}")
            return False
    
    def _calculate_query_stats(self, incidents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate statistics for query results."""
        if not incidents:
            return {}
        
        total_area = sum(
            inc.get('properties', {}).get('area_hectares', 0)
            for inc in incidents
        )
        
        severities = [
            inc.get('properties', {}).get('severity', 0)
            for inc in incidents
        ]
        
        severity_dist = {i: severities.count(i) for i in range(1, 6)}
        
        return {
            'total_incidents': len(incidents),
            'total_area_hectares': round(total_area, 2),
            'avg_area_hectares': round(total_area / len(incidents), 2),
            'severity_distribution': severity_dist,
            'avg_severity': round(sum(severities) / len(severities), 2)
        }