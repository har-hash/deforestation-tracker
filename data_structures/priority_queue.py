"""
priority_queue.py
----------------
Priority queue implementation for managing deforestation alerts.
Uses heap data structure for efficient priority-based retrieval.
Supports dynamic priority updates and multi-criteria scoring.
"""

import heapq
from datetime import datetime
from collections import defaultdict

class AlertPriorityQueue:
    """
    Min-heap based priority queue for deforestation alerts.
    Lower priority value = higher urgency (processed first).
    """
    
    def __init__(self, weights=None):
        """
        Initialize priority queue with scoring weights.
        
        Args:
            weights (dict): Scoring weights for different criteria
                - area_weight: Weight for deforestation area
                - severity_weight: Weight for severity score
                - recency_weight: Weight for how recent the incident is
                - proximity_weight: Weight for proximity to protected areas
        """
        self.heap = []  # Min-heap: [(priority, timestamp, incident_id, incident)]
        self.entry_finder = {}  # {incident_id: [priority, timestamp, incident_id, incident]}
        self.counter = 0  # Unique sequence count for tie-breaking
        
        # Default weights (can be customized)
        self.weights = weights or {
            'area_weight': 0.3,
            'severity_weight': 0.4,
            'recency_weight': 0.2,
            'proximity_weight': 0.1
        }
        
        print("[INFO] Alert priority queue initialized")
    
    def calculate_priority(self, incident):
        """
        Calculate priority score for an incident.
        Lower score = higher priority (more urgent).
        
        Args:
            incident (dict): Incident with properties
            
        Returns:
            float: Priority score (0-100, lower is more urgent)
        """
        try:
            props = incident.get('properties', {})
            
            # Extract features
            area_hectares = props.get('area_hectares', 0)
            severity = props.get('severity', 1)
            date_str = props.get('date_detected', '')
            
            # Calculate recency score (days since detection)
            try:
                date_detected = datetime.fromisoformat(str(date_str).replace('Z', '+00:00'))
                days_ago = (datetime.now() - date_detected).days
                recency_score = min(days_ago / 30, 1.0)  # Normalize to 0-1 (30 days = 1.0)
            except:
                recency_score = 1.0  # Old/unknown = low priority
            
            # Area score (normalize: 0-50 hectares -> 0-1)
            area_score = min(area_hectares / 50.0, 1.0)
            
            # Severity score (1-5 -> 0-1, inverted so 5 = highest priority)
            severity_score = 1.0 - (severity - 1) / 4.0
            
            # Proximity score (placeholder - would need protected area data)
            # For now, assume medium priority
            proximity_score = 0.5
            
            # Weighted combination (invert so lower = more urgent)
            priority = (
                self.weights['area_weight'] * (1.0 - area_score) +
                self.weights['severity_weight'] * severity_score +
                self.weights['recency_weight'] * recency_score +
                self.weights['proximity_weight'] * proximity_score
            )
            
            # Scale to 0-100
            priority = priority * 100
            
            return priority
            
        except Exception as e:
            print(f"[ERROR] Priority calculation failed: {e}")
            return 50.0  # Default medium priority
    
    def enqueue(self, incident, custom_priority=None):
        """
        Add incident to priority queue.
        
        Args:
            incident (dict): Incident to add
            custom_priority (float): Custom priority (optional)
            
        Returns:
            bool: Success status
        """
        try:
            incident_id = incident.get('id') or incident.get('properties', {}).get('id')
            if not incident_id:
                print("[WARNING] Incident missing ID")
                return False
            
            # Remove if already exists (will re-add with new priority)
            if incident_id in self.entry_finder:
                self.remove(incident_id)
            
            # Calculate priority
            if custom_priority is not None:
                priority = custom_priority
            else:
                priority = self.calculate_priority(incident)
            
            # Create entry with timestamp for tie-breaking
            timestamp = self.counter
            self.counter += 1
            
            entry = [priority, timestamp, incident_id, incident]
            self.entry_finder[incident_id] = entry
            heapq.heappush(self.heap, entry)
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to enqueue: {e}")
            return False
    
    def enqueue_bulk(self, incidents):
        """
        Add multiple incidents efficiently.
        
        Args:
            incidents (list): List of incidents
            
        Returns:
            int: Number of incidents added
        """
        count = 0
        for incident in incidents:
            if self.enqueue(incident):
                count += 1
        
        print(f"[INFO] Enqueued {count}/{len(incidents)} incidents")
        return count
    
    def dequeue(self):
        """
        Remove and return highest priority (most urgent) incident.
        
        Returns:
            dict: Incident or None if queue empty
        """
        try:
            while self.heap:
                priority, timestamp, incident_id, incident = heapq.heappop(self.heap)
                
                # Check if entry is still valid (not marked as removed)
                if incident_id in self.entry_finder:
                    del self.entry_finder[incident_id]
                    return incident
            
            return None  # Queue is empty
            
        except Exception as e:
            print(f"[ERROR] Dequeue failed: {e}")
            return None
    
    def peek(self):
        """
        View highest priority incident without removing it.
        
        Returns:
            dict: Incident or None if queue empty
        """
        try:
            while self.heap:
                priority, timestamp, incident_id, incident = self.heap[0]
                
                if incident_id in self.entry_finder:
                    return incident
                else:
                    # Remove invalid entry
                    heapq.heappop(self.heap)
            
            return None
            
        except Exception as e:
            print(f"[ERROR] Peek failed: {e}")
            return None
    
    def get_top_n(self, n=10, remove=False):
        """
        Get top N highest priority incidents.
        
        Args:
            n (int): Number of incidents to retrieve
            remove (bool): Whether to remove from queue
            
        Returns:
            list: List of incidents
        """
        try:
            results = []
            
            if remove:
                # Extract from heap
                for _ in range(min(n, len(self.entry_finder))):
                    incident = self.dequeue()
                    if incident:
                        results.append(incident)
            else:
                # Non-destructive peek at top N
                temp_heap = self.heap.copy()
                temp_finder = self.entry_finder.copy()
                
                for _ in range(min(n, len(temp_finder))):
                    while temp_heap:
                        priority, timestamp, incident_id, incident = heapq.heappop(temp_heap)
                        
                        if incident_id in temp_finder:
                            results.append(incident)
                            break
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Get top N failed: {e}")
            return []
    
    def remove(self, incident_id):
        """
        Remove specific incident from queue.
        Uses lazy deletion (marks as removed).
        
        Args:
            incident_id (str): Incident ID to remove
            
        Returns:
            bool: Success status
        """
        try:
            if incident_id not in self.entry_finder:
                return False
            
            # Mark as removed (will be skipped during dequeue)
            del self.entry_finder[incident_id]
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Remove failed: {e}")
            return False
    
    def update_priority(self, incident_id, new_incident_data=None):
        """
        Update priority of existing incident.
        
        Args:
            incident_id (str): Incident ID
            new_incident_data (dict): Updated incident data (optional)
            
        Returns:
            bool: Success status
        """
        try:
            if incident_id not in self.entry_finder:
                return False
            
            # Get current incident
            _, _, _, current_incident = self.entry_finder[incident_id]
            
            # Use new data if provided, otherwise recalculate with current data
            incident = new_incident_data if new_incident_data else current_incident
            
            # Remove and re-add with new priority
            self.remove(incident_id)
            self.enqueue(incident)
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Priority update failed: {e}")
            return False
    
    def get_by_severity(self, min_severity):
        """
        Get all incidents above minimum severity level.
        
        Args:
            min_severity (int): Minimum severity (1-5)
            
        Returns:
            list: Filtered incidents
        """
        try:
            results = []
            
            for incident_id, entry in self.entry_finder.items():
                _, _, _, incident = entry
                severity = incident.get('properties', {}).get('severity', 0)
                
                if severity >= min_severity:
                    results.append(incident)
            
            # Sort by priority
            results.sort(key=lambda inc: self.calculate_priority(inc))
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Severity filter failed: {e}")
            return []
    
    def get_critical_alerts(self):
        """
        Get all critical severity (5) incidents.
        
        Returns:
            list: Critical incidents
        """
        return self.get_by_severity(5)
    
    def get_by_area_threshold(self, min_area_hectares):
        """
        Get incidents above area threshold.
        
        Args:
            min_area_hectares (float): Minimum area
            
        Returns:
            list: Filtered incidents
        """
        try:
            results = []
            
            for incident_id, entry in self.entry_finder.items():
                _, _, _, incident = entry
                area = incident.get('properties', {}).get('area_hectares', 0)
                
                if area >= min_area_hectares:
                    results.append(incident)
            
            results.sort(key=lambda inc: self.calculate_priority(inc))
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Area filter failed: {e}")
            return []
    
    def get_recent_alerts(self, days=7):
        """
        Get incidents detected in last N days.
        
        Args:
            days (int): Number of days to look back
            
        Returns:
            list: Recent incidents
        """
        try:
            cutoff = datetime.now() - timedelta(days=days)
            results = []
            
            for incident_id, entry in self.entry_finder.items():
                _, _, _, incident = entry
                date_str = incident.get('properties', {}).get('date_detected')
                
                if date_str:
                    try:
                        date = datetime.fromisoformat(str(date_str).replace('Z', '+00:00'))
                        if date >= cutoff:
                            results.append(incident)
                    except:
                        continue
            
            results.sort(key=lambda inc: self.calculate_priority(inc))
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Recent alerts filter failed: {e}")
            return []
    
    def get_priority_distribution(self):
        """
        Get distribution of incidents by priority level.
        
        Returns:
            dict: Count of incidents in each priority category
        """
        try:
            distribution = {
                'critical': 0,    # 0-20
                'high': 0,        # 20-40
                'medium': 0,      # 40-60
                'low': 0,         # 60-80
                'minimal': 0      # 80-100
            }
            
            for incident_id, entry in self.entry_finder.items():
                priority = entry[0]
                
                if priority < 20:
                    distribution['critical'] += 1
                elif priority < 40:
                    distribution['high'] += 1
                elif priority < 60:
                    distribution['medium'] += 1
                elif priority < 80:
                    distribution['low'] += 1
                else:
                    distribution['minimal'] += 1
            
            return distribution
            
        except Exception as e:
            print(f"[ERROR] Distribution calculation failed: {e}")
            return {}
    
    def is_empty(self):
        """Check if queue is empty."""
        return len(self.entry_finder) == 0
    
    def size(self):
        """Get number of incidents in queue."""
        return len(self.entry_finder)
    
    def clear(self):
        """Clear all incidents from queue."""
        self.heap.clear()
        self.entry_finder.clear()
        self.counter = 0
        print("[INFO] Priority queue cleared")
    
    def get_all_incidents(self):
        """
        Get all incidents currently in queue (unsorted).
        
        Returns:
            list: All incidents
        """
        return [entry[3] for entry in self.entry_finder.values()]
    
    def get_statistics(self):
        """
        Get queue statistics.
        
        Returns:
            dict: Statistics
        """
        try:
            if self.is_empty():
                return {
                    'total_incidents': 0,
                    'priority_distribution': {},
                    'avg_priority': 0
                }
            
            priorities = [entry[0] for entry in self.entry_finder.values()]
            
            return {
                'total_incidents': len(self.entry_finder),
                'priority_distribution': self.get_priority_distribution(),
                'avg_priority': round(sum(priorities) / len(priorities), 2),
                'min_priority': round(min(priorities), 2),
                'max_priority': round(max(priorities), 2)
            }
            
        except Exception as e:
            print(f"[ERROR] Statistics calculation failed: {e}")
            return {}