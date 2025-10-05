"""
analytics_service.py
-------------------
Service for statistical analysis and trend detection.
Provides aggregations, time-series analysis, and data visualization support.
"""

from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import math

from data_structures.rtree import DeforestationRTree
from data_structures.interval_tree import TemporalIndex
from data_structures.graph import SpreadGraph
from models.region import RegionManager


class AnalyticsService:
    """
    Service for analyzing deforestation data and generating insights.
    Provides statistical summaries, trends, and predictions.
    """
    
    def __init__(
        self,
        rtree: Optional[DeforestationRTree] = None,
        temporal_index: Optional[TemporalIndex] = None,
        graph: Optional[SpreadGraph] = None,
        region_manager: Optional[RegionManager] = None
    ):
        """
        Initialize analytics service.
        
        Args:
            rtree: Spatial index
            temporal_index: Temporal index
            graph: Spread graph
            region_manager: Region manager
        """
        self.rtree = rtree or DeforestationRTree()
        self.temporal_index = temporal_index or TemporalIndex()
        self.graph = graph or SpreadGraph()
        self.region_manager = region_manager or RegionManager()
        
        print("[INFO] AnalyticsService initialized")
    
    def get_summary_statistics(self) -> Dict[str, Any]:
        """
        Get overall summary statistics.
        
        Returns:
            Dictionary with summary stats
        """
        try:
            all_incidents = self.rtree.get_all()
            
            if not all_incidents:
                return {
                    'total_incidents': 0,
                    'total_area_hectares': 0,
                    'message': 'No incidents in database'
                }
            
            # Calculate totals
            total_area = sum(
                inc.get('properties', {}).get('area_hectares', 0)
                for inc in all_incidents
            )
            
            # Severity distribution
            severity_counts = defaultdict(int)
            for inc in all_incidents:
                severity = inc.get('properties', {}).get('severity', 0)
                severity_counts[severity] += 1
            
            # Average area
            avg_area = total_area / len(all_incidents) if all_incidents else 0
            
            # Date range
            time_bounds = self.temporal_index.get_time_bounds()
            
            # Spatial bounds
            spatial_bounds = self.rtree.get_bounds()
            
            return {
                'total_incidents': len(all_incidents),
                'total_area_hectares': round(total_area, 2),
                'avg_area_hectares': round(avg_area, 2),
                'severity_distribution': dict(severity_counts),
                'time_range': {
                    'earliest': time_bounds[0].isoformat() if time_bounds else None,
                    'latest': time_bounds[1].isoformat() if time_bounds else None,
                    'span_days': (time_bounds[1] - time_bounds[0]).days if time_bounds else 0
                },
                'spatial_bounds': spatial_bounds,
                'data_structures': {
                    'rtree_count': self.rtree.count(),
                    'temporal_count': self.temporal_index.count(),
                    'graph_nodes': len(self.graph.nodes),
                    'graph_edges': len(self.graph.edges)
                }
            }
            
        except Exception as e:
            print(f"[ERROR] Failed to calculate summary statistics: {e}")
            return {}
    
    def get_temporal_trends(
        self,
        num_periods: int = 12,
        period_type: str = 'month'
    ) -> Dict[str, Any]:
        """
        Analyze temporal trends in deforestation.
        
        Args:
            num_periods: Number of time periods to analyze
            period_type: 'day', 'week', 'month', or 'year'
        
        Returns:
            Trend analysis data
        """
        try:
            # Get time distribution
            if period_type == 'month':
                distribution = self.temporal_index.get_timeline_distribution(num_periods)
            else:
                # Custom period calculation
                distribution = self._calculate_custom_distribution(num_periods, period_type)
            
            # Calculate trend statistics
            if len(distribution) < 2:
                return {
                    'distribution': distribution,
                    'trend': 'insufficient_data'
                }
            
            counts = [period['count'] for period in distribution]
            
            # Simple linear trend
            trend_direction = self._calculate_trend(counts)
            
            # Calculate rate of change
            avg_change = self._calculate_avg_change(counts)
            
            return {
                'distribution': distribution,
                'trend_direction': trend_direction,
                'avg_change_per_period': round(avg_change, 2),
                'total_incidents': sum(counts),
                'peak_period': distribution[counts.index(max(counts))] if counts else None,
                'periods_analyzed': len(distribution)
            }
            
        except Exception as e:
            print(f"[ERROR] Temporal trend analysis failed: {e}")
            return {}
    
    def _calculate_trend(self, values: List[float]) -> str:
        """Calculate trend direction using linear regression."""
        if len(values) < 2:
            return 'unknown'
        
        n = len(values)
        x = list(range(n))
        
        # Linear regression
        x_mean = sum(x) / n
        y_mean = sum(values) / n
        
        numerator = sum((x[i] - x_mean) * (values[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))
        
        if denominator == 0:
            return 'stable'
        
        slope = numerator / denominator
        
        if slope > 5:
            return 'increasing_rapidly'
        elif slope > 1:
            return 'increasing'
        elif slope > -1:
            return 'stable'
        elif slope > -5:
            return 'decreasing'
        else:
            return 'decreasing_rapidly'
    
    def _calculate_avg_change(self, values: List[float]) -> float:
        """Calculate average period-over-period change."""
        if len(values) < 2:
            return 0.0
        
        changes = [values[i] - values[i-1] for i in range(1, len(values))]
        return sum(changes) / len(changes)
    
    def _calculate_custom_distribution(
        self,
        num_periods: int,
        period_type: str
    ) -> List[Dict[str, Any]]:
        """Calculate distribution for custom period types."""
        days_per_period = {
            'day': 1,
            'week': 7,
            'month': 30,
            'year': 365
        }.get(period_type, 30)
        
        end_date = datetime.now()
        distribution = []
        
        for i in range(num_periods):
            period_end = end_date - timedelta(days=i * days_per_period)
            period_start = period_end - timedelta(days=days_per_period)
            
            count = len(self.temporal_index.query(
                period_start.strftime('%Y-%m-%d'),
                period_end.strftime('%Y-%m-%d')
            ))
            
            distribution.append({
                'date': period_start.strftime('%Y-%m-%d'),
                'count': count
            })
        
        distribution.reverse()
        return distribution
    
    def get_regional_statistics(self, top_n: int = 10) -> Dict[str, Any]:
        """
        Get statistics by region.
        
        Args:
            top_n: Number of top regions to return
        
        Returns:
            Regional statistics
        """
        try:
            all_incidents = self.rtree.get_all()
            
            # Group by region
            region_stats = defaultdict(lambda: {
                'count': 0,
                'total_area': 0,
                'severities': []
            })
            
            for inc in all_incidents:
                region = inc.get('properties', {}).get('region', 'unknown')
                area = inc.get('properties', {}).get('area_hectares', 0)
                severity = inc.get('properties', {}).get('severity', 0)
                
                region_stats[region]['count'] += 1
                region_stats[region]['total_area'] += area
                region_stats[region]['severities'].append(severity)
            
            # Calculate averages and sort
            results = []
            for region, stats in region_stats.items():
                avg_severity = sum(stats['severities']) / len(stats['severities'])
                results.append({
                    'region': region,
                    'incident_count': stats['count'],
                    'total_area_hectares': round(stats['total_area'], 2),
                    'avg_area_hectares': round(stats['total_area'] / stats['count'], 2),
                    'avg_severity': round(avg_severity, 2)
                })
            
            # Sort by incident count
            results.sort(key=lambda x: x['incident_count'], reverse=True)
            
            return {
                'top_regions': results[:top_n],
                'total_regions': len(results),
                'total_incidents': sum(r['incident_count'] for r in results)
            }
            
        except Exception as e:
            print(f"[ERROR] Regional statistics failed: {e}")
            return {}
    
    def get_severity_analysis(self) -> Dict[str, Any]:
        """
        Analyze severity distribution and patterns.
        
        Returns:
            Severity analysis data
        """
        try:
            all_incidents = self.rtree.get_all()
            
            severity_data = defaultdict(lambda: {
                'count': 0,
                'total_area': 0,
                'incidents': []
            })
            
            for inc in all_incidents:
                severity = inc.get('properties', {}).get('severity', 0)
                area = inc.get('properties', {}).get('area_hectares', 0)
                
                severity_data[severity]['count'] += 1
                severity_data[severity]['total_area'] += area
                severity_data[severity]['incidents'].append(inc)
            
            # Calculate statistics per severity
            severity_stats = {}
            severity_labels = {
                1: 'LOW',
                2: 'LOW-MEDIUM',
                3: 'MEDIUM',
                4: 'HIGH',
                5: 'CRITICAL'
            }
            
            for severity in range(1, 6):
                data = severity_data[severity]
                if data['count'] > 0:
                    severity_stats[severity] = {
                        'label': severity_labels[severity],
                        'count': data['count'],
                        'total_area_hectares': round(data['total_area'], 2),
                        'avg_area_hectares': round(data['total_area'] / data['count'], 2),
                        'percentage': round(data['count'] / len(all_incidents) * 100, 2)
                    }
            
            return {
                'severity_breakdown': severity_stats,
                'critical_count': severity_data[5]['count'],
                'high_or_critical_count': severity_data[4]['count'] + severity_data[5]['count'],
                'total_incidents': len(all_incidents)
            }
            
        except Exception as e:
            print(f"[ERROR] Severity analysis failed: {e}")
            return {}
    
    def get_cluster_analysis(self) -> Dict[str, Any]:
        """
        Analyze deforestation clusters and patterns.
        
        Returns:
            Cluster analysis data
        """
        try:
            clusters = self.graph.find_clusters_dfs()
            
            if not clusters:
                return {
                    'total_clusters': 0,
                    'message': 'No clusters found'
                }
            
            # Analyze each cluster
            cluster_stats = []
            for i, cluster_ids in enumerate(clusters):
                info = self.graph.get_cluster_info(cluster_ids)
                cluster_stats.append({
                    'cluster_id': i,
                    'size': info['size'],
                    'total_area_hectares': info['total_area_hectares'],
                    'avg_severity': info['avg_severity'],
                    'duration_days': info['date_range']['duration_days'],
                    'spread_rate': info['total_area_hectares'] / max(info['date_range']['duration_days'], 1)
                })
            
            # Sort by size
            cluster_stats.sort(key=lambda x: x['size'], reverse=True)
            
            # Identify hotspots (high-degree nodes)
            hotspots = self.graph.find_hotspots(top_n=10)
            
            return {
                'total_clusters': len(clusters),
                'largest_cluster_size': cluster_stats[0]['size'] if cluster_stats else 0,
                'avg_cluster_size': sum(c['size'] for c in cluster_stats) / len(cluster_stats),
                'cluster_details': cluster_stats[:10],  # Top 10
                'hotspot_nodes': [
                    {
                        'incident_id': node_id,
                        'connections': degree,
                        'incident': self.graph.nodes.get(node_id, {}).get('properties', {})
                    }
                    for node_id, degree in hotspots
                ],
                'spread_patterns': self.graph.detect_spread_patterns()
            }
            
        except Exception as e:
            print(f"[ERROR] Cluster analysis failed: {e}")
            return {}
    
    def get_area_analysis(self) -> Dict[str, Any]:
        """
        Analyze deforestation by area size.
        
        Returns:
            Area analysis data
        """
        try:
            all_incidents = self.rtree.get_all()
            
            if not all_incidents:
                return {}
            
            areas = [inc.get('properties', {}).get('area_hectares', 0) for inc in all_incidents]
            
            # Define area brackets
            brackets = {
                'small': (0, 5),
                'medium': (5, 20),
                'large': (20, 50),
                'very_large': (50, float('inf'))
            }
            
            bracket_counts = defaultdict(int)
            bracket_totals = defaultdict(float)
            
            for area in areas:
                for bracket_name, (min_area, max_area) in brackets.items():
                    if min_area <= area < max_area:
                        bracket_counts[bracket_name] += 1
                        bracket_totals[bracket_name] += area
                        break
            
            return {
                'total_area_hectares': round(sum(areas), 2),
                'avg_area_hectares': round(sum(areas) / len(areas), 2),
                'min_area_hectares': round(min(areas), 2),
                'max_area_hectares': round(max(areas), 2),
                'median_area_hectares': round(self._calculate_median(areas), 2),
                'area_distribution': {
                    bracket: {
                        'count': bracket_counts[bracket],
                        'total_area': round(bracket_totals[bracket], 2),
                        'percentage': round(bracket_counts[bracket] / len(all_incidents) * 100, 2)
                    }
                    for bracket in brackets.keys()
                }
            }
            
        except Exception as e:
            print(f"[ERROR] Area analysis failed: {e}")
            return {}
    
    def _calculate_median(self, values: List[float]) -> float:
        """Calculate median value."""
        if not values:
            return 0.0
        
        sorted_values = sorted(values)
        n = len(sorted_values)
        
        if n % 2 == 0:
            return (sorted_values[n//2 - 1] + sorted_values[n//2]) / 2
        else:
            return sorted_values[n//2]
    
    def predict_future_deforestation(
        self,
        months_ahead: int = 6
    ) -> Dict[str, Any]:
        """
        Simple linear prediction of future deforestation.
        
        Args:
            months_ahead: Number of months to predict
        
        Returns:
            Prediction data
        """
        try:
            # Get historical monthly data
            historical = self.get_temporal_trends(num_periods=12, period_type='month')
            
            if not historical.get('distribution'):
                return {
                    'status': 'insufficient_data',
                    'message': 'Not enough historical data for prediction'
                }
            
            counts = [period['count'] for period in historical['distribution']]
            
            # Calculate trend
            n = len(counts)
            x = list(range(n))
            x_mean = sum(x) / n
            y_mean = sum(counts) / n
            
            numerator = sum((x[i] - x_mean) * (counts[i] - y_mean) for i in range(n))
            denominator = sum((x[i] - x_mean) ** 2 for i in range(n))
            
            if denominator == 0:
                slope = 0
                intercept = y_mean
            else:
                slope = numerator / denominator
                intercept = y_mean - slope * x_mean
            
            # Predict future values
            predictions = []
            last_date = datetime.strptime(historical['distribution'][-1]['date'], '%Y-%m-%d')
            
            for i in range(1, months_ahead + 1):
                future_x = n + i - 1
                predicted_count = max(0, slope * future_x + intercept)  # No negative predictions
                
                future_date = last_date + timedelta(days=30 * i)
                predictions.append({
                    'date': future_date.strftime('%Y-%m-%d'),
                    'predicted_count': round(predicted_count, 0),
                    'confidence': self._calculate_confidence(i, months_ahead)
                })
            
            return {
                'status': 'success',
                'historical_data': historical['distribution'],
                'predictions': predictions,
                'trend': historical['trend_direction'],
                'model': {
                    'type': 'linear_regression',
                    'slope': round(slope, 4),
                    'intercept': round(intercept, 2)
                },
                'warning': 'Predictions are based on simple linear model and should be used for reference only'
            }
            
        except Exception as e:
            print(f"[ERROR] Prediction failed: {e}")
            return {}
    
    def _calculate_confidence(self, period_ahead: int, max_periods: int) -> str:
        """Calculate confidence level for prediction."""
        ratio = period_ahead / max_periods
        
        if ratio <= 0.33:
            return 'high'
        elif ratio <= 0.66:
            return 'medium'
        else:
            return 'low'
    
    def generate_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive analytics report.
        
        Returns:
            Complete analytics report
        """
        try:
            return {
                'generated_at': datetime.now().isoformat(),
                'summary': self.get_summary_statistics(),
                'temporal_trends': self.get_temporal_trends(),
                'regional_statistics': self.get_regional_statistics(),
                'severity_analysis': self.get_severity_analysis(),
                'cluster_analysis': self.get_cluster_analysis(),
                'area_analysis': self.get_area_analysis(),
                'predictions': self.predict_future_deforestation()
            }
        except Exception as e:
            print(f"[ERROR] Report generation failed: {e}")
            return {}