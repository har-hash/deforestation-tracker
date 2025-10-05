"""
alert_service.py
----------------
Service for managing deforestation alerts and notifications.
Handles alert generation, priority management, and notification dispatch.
"""

from typing import Optional, Dict, Any, List, Callable
from datetime import datetime, timedelta
from collections import defaultdict

from data_structures.priority_queue import AlertPriorityQueue
from data_structures.rtree import DeforestationRTree
from data_structures.interval_tree import TemporalIndex
from models.incident import Incident


class AlertService:
    """
    Service for managing deforestation alerts.
    Provides alert generation, filtering, and notification management.
    """
    
    def __init__(
        self,
        alert_queue: Optional[AlertPriorityQueue] = None,
        rtree: Optional[DeforestationRTree] = None,
        temporal_index: Optional[TemporalIndex] = None
    ):
        """
        Initialize alert service.
        
        Args:
            alert_queue: Alert priority queue
            rtree: Spatial index
            temporal_index: Temporal index
        """
        self.alert_queue = alert_queue or AlertPriorityQueue()
        self.rtree = rtree or DeforestationRTree()
        self.temporal_index = temporal_index or TemporalIndex()
        
        # Alert subscribers (callback functions)
        self.subscribers = {
            'critical': [],
            'high': [],
            'medium': [],
            'low': []
        }
        
        # Alert history
        self.alert_history = []
        
        print("[INFO] AlertService initialized")
    
    def create_alert(
        self,
        incident: Dict[str, Any],
        alert_type: str = 'deforestation',
        custom_priority: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Create new alert from incident.
        
        Args:
            incident: Incident data
            alert_type: Type of alert
            custom_priority: Override priority calculation
        
        Returns:
            Created alert data
        """
        try:
            # Add to alert queue
            success = self.alert_queue.enqueue(incident, custom_priority)
            
            if not success:
                return {
                    'status': 'error',
                    'message': 'Failed to create alert'
                }
            
            # Calculate priority
            if custom_priority is not None:
                priority = custom_priority
            else:
                priority = self.alert_queue.calculate_priority(incident)
            
            # Determine priority level
            priority_level = self._get_priority_level(priority)
            
            # Create alert record
            alert = {
                'alert_id': f"alert_{incident.get('id', 'unknown')}",
                'incident_id': incident.get('id'),
                'type': alert_type,
                'priority': priority,
                'priority_level': priority_level,
                'severity': incident.get('properties', {}).get('severity', 0),
                'area_hectares': incident.get('properties', {}).get('area_hectares', 0),
                'location': incident.get('properties', {}).get('centroid', {}),
                'region': incident.get('properties', {}).get('region', 'unknown'),
                'date_detected': incident.get('properties', {}).get('date_detected'),
                'created_at': datetime.now().isoformat(),
                'status': 'active',
                'incident_data': incident
            }
            
            # Add to history
            self.alert_history.append(alert)
            
            # Trigger notifications
            self._trigger_notifications(alert)
            
            print(f"[INFO] Alert created: {alert['alert_id']} (Priority: {priority_level})")
            
            return {
                'status': 'success',
                'alert': alert
            }
            
        except Exception as e:
            print(f"[ERROR] Failed to create alert: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def _get_priority_level(self, priority: float) -> str:
        """Convert priority score to level."""
        if priority < 20:
            return 'critical'
        elif priority < 40:
            return 'high'
        elif priority < 60:
            return 'medium'
        elif priority < 80:
            return 'low'
        else:
            return 'minimal'
    
    def get_active_alerts(
        self,
        min_priority_level: Optional[str] = None,
        max_age_days: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all active alerts with optional filters.
        
        Args:
            min_priority_level: Minimum priority ('critical', 'high', etc.)
            max_age_days: Maximum age in days
        
        Returns:
            List of active alerts
        """
        try:
            active_alerts = [
                alert for alert in self.alert_history
                if alert['status'] == 'active'
            ]
            
            # Filter by priority level
            if min_priority_level:
                priority_order = ['minimal', 'low', 'medium', 'high', 'critical']
                min_index = priority_order.index(min_priority_level)
                active_alerts = [
                    alert for alert in active_alerts
                    if priority_order.index(alert['priority_level']) >= min_index
                ]
            
            # Filter by age
            if max_age_days:
                cutoff = datetime.now() - timedelta(days=max_age_days)
                active_alerts = [
                    alert for alert in active_alerts
                    if datetime.fromisoformat(alert['created_at']) >= cutoff
                ]
            
            # Sort by priority
            active_alerts.sort(key=lambda x: x['priority'])
            
            return active_alerts
            
        except Exception as e:
            print(f"[ERROR] Failed to get active alerts: {e}")
            return []
    
    def get_critical_alerts(self) -> List[Dict[str, Any]]:
        """
        Get all critical priority alerts.
        
        Returns:
            List of critical alerts
        """
        return self.get_active_alerts(min_priority_level='critical')
    
    def get_alerts_by_region(self, region_name: str) -> List[Dict[str, Any]]:
        """
        Get alerts for specific region.
        
        Args:
            region_name: Region name
        
        Returns:
            List of alerts
        """
        try:
            region_lower = region_name.lower()
            return [
                alert for alert in self.alert_history
                if region_lower in alert['region'].lower()
                and alert['status'] == 'active'
            ]
        except Exception as e:
            print(f"[ERROR] Failed to get regional alerts: {e}")
            return []
    
    def get_alerts_by_severity(self, min_severity: int) -> List[Dict[str, Any]]:
        """
        Get alerts by minimum severity.
        
        Args:
            min_severity: Minimum severity (1-5)
        
        Returns:
            List of alerts
        """
        return [
            alert for alert in self.alert_history
            if alert['severity'] >= min_severity
            and alert['status'] == 'active'
        ]
    
    def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> bool:
        """
        Acknowledge an alert.
        
        Args:
            alert_id: Alert ID
            acknowledged_by: User/system acknowledging
        
        Returns:
            Success status
        """
        try:
            for alert in self.alert_history:
                if alert['alert_id'] == alert_id:
                    alert['status'] = 'acknowledged'
                    alert['acknowledged_by'] = acknowledged_by
                    alert['acknowledged_at'] = datetime.now().isoformat()
                    print(f"[INFO] Alert {alert_id} acknowledged by {acknowledged_by}")
                    return True
            
            print(f"[WARNING] Alert {alert_id} not found")
            return False
            
        except Exception as e:
            print(f"[ERROR] Failed to acknowledge alert: {e}")
            return False
    
    def resolve_alert(
        self,
        alert_id: str,
        resolved_by: str,
        resolution_notes: Optional[str] = None
    ) -> bool:
        """
        Mark alert as resolved.
        
        Args:
            alert_id: Alert ID
            resolved_by: User/system resolving
            resolution_notes: Optional notes
        
        Returns:
            Success status
        """
        try:
            for alert in self.alert_history:
                if alert['alert_id'] == alert_id:
                    alert['status'] = 'resolved'
                    alert['resolved_by'] = resolved_by
                    alert['resolved_at'] = datetime.now().isoformat()
                    if resolution_notes:
                        alert['resolution_notes'] = resolution_notes
                    
                    # Remove from priority queue
                    incident_id = alert['incident_id']
                    if incident_id:
                        self.alert_queue.remove(incident_id)
                    
                    print(f"[INFO] Alert {alert_id} resolved by {resolved_by}")
                    return True
            
            print(f"[WARNING] Alert {alert_id} not found")
            return False
            
        except Exception as e:
            print(f"[ERROR] Failed to resolve alert: {e}")
            return False
    
    def dismiss_alert(self, alert_id: str, dismissed_by: str) -> bool:
        """
        Dismiss (false positive) alert.
        
        Args:
            alert_id: Alert ID
            dismissed_by: User dismissing
        
        Returns:
            Success status
        """
        try:
            for alert in self.alert_history:
                if alert['alert_id'] == alert_id:
                    alert['status'] = 'dismissed'
                    alert['dismissed_by'] = dismissed_by
                    alert['dismissed_at'] = datetime.now().isoformat()
                    
                    # Remove from queue
                    incident_id = alert['incident_id']
                    if incident_id:
                        self.alert_queue.remove(incident_id)
                    
                    print(f"[INFO] Alert {alert_id} dismissed by {dismissed_by}")
                    return True
            
            return False
            
        except Exception as e:
            print(f"[ERROR] Failed to dismiss alert: {e}")
            return False
    
    def subscribe_to_alerts(
        self,
        callback: Callable,
        priority_level: str = 'all'
    ) -> bool:
        """
        Subscribe to alert notifications.
        
        Args:
            callback: Function to call when alert is triggered
            priority_level: 'all', 'critical', 'high', 'medium', 'low'
        
        Returns:
            Success status
        """
        try:
            if priority_level == 'all':
                for level in self.subscribers.keys():
                    self.subscribers[level].append(callback)
            elif priority_level in self.subscribers:
                self.subscribers[priority_level].append(callback)
            else:
                print(f"[WARNING] Invalid priority level: {priority_level}")
                return False
            
            print(f"[INFO] Subscribed to {priority_level} alerts")
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to subscribe: {e}")
            return False
    
    def _trigger_notifications(self, alert: Dict[str, Any]):
        """Trigger notification callbacks for alert."""
        try:
            priority_level = alert['priority_level']
            
            # Get subscribers for this priority level
            callbacks = self.subscribers.get(priority_level, [])
            
            for callback in callbacks:
                try:
                    callback(alert)
                except Exception as e:
                    print(f"[WARNING] Notification callback failed: {e}")
        
        except Exception as e:
            print(f"[ERROR] Failed to trigger notifications: {e}")
    
    def get_alert_statistics(self) -> Dict[str, Any]:
        """
        Get alert statistics.
        
        Returns:
            Statistics dictionary
        """
        try:
            if not self.alert_history:
                return {
                    'total_alerts': 0,
                    'active_alerts': 0,
                    'message': 'No alerts in history'
                }
            
            # Count by status
            status_counts = defaultdict(int)
            for alert in self.alert_history:
                status_counts[alert['status']] += 1
            
            # Count by priority level
            priority_counts = defaultdict(int)
            for alert in self.alert_history:
                if alert['status'] == 'active':
                    priority_counts[alert['priority_level']] += 1
            
            # Calculate response times
            response_times = []
            for alert in self.alert_history:
                if alert['status'] in ['acknowledged', 'resolved']:
                    created = datetime.fromisoformat(alert['created_at'])
                    action_time = alert.get('acknowledged_at') or alert.get('resolved_at')
                    if action_time:
                        action = datetime.fromisoformat(action_time)
                        response_times.append((action - created).total_seconds() / 3600)  # hours
            
            avg_response_time = sum(response_times) / len(response_times) if response_times else 0
            
            return {
                'total_alerts': len(self.alert_history),
                'active_alerts': status_counts['active'],
                'acknowledged_alerts': status_counts['acknowledged'],
                'resolved_alerts': status_counts['resolved'],
                'dismissed_alerts': status_counts['dismissed'],
                'priority_distribution': dict(priority_counts),
                'avg_response_time_hours': round(avg_response_time, 2),
                'critical_alerts': priority_counts['critical']
            }
            
        except Exception as e:
            print(f"[ERROR] Failed to get alert statistics: {e}")
            return {}
    
    def generate_alert_report(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate alert report for date range.
        
        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
        
        Returns:
            Alert report
        """
        try:
            # Filter alerts by date range
            alerts = self.alert_history
            
            if start_date:
                start = datetime.fromisoformat(start_date)
                alerts = [
                    a for a in alerts
                    if datetime.fromisoformat(a['created_at']) >= start
                ]
            
            if end_date:
                end = datetime.fromisoformat(end_date)
                alerts = [
                    a for a in alerts
                    if datetime.fromisoformat(a['created_at']) <= end
                ]
            
            # Group by region
            regional_counts = defaultdict(int)
            for alert in alerts:
                regional_counts[alert['region']] += 1
            
            # Top regions
            top_regions = sorted(
                regional_counts.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]
            
            return {
                'report_period': {
                    'start': start_date or 'beginning',
                    'end': end_date or 'present'
                },
                'total_alerts': len(alerts),
                'active_alerts': len([a for a in alerts if a['status'] == 'active']),
                'critical_alerts': len([a for a in alerts if a['priority_level'] == 'critical']),
                'top_regions': [
                    {'region': region, 'alert_count': count}
                    for region, count in top_regions
                ],
                'total_area_affected': sum(a['area_hectares'] for a in alerts),
                'generated_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            print(f"[ERROR] Failed to generate alert report: {e}")
            return {}
    
    def check_alert_thresholds(
        self,
        region: Optional[str] = None,
        time_window_days: int = 7
    ) -> Dict[str, Any]:
        """
        Check if alert thresholds are exceeded.
        
        Args:
            region: Optional region filter
            time_window_days: Time window to check
        
        Returns:
            Threshold status
        """
        try:
            cutoff = datetime.now() - timedelta(days=time_window_days)
            
            recent_alerts = [
                a for a in self.alert_history
                if datetime.fromisoformat(a['created_at']) >= cutoff
                and a['status'] == 'active'
            ]
            
            if region:
                region_lower = region.lower()
                recent_alerts = [
                    a for a in recent_alerts
                    if region_lower in a['region'].lower()
                ]
            
            # Define thresholds
            thresholds = {
                'critical_count': 5,
                'total_area': 100,  # hectares
                'high_severity_count': 10
            }
            
            critical_count = len([a for a in recent_alerts if a['priority_level'] == 'critical'])
            total_area = sum(a['area_hectares'] for a in recent_alerts)
            high_severity_count = len([a for a in recent_alerts if a['severity'] >= 4])
            
            exceeded = []
            if critical_count >= thresholds['critical_count']:
                exceeded.append(f"Critical alerts: {critical_count} (threshold: {thresholds['critical_count']})")
            if total_area >= thresholds['total_area']:
                exceeded.append(f"Total area: {total_area:.1f} ha (threshold: {thresholds['total_area']} ha)")
            if high_severity_count >= thresholds['high_severity_count']:
                exceeded.append(f"High severity: {high_severity_count} (threshold: {thresholds['high_severity_count']})")
            
            return {
                'time_window_days': time_window_days,
                'region': region or 'all',
                'total_alerts': len(recent_alerts),
                'critical_alerts': critical_count,
                'total_area_hectares': round(total_area, 2),
                'high_severity_count': high_severity_count,
                'thresholds_exceeded': len(exceeded) > 0,
                'exceeded_details': exceeded
            }
            
        except Exception as e:
            print(f"[ERROR] Failed to check thresholds: {e}")
            return {}
    
    def clear_old_alerts(self, days_old: int = 90) -> int:
        """
        Clear resolved/dismissed alerts older than specified days.
        
        Args:
            days_old: Age threshold in days
        
        Returns:
            Number of alerts cleared
        """
        try:
            cutoff = datetime.now() - timedelta(days=days_old)
            
            before_count = len(self.alert_history)
            
            self.alert_history = [
                alert for alert in self.alert_history
                if alert['status'] == 'active' or
                datetime.fromisoformat(alert['created_at']) >= cutoff
            ]
            
            cleared = before_count - len(self.alert_history)
            print(f"[INFO] Cleared {cleared} old alerts")
            
            return cleared
            
        except Exception as e:
            print(f"[ERROR] Failed to clear old alerts: {e}")
            return 0