"""
graph.py
--------
Graph structure for analyzing deforestation spread patterns.
Models spatial relationships between incidents to detect:
- Connected deforestation clusters
- Spread patterns and corridors
- Illegal logging routes
- High-risk expansion zones
"""

from collections import defaultdict, deque
import math
from shapely.geometry import shape, Point
from datetime import datetime
import heapq

class SpreadGraph:
    """
    Graph representation of deforestation incidents.
    Nodes = incidents, Edges = spatial/temporal proximity.
    """
    
    def __init__(self, max_distance_km=10, max_time_days=180):
        """
        Initialize graph with connectivity thresholds.
        
        Args:
            max_distance_km (float): Max distance to connect incidents (km)
            max_time_days (int): Max time difference to connect incidents (days)
        """
        self.adjacency = defaultdict(set)  # {node_id: set(neighbor_ids)}
        self.nodes = {}  # {node_id: incident_data}
        self.edges = {}  # {(id1, id2): edge_weight}
        self.max_distance_km = max_distance_km
        self.max_time_days = max_time_days
        
        print(f"[INFO] SpreadGraph initialized (max_dist={max_distance_km}km, max_time={max_time_days}days)")
    
    def add_node(self, incident):
        """
        Add incident as graph node.
        
        Args:
            incident (dict): Incident with id, geometry, properties
            
        Returns:
            str: Node ID
        """
        try:
            node_id = incident.get('id') or incident.get('properties', {}).get('id')
            if not node_id:
                print("[WARNING] Incident missing ID")
                return None
            
            # Store node data
            self.nodes[node_id] = incident
            
            # Initialize adjacency list if needed
            if node_id not in self.adjacency:
                self.adjacency[node_id] = set()
            
            return node_id
            
        except Exception as e:
            print(f"[ERROR] Failed to add node: {e}")
            return None
    
    def _calculate_distance(self, incident1, incident2):
        """
        Calculate distance between two incidents (km).
        Uses centroids for approximation.
        
        Args:
            incident1 (dict): First incident
            incident2 (dict): Second incident
            
        Returns:
            float: Distance in kilometers
        """
        try:
            # Get centroids
            props1 = incident1.get('properties', {})
            props2 = incident2.get('properties', {})
            
            # Try to get pre-calculated centroids
            if 'centroid' in props1 and 'centroid' in props2:
                lon1 = props1['centroid']['lon']
                lat1 = props1['centroid']['lat']
                lon2 = props2['centroid']['lon']
                lat2 = props2['centroid']['lat']
            else:
                # Calculate from geometry
                geom1 = shape(incident1['geometry'])
                geom2 = shape(incident2['geometry'])
                
                centroid1 = geom1.centroid
                centroid2 = geom2.centroid
                
                lon1, lat1 = centroid1.x, centroid1.y
                lon2, lat2 = centroid2.x, centroid2.y
            
            # Haversine formula for great circle distance
            R = 6371  # Earth radius in km
            
            lat1_rad = math.radians(lat1)
            lat2_rad = math.radians(lat2)
            dlat = math.radians(lat2 - lat1)
            dlon = math.radians(lon2 - lon1)
            
            a = (math.sin(dlat/2) ** 2 + 
                 math.cos(lat1_rad) * math.cos(lat2_rad) * 
                 math.sin(dlon/2) ** 2)
            c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
            distance = R * c
            
            return distance
            
        except Exception as e:
            print(f"[ERROR] Distance calculation failed: {e}")
            return float('inf')
    
    def _calculate_time_diff(self, incident1, incident2):
        """
        Calculate time difference between incidents (days).
        
        Args:
            incident1 (dict): First incident
            incident2 (dict): Second incident
            
        Returns:
            float: Time difference in days
        """
        try:
            date1 = incident1.get('properties', {}).get('date_detected')
            date2 = incident2.get('properties', {}).get('date_detected')
            
            if not date1 or not date2:
                return float('inf')
            
            dt1 = datetime.fromisoformat(str(date1).replace('Z', '+00:00'))
            dt2 = datetime.fromisoformat(str(date2).replace('Z', '+00:00'))
            
            diff_days = abs((dt2 - dt1).days)
            return diff_days
            
        except Exception as e:
            print(f"[ERROR] Time diff calculation failed: {e}")
            return float('inf')
    
    def _calculate_edge_weight(self, incident1, incident2):
        """
        Calculate edge weight combining distance and time.
        Lower weight = stronger connection.
        
        Args:
            incident1 (dict): First incident
            incident2 (dict): Second incident
            
        Returns:
            float: Edge weight
        """
        distance = self._calculate_distance(incident1, incident2)
        time_diff = self._calculate_time_diff(incident1, incident2)
        
        # Normalized weight: distance (0-1) + time (0-1)
        dist_weight = distance / self.max_distance_km
        time_weight = time_diff / self.max_time_days
        
        # Combined weight (can adjust ratios)
        weight = 0.6 * dist_weight + 0.4 * time_weight
        
        return weight
    
    def add_edge(self, node_id1, node_id2, weight=None):
        """
        Add edge between two nodes.
        
        Args:
            node_id1 (str): First node ID
            node_id2 (str): Second node ID
            weight (float): Edge weight (optional, will calculate if None)
            
        Returns:
            bool: Success status
        """
        try:
            if node_id1 not in self.nodes or node_id2 not in self.nodes:
                return False
            
            # Calculate weight if not provided
            if weight is None:
                weight = self._calculate_edge_weight(
                    self.nodes[node_id1],
                    self.nodes[node_id2]
                )
            
            # Add bidirectional edge
            self.adjacency[node_id1].add(node_id2)
            self.adjacency[node_id2].add(node_id1)
            
            # Store edge weight (use sorted tuple as key for consistency)
            edge_key = tuple(sorted([node_id1, node_id2]))
            self.edges[edge_key] = weight
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to add edge: {e}")
            return False
    
    def build_graph(self, incidents):
        """
        Build graph from list of incidents.
        Automatically connects nearby incidents based on thresholds.
        
        Args:
            incidents (list): List of incident dictionaries
            
        Returns:
            int: Number of edges created
        """
        try:
            print(f"[INFO] Building graph from {len(incidents)} incidents...")
            
            # Add all nodes
            for incident in incidents:
                self.add_node(incident)
            
            # Connect nodes based on proximity
            edge_count = 0
            node_ids = list(self.nodes.keys())
            
            for i, id1 in enumerate(node_ids):
                for id2 in node_ids[i+1:]:
                    incident1 = self.nodes[id1]
                    incident2 = self.nodes[id2]
                    
                    # Check distance threshold
                    distance = self._calculate_distance(incident1, incident2)
                    if distance > self.max_distance_km:
                        continue
                    
                    # Check time threshold
                    time_diff = self._calculate_time_diff(incident1, incident2)
                    if time_diff > self.max_time_days:
                        continue
                    
                    # Add edge
                    if self.add_edge(id1, id2):
                        edge_count += 1
            
            print(f"[INFO] Graph built: {len(self.nodes)} nodes, {edge_count} edges")
            return edge_count
            
        except Exception as e:
            print(f"[ERROR] Graph building failed: {e}")
            return 0
    
    def find_clusters_dfs(self):
        """
        Find connected components (clusters) using DFS.
        Each cluster represents a connected deforestation area.
        
        Returns:
            list: List of clusters, each cluster is list of node IDs
        """
        try:
            visited = set()
            clusters = []
            
            def dfs(node_id, current_cluster):
                visited.add(node_id)
                current_cluster.append(node_id)
                
                for neighbor in self.adjacency[node_id]:
                    if neighbor not in visited:
                        dfs(neighbor, current_cluster)
            
            # Find all connected components
            for node_id in self.nodes:
                if node_id not in visited:
                    cluster = []
                    dfs(node_id, cluster)
                    clusters.append(cluster)
            
            # Sort by cluster size (largest first)
            clusters.sort(key=len, reverse=True)
            
            print(f"[INFO] Found {len(clusters)} clusters")
            return clusters
            
        except Exception as e:
            print(f"[ERROR] Cluster detection failed: {e}")
            return []
    
    def find_clusters_bfs(self):
        """
        Find connected components using BFS.
        Alternative to DFS, useful for level-order traversal.
        
        Returns:
            list: List of clusters
        """
        try:
            visited = set()
            clusters = []
            
            for start_node in self.nodes:
                if start_node in visited:
                    continue
                
                # BFS from this node
                cluster = []
                queue = deque([start_node])
                visited.add(start_node)
                
                while queue:
                    node_id = queue.popleft()
                    cluster.append(node_id)
                    
                    for neighbor in self.adjacency[node_id]:
                        if neighbor not in visited:
                            visited.add(neighbor)
                            queue.append(neighbor)
                
                clusters.append(cluster)
            
            clusters.sort(key=len, reverse=True)
            
            print(f"[INFO] Found {len(clusters)} clusters (BFS)")
            return clusters
            
        except Exception as e:
            print(f"[ERROR] BFS clustering failed: {e}")
            return []
    
    def get_cluster_info(self, cluster_node_ids):
        """
        Get detailed information about a cluster.
        
        Args:
            cluster_node_ids (list): List of node IDs in cluster
            
        Returns:
            dict: Cluster statistics
        """
        try:
            total_area = 0
            earliest_date = None
            latest_date = None
            severities = []
            
            for node_id in cluster_node_ids:
                incident = self.nodes[node_id]
                props = incident.get('properties', {})
                
                # Aggregate area
                total_area += props.get('area_hectares', 0)
                
                # Track date range
                date_str = props.get('date_detected')
                if date_str:
                    date = datetime.fromisoformat(str(date_str).replace('Z', '+00:00'))
                    if earliest_date is None or date < earliest_date:
                        earliest_date = date
                    if latest_date is None or date > latest_date:
                        latest_date = date
                
                # Track severity
                severities.append(props.get('severity', 0))
            
            info = {
                'size': len(cluster_node_ids),
                'total_area_hectares': round(total_area, 2),
                'avg_severity': round(sum(severities) / len(severities), 2) if severities else 0,
                'max_severity': max(severities) if severities else 0,
                'date_range': {
                    'earliest': earliest_date.strftime('%Y-%m-%d') if earliest_date else None,
                    'latest': latest_date.strftime('%Y-%m-%d') if latest_date else None,
                    'duration_days': (latest_date - earliest_date).days if earliest_date and latest_date else 0
                },
                'incident_ids': cluster_node_ids
            }
            
            return info
            
        except Exception as e:
            print(f"[ERROR] Cluster info calculation failed: {e}")
            return {}
    
    def detect_spread_patterns(self, min_cluster_size=3):
        """
        Detect deforestation spread patterns.
        Identifies active expansion zones.
        
        Args:
            min_cluster_size (int): Minimum cluster size to analyze
            
        Returns:
            list: List of pattern dictionaries
        """
        try:
            clusters = self.find_clusters_dfs()
            patterns = []
            
            for cluster in clusters:
                if len(cluster) < min_cluster_size:
                    continue
                
                cluster_info = self.get_cluster_info(cluster)
                
                # Classify pattern
                duration = cluster_info['date_range']['duration_days']
                area = cluster_info['total_area_hectares']
                
                if duration > 0:
                    spread_rate = area / duration  # hectares per day
                else:
                    spread_rate = 0
                
                pattern_type = 'UNKNOWN'
                if spread_rate > 0.5:
                    pattern_type = 'RAPID_EXPANSION'
                elif spread_rate > 0.1:
                    pattern_type = 'ACTIVE_SPREAD'
                elif duration > 90:
                    pattern_type = 'CHRONIC_DEGRADATION'
                else:
                    pattern_type = 'ISOLATED_CLUSTER'
                
                patterns.append({
                    'type': pattern_type,
                    'cluster_size': len(cluster),
                    'total_area': area,
                    'spread_rate_ha_per_day': round(spread_rate, 3),
                    'severity': cluster_info['max_severity'],
                    'cluster_info': cluster_info
                })
            
            # Sort by severity/size
            patterns.sort(key=lambda p: (p['severity'], p['cluster_size']), reverse=True)
            
            print(f"[INFO] Detected {len(patterns)} spread patterns")
            return patterns
            
        except Exception as e:
            print(f"[ERROR] Pattern detection failed: {e}")
            return []
    
    def shortest_path_dijkstra(self, start_id, end_id):
        """
        Find shortest path between two incidents using Dijkstra's algorithm.
        Useful for identifying deforestation corridors.
        
        Args:
            start_id (str): Start node ID
            end_id (str): End node ID
            
        Returns:
            dict: Path info with route and total weight
        """
        try:
            if start_id not in self.nodes or end_id not in self.nodes:
                return None
            
            # Priority queue: (distance, node_id)
            pq = [(0, start_id)]
            distances = {start_id: 0}
            previous = {}
            visited = set()
            
            while pq:
                current_dist, current = heapq.heappop(pq)
                
                if current in visited:
                    continue
                
                visited.add(current)
                
                if current == end_id:
                    break
                
                for neighbor in self.adjacency[current]:
                    edge_key = tuple(sorted([current, neighbor]))
                    edge_weight = self.edges.get(edge_key, 1.0)
                    
                    distance = current_dist + edge_weight
                    
                    if neighbor not in distances or distance < distances[neighbor]:
                        distances[neighbor] = distance
                        previous[neighbor] = current
                        heapq.heappush(pq, (distance, neighbor))
            
            # Reconstruct path
            if end_id not in previous and end_id != start_id:
                return None  # No path found
            
            path = []
            current = end_id
            while current in previous:
                path.append(current)
                current = previous[current]
            path.append(start_id)
            path.reverse()
            
            return {
                'path': path,
                'length': len(path),
                'total_weight': distances.get(end_id, 0),
                'incidents': [self.nodes[nid] for nid in path]
            }
            
        except Exception as e:
            print(f"[ERROR] Shortest path failed: {e}")
            return None
    
    def get_node_degree(self, node_id):
        """
        Get degree (number of connections) of a node.
        High degree = hub/hotspot.
        
        Args:
            node_id (str): Node ID
            
        Returns:
            int: Node degree
        """
        return len(self.adjacency.get(node_id, set()))
    
    def find_hotspots(self, top_n=10):
        """
        Find hotspot nodes with highest connectivity.
        These are central hubs in deforestation network.
        
        Args:
            top_n (int): Number of top hotspots to return
            
        Returns:
            list: List of (node_id, degree) tuples
        """
        try:
            degrees = [(nid, self.get_node_degree(nid)) for nid in self.nodes]
            degrees.sort(key=lambda x: x[1], reverse=True)
            
            hotspots = degrees[:top_n]
            
            print(f"[INFO] Top {len(hotspots)} hotspots identified")
            return hotspots
            
        except Exception as e:
            print(f"[ERROR] Hotspot detection failed: {e}")
            return []
    
    def clear(self):
        """Clear all graph data."""
        self.adjacency.clear()
        self.nodes.clear()
        self.edges.clear()
        print("[INFO] Graph cleared")
    
    def get_statistics(self):
        """
        Get graph statistics.
        
        Returns:
            dict: Graph metrics
        """
        num_nodes = len(self.nodes)
        num_edges = len(self.edges)
        
        # Calculate average degree
        total_degree = sum(len(neighbors) for neighbors in self.adjacency.values())
        avg_degree = total_degree / num_nodes if num_nodes > 0 else 0
        
        # Find clusters
        clusters = self.find_clusters_dfs()
        
        return {
            'num_nodes': num_nodes,
            'num_edges': num_edges,
            'avg_degree': round(avg_degree, 2),
            'num_clusters': len(clusters),
            'largest_cluster_size': len(clusters[0]) if clusters else 0,
            'connectivity_thresholds': {
                'max_distance_km': self.max_distance_km,
                'max_time_days': self.max_time_days
            }
        }