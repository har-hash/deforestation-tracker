"""
interval_tree.py
---------------
Temporal index using Interval Tree for efficient date-range queries.
Enables fast retrieval of incidents within time periods.
"""

from intervaltree import IntervalTree, Interval
from datetime import datetime, timedelta
import json

class TemporalIndex:
    """
    Interval Tree-based temporal index for deforestation incidents.
    Stores incidents with time ranges for efficient temporal queries.
    """
    
    def __init__(self):
        """Initialize empty interval tree and storage."""
        self.tree = IntervalTree()
        self.storage = {}  # {incident_id: (start_timestamp, end_timestamp, incident_data)}
        print("[INFO] Temporal index initialized")
    
    def _parse_date(self, date_input):
        """
        Parse date string or datetime object to timestamp.
        
        Args:
            date_input (str or datetime): Date to parse
            
        Returns:
            float: Unix timestamp
        """
        try:
            if isinstance(date_input, datetime):
                return date_input.timestamp()
            elif isinstance(date_input, (int, float)):
                return float(date_input)
            else:
                # Parse string (supports YYYY-MM-DD and ISO format)
                dt = datetime.fromisoformat(str(date_input).replace('Z', '+00:00'))
                return dt.timestamp()
        except Exception as e:
            print(f"[ERROR] Failed to parse date {date_input}: {e}")
            return None
    
    def insert(self, incident_id, start_date, end_date=None, incident_data=None):
        """
        Insert incident into temporal index.
        
        Args:
            incident_id (str): Unique incident ID
            start_date (str/datetime): Detection date or period start
            end_date (str/datetime): Period end (optional, defaults to start_date)
            incident_data (dict): Full incident data (optional)
            
        Returns:
            bool: Success status
        """
        try:
            # Parse dates
            start_ts = self._parse_date(start_date)
            if start_ts is None:
                return False
            
            # Default end to start if not provided (point in time)
            if end_date is None:
                end_ts = start_ts
            else:
                end_ts = self._parse_date(end_date)
                if end_ts is None:
                    return False
            
            # Ensure start <= end
            if start_ts > end_ts:
                start_ts, end_ts = end_ts, start_ts
            
            # Insert into interval tree (add small epsilon to make intervals half-open)
            self.tree[start_ts:end_ts + 0.001] = incident_id
            
            # Store metadata
            self.storage[incident_id] = (start_ts, end_ts, incident_data)
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to insert into temporal index: {e}")
            return False
    
    def insert_incident(self, incident):
        """
        Insert incident using its properties.
        
        Args:
            incident (dict): Incident with 'id' and 'properties.date_detected'
            
        Returns:
            bool: Success status
        """
        try:
            incident_id = incident.get('id') or incident.get('properties', {}).get('id')
            if not incident_id:
                print("[WARNING] Incident missing ID")
                return False
            
            # Get detection date
            props = incident.get('properties', {})
            date_detected = props.get('date_detected') or props.get('timestamp')
            
            if not date_detected:
                print(f"[WARNING] Incident {incident_id} missing date")
                return False
            
            return self.insert(incident_id, date_detected, None, incident)
            
        except Exception as e:
            print(f"[ERROR] Failed to insert incident: {e}")
            return False
    
    def query(self, start_date, end_date):
        """
        Query incidents within date range.
        
        Args:
            start_date (str/datetime): Range start
            end_date (str/datetime): Range end
            
        Returns:
            list: Incident IDs within range
        """
        try:
            start_ts = self._parse_date(start_date)
            end_ts = self._parse_date(end_date)
            
            if start_ts is None or end_ts is None:
                return []
            
            # Ensure start <= end
            if start_ts > end_ts:
                start_ts, end_ts = end_ts, start_ts
            
            # Query overlapping intervals
            overlapping = self.tree[start_ts:end_ts]
            
            # Extract incident IDs
            incident_ids = list(set(interval.data for interval in overlapping))
            
            return incident_ids
            
        except Exception as e:
            print(f"[ERROR] Query failed: {e}")
            return []
    
    def query_incidents(self, start_date, end_date):
        """
        Query and return full incident data within date range.
        
        Args:
            start_date (str/datetime): Range start
            end_date (str/datetime): Range end
            
        Returns:
            list: Full incident dictionaries
        """
        incident_ids = self.query(start_date, end_date)
        
        incidents = []
        for inc_id in incident_ids:
            if inc_id in self.storage:
                _, _, incident_data = self.storage[inc_id]
                if incident_data:
                    incidents.append(incident_data)
        
        return incidents
    
    def query_point(self, date):
        """
        Query incidents active at specific date/time.
        
        Args:
            date (str/datetime): Query date
            
        Returns:
            list: Incident IDs active at date
        """
        try:
            timestamp = self._parse_date(date)
            if timestamp is None:
                return []
            
            # Query point in time
            overlapping = self.tree[timestamp]
            incident_ids = list(set(interval.data for interval in overlapping))
            
            return incident_ids
            
        except Exception as e:
            print(f"[ERROR] Point query failed: {e}")
            return []
    
    def query_recent(self, days=30):
        """
        Query incidents from last N days.
        
        Args:
            days (int): Number of days to look back
            
        Returns:
            list: Recent incident IDs
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        return self.query(start_date, end_date)
    
    def query_by_year(self, year):
        """
        Query all incidents in a specific year.
        
        Args:
            year (int): Year to query
            
        Returns:
            list: Incident IDs from year
        """
        start_date = datetime(year, 1, 1)
        end_date = datetime(year, 12, 31, 23, 59, 59)
        
        return self.query(start_date, end_date)
    
    def query_by_month(self, year, month):
        """
        Query incidents in specific month.
        
        Args:
            year (int): Year
            month (int): Month (1-12)
            
        Returns:
            list: Incident IDs from month
        """
        start_date = datetime(year, month, 1)
        
        # Calculate last day of month
        if month == 12:
            end_date = datetime(year + 1, 1, 1) - timedelta(seconds=1)
        else:
            end_date = datetime(year, month + 1, 1) - timedelta(seconds=1)
        
        return self.query(start_date, end_date)
    
    def delete(self, incident_id):
        """
        Remove incident from temporal index.
        
        Args:
            incident_id (str): Incident ID to delete
            
        Returns:
            bool: Success status
        """
        try:
            if incident_id not in self.storage:
                return False
            
            # Get time range
            start_ts, end_ts, _ = self.storage[incident_id]
            
            # Remove from interval tree
            # Find and remove all intervals with this incident_id
            to_remove = []
            for interval in self.tree:
                if interval.data == incident_id:
                    to_remove.append(interval)
            
            for interval in to_remove:
                self.tree.remove(interval)
            
            # Remove from storage
            del self.storage[incident_id]
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to delete: {e}")
            return False
    
    def get_by_id(self, incident_id):
        """
        Retrieve incident data by ID.
        
        Args:
            incident_id (str): Incident ID
            
        Returns:
            dict: Incident data or None
        """
        if incident_id in self.storage:
            _, _, incident_data = self.storage[incident_id]
            return incident_data
        return None
    
    def get_date_range(self, incident_id):
        """
        Get date range for specific incident.
        
        Args:
            incident_id (str): Incident ID
            
        Returns:
            tuple: (start_datetime, end_datetime) or None
        """
        if incident_id in self.storage:
            start_ts, end_ts, _ = self.storage[incident_id]
            return (
                datetime.fromtimestamp(start_ts),
                datetime.fromtimestamp(end_ts)
            )
        return None
    
    def get_all_incidents(self):
        """
        Get all incidents in index.
        
        Returns:
            list: All incident data
        """
        incidents = []
        for inc_id, (_, _, incident_data) in self.storage.items():
            if incident_data:
                incidents.append(incident_data)
        
        return incidents
    
    def count(self):
        """
        Get total number of incidents.
        
        Returns:
            int: Count
        """
        return len(self.storage)
    
    def get_time_bounds(self):
        """
        Get earliest and latest dates in index.
        
        Returns:
            tuple: (earliest_datetime, latest_datetime) or None
        """
        try:
            if not self.storage:
                return None
            
            all_starts = [start for start, _, _ in self.storage.values()]
            all_ends = [end for _, end, _ in self.storage.values()]
            
            earliest = datetime.fromtimestamp(min(all_starts))
            latest = datetime.fromtimestamp(max(all_ends))
            
            return (earliest, latest)
            
        except Exception as e:
            print(f"[ERROR] Failed to get time bounds: {e}")
            return None
    
    def get_timeline_distribution(self, num_bins=12):
        """
        Get distribution of incidents over time (for timeline charts).
        
        Args:
            num_bins (int): Number of time bins
            
        Returns:
            list: List of {date, count} dictionaries
        """
        try:
            bounds = self.get_time_bounds()
            if not bounds:
                return []
            
            earliest, latest = bounds
            total_days = (latest - earliest).days or 1
            bin_days = total_days / num_bins
            
            bins = []
            for i in range(num_bins):
                bin_start = earliest + timedelta(days=i * bin_days)
                bin_end = earliest + timedelta(days=(i + 1) * bin_days)
                
                count = len(self.query(bin_start, bin_end))
                
                bins.append({
                    'date': bin_start.strftime('%Y-%m-%d'),
                    'count': count
                })
            
            return bins
            
        except Exception as e:
            print(f"[ERROR] Failed to get distribution: {e}")
            return []
    
    def clear(self):
        """Clear all data from index."""
        self.tree.clear()
        self.storage.clear()
        print("[INFO] Temporal index cleared")
    
    def get_statistics(self):
        """
        Get index statistics.
        
        Returns:
            dict: Statistics
        """
        bounds = self.get_time_bounds()
        
        stats = {
            'total_incidents': len(self.storage),
            'time_bounds': None,
            'total_days_covered': 0
        }
        
        if bounds:
            earliest, latest = bounds
            stats['time_bounds'] = {
                'earliest': earliest.isoformat(),
                'latest': latest.isoformat()
            }
            stats['total_days_covered'] = (latest - earliest).days
        
        return stats