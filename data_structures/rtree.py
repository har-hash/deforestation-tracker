"""
rtree.py
--------
R-Tree spatial index for efficient geographic queries on deforestation incidents.
Enables fast bounding box queries, nearest neighbor searches, and spatial joins.
"""

from rtree import index
from shapely.geometry import shape, mapping, Point, Polygon, box
import uuid
import json

class DeforestationRTree:
    """
    R-Tree spatial index wrapper for deforestation incidents.
    Uses rtree library for efficient 2D spatial indexing.
    """
    
    def __init__(self):
        """Initialize empty R-Tree index and metadata storage."""
        # Create R-Tree index with custom properties
        p = index.Property()
        p.dimension = 2
        p.variant = index.RT_Star  # Use R*-Tree variant for better performance
        
        self.idx = index.Index(properties=p)
        self.meta = {}  # Store full incident data: {id: incident_dict}
        self.id_to_int = {}  # Map string IDs to integer IDs for rtree
        self.int_to_id = {}  # Reverse mapping
        self.next_int_id = 0
        
        print("[INFO] R-Tree spatial index initialized")
    
    def _get_int_id(self, incident_id):
        """
        Get or create integer ID for string incident ID.
        rtree requires integer IDs internally.
        
        Args:
            incident_id (str): String incident ID
            
        Returns:
            int: Integer ID for rtree
        """
        if incident_id not in self.id_to_int:
            self.id_to_int[incident_id] = self.next_int_id
            self.int_to_id[self.next_int_id] = incident_id
            self.next_int_id += 1
        
        return self.id_to_int[incident_id]
    
    def insert(self, incident):
        """
        Insert incident into R-Tree index.
        
        Args:
            incident (dict): Incident with 'geometry' and 'properties'
            
        Returns:
            str: Incident ID
        """
        try:
            # Extract or generate ID
            incident_id = incident.get('id') or incident.get('properties', {}).get('id')
            if not incident_id:
                incident_id = str(uuid.uuid4())
                incident['id'] = incident_id
                if 'properties' in incident:
                    incident['properties']['id'] = incident_id
            
            # Get geometry and calculate bounding box
            geom = incident.get('geometry')
            if not geom:
                print(f"[WARNING] No geometry for incident {incident_id}")
                return None
            
            # Convert to shapely and get bounds
            try:
                poly = shape(geom)
                bbox = poly.bounds  # (minx, miny, maxx, maxy)
            except Exception as e:
                print(f"[ERROR] Invalid geometry for {incident_id}: {e}")
                return None
            
            # Get integer ID for rtree
            int_id = self._get_int_id(incident_id)
            
            # Insert into R-Tree (requires format: minx, miny, maxx, maxy)
            self.idx.insert(int_id, bbox)
            
            # Store full metadata
            self.meta[incident_id] = incident
            
            return incident_id
            
        except Exception as e:
            print(f"[ERROR] Failed to insert incident: {e}")
            return None
    
    def insert_bulk(self, incidents):
        """
        Insert multiple incidents efficiently.
        
        Args:
            incidents (list): List of incident dictionaries
            
        Returns:
            int: Number of successfully inserted incidents
        """
        count = 0
        for incident in incidents:
            if self.insert(incident):
                count += 1
        
        print(f"[INFO] Bulk inserted {count}/{len(incidents)} incidents")
        return count
    
    def query_bbox(self, bbox):
        """
        Query incidents within bounding box.
        
        Args:
            bbox (tuple): (minx, miny, maxx, maxy)
            
        Returns:
            list: List of incidents within bbox
        """
        try:
            # Query R-Tree for intersecting integer IDs
            int_ids = list(self.idx.intersection(bbox))
            
            # Convert back to string IDs and retrieve incidents
            results = []
            for int_id in int_ids:
                incident_id = self.int_to_id.get(int_id)
                if incident_id and incident_id in self.meta:
                    results.append(self.meta[incident_id])
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Bbox query failed: {e}")
            return []
    
    def query_point(self, lon, lat, radius_km=None):
        """
        Query incidents at or near a point.
        
        Args:
            lon (float): Longitude
            lat (float): Latitude
            radius_km (float): Search radius in kilometers (optional)
            
        Returns:
            list: List of incidents
        """
        try:
            if radius_km:
                # Convert km to degrees (approximate)
                # 1 degree ≈ 111 km at equator
                radius_deg = radius_km / 111.0
                
                # Create bounding box around point
                bbox = (
                    lon - radius_deg,
                    lat - radius_deg,
                    lon + radius_deg,
                    lat + radius_deg
                )
                
                candidates = self.query_bbox(bbox)
                
                # Filter by actual distance
                point = Point(lon, lat)
                results = []
                
                for incident in candidates:
                    try:
                        geom = shape(incident['geometry'])
                        # Check if point is within polygon or close to it
                        if geom.contains(point) or geom.distance(point) * 111 <= radius_km:
                            results.append(incident)
                    except:
                        continue
                
                return results
            else:
                # Just check intersection at point
                bbox = (lon, lat, lon, lat)
                return self.query_bbox(bbox)
                
        except Exception as e:
            print(f"[ERROR] Point query failed: {e}")
            return []
    
    def nearest(self, lon, lat, k=5):
        """
        Find k nearest incidents to a point.
        
        Args:
            lon (float): Longitude
            lat (float): Latitude
            k (int): Number of nearest neighbors
            
        Returns:
            list: List of k nearest incidents with distances
        """
        try:
            # Query rtree for nearest integer IDs
            point = (lon, lat, lon, lat)  # Point as bbox
            int_ids = list(self.idx.nearest(point, num_results=k))
            
            # Convert to incidents and calculate actual distances
            results = []
            query_point = Point(lon, lat)
            
            for int_id in int_ids:
                incident_id = self.int_to_id.get(int_id)
                if incident_id and incident_id in self.meta:
                    incident = self.meta[incident_id]
                    
                    try:
                        geom = shape(incident['geometry'])
                        # Distance in degrees (approximate)
                        distance_deg = geom.distance(query_point)
                        distance_km = distance_deg * 111.0  # Convert to km
                        
                        results.append({
                            'incident': incident,
                            'distance_km': round(distance_km, 2)
                        })
                    except:
                        continue
            
            # Sort by distance
            results.sort(key=lambda x: x['distance_km'])
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Nearest query failed: {e}")
            return []
    
    def query_polygon(self, polygon_coords):
        """
        Query incidents within a polygon.
        
        Args:
            polygon_coords (list): List of [lon, lat] coordinates
            
        Returns:
            list: Incidents within polygon
        """
        try:
            # Create shapely polygon
            poly = Polygon(polygon_coords)
            bbox = poly.bounds
            
            # Get candidates from bbox
            candidates = self.query_bbox(bbox)
            
            # Filter by actual polygon intersection
            results = []
            for incident in candidates:
                try:
                    geom = shape(incident['geometry'])
                    if geom.intersects(poly):
                        results.append(incident)
                except:
                    continue
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Polygon query failed: {e}")
            return []
    
    def delete(self, incident_id):
        """
        Remove incident from index.
        
        Args:
            incident_id (str): Incident ID to delete
            
        Returns:
            bool: Success status
        """
        try:
            if incident_id not in self.meta:
                return False
            
            # Get integer ID
            int_id = self.id_to_int.get(incident_id)
            if int_id is None:
                return False
            
            # Get bbox for deletion
            incident = self.meta[incident_id]
            geom = shape(incident['geometry'])
            bbox = geom.bounds
            
            # Delete from rtree
            self.idx.delete(int_id, bbox)
            
            # Remove metadata
            del self.meta[incident_id]
            del self.int_to_id[int_id]
            del self.id_to_int[incident_id]
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to delete incident: {e}")
            return False
    
    def get_by_id(self, incident_id):
        """
        Retrieve incident by ID.
        
        Args:
            incident_id (str): Incident ID
            
        Returns:
            dict: Incident data or None
        """
        return self.meta.get(incident_id)
    
    def get_all(self):
        """
        Get all incidents in index.
        
        Returns:
            list: All incidents
        """
        return list(self.meta.values())
    
    def count(self):
        """
        Get total number of incidents.
        
        Returns:
            int: Incident count
        """
        return len(self.meta)
    
    def get_bounds(self):
        """
        Get bounding box of all incidents.
        
        Returns:
            tuple: (minx, miny, maxx, maxy) or None if empty
        """
        try:
            if not self.meta:
                return None
            
            bounds = self.idx.get_bounds()
            return bounds
            
        except Exception as e:
            print(f"[ERROR] Failed to get bounds: {e}")
            return None
    
    def clear(self):
        """Clear all data from index."""
        # Reinitialize
        self.__init__()
        print("[INFO] R-Tree cleared")
    
    def export_geojson(self, output_path='rtree_export.geojson'):
        """
        Export all incidents to GeoJSON file.
        
        Args:
            output_path (str): Output file path
            
        Returns:
            bool: Success status
        """
        try:
            geojson = {
                'type': 'FeatureCollection',
                'features': list(self.meta.values()),
                'metadata': {
                    'total_incidents': len(self.meta),
                    'bounds': self.get_bounds()
                }
            }
            
            with open(output_path, 'w') as f:
                json.dump(geojson, f, indent=2)
            
            print(f"[INFO] Exported {len(self.meta)} incidents to {output_path}")
            return True
            
        except Exception as e:
            print(f"[ERROR] Export failed: {e}")
            return False
    
    def get_statistics(self):
        """
        Get index statistics.
        
        Returns:
            dict: Statistics about the index
        """
        total_area = sum(
            inc.get('properties', {}).get('area_hectares', 0) 
            for inc in self.meta.values()
        )
        
        severity_counts = {}
        for inc in self.meta.values():
            severity = inc.get('properties', {}).get('severity', 0)
            severity_counts[severity] = severity_counts.get(severity, 0) + 1
        
        return {
            'total_incidents': len(self.meta),
            'total_area_hectares': round(total_area, 2),
            'bounds': self.get_bounds(),
            'severity_distribution': severity_counts
        }