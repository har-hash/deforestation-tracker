"""
Services Package
---------------
Business logic layer for deforestation detection and analysis.
Orchestrates data flow between GEE processing, DSA structures, and API endpoints.
"""

from .detection_service import DetectionService
from .query_service import QueryService
from .analytics_service import AnalyticsService
from .alert_service import AlertService
from .data_service import DataService

__all__ = [
    'DetectionService',
    'QueryService',
    'AnalyticsService',
    'AlertService',
    'DataService'
]

__version__ = '1.0.0'