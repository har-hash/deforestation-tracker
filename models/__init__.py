"""
Models Package
-------------
Data models for deforestation incidents and geographic regions.
Provides structured classes for consistent data representation.
"""

from .incident import Incident, IncidentBuilder, IncidentValidator
from .region import Region, RegionHierarchy, RegionManager

__all__ = [
    'Incident',
    'IncidentBuilder',
    'IncidentValidator',
    'Region',
    'RegionHierarchy',
    'RegionManager'
]

__version__ = '1.0.0'