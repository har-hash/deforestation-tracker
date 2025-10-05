"""
region.py
---------
Data models for geographic regions and hierarchical region management.
Supports multi-level hierarchy: Country -> State -> District -> Locality
"""

from typing import Optional, Dict, Any, List
from datetime import datetime
import json
import uuid

class Region:
    """
    Geographic region data model.
    Represents a named geographic area with optional hierarchy.
    """
    
    def __init__(
        self,
        region_id: str,
        name: str,
        level: int = 0,
        parent_id: Optional[str] = None,
        bbox: Optional[tuple] = None,
        center: Optional[Dict[str, float]] = None,
        properties: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize region.
        
        Args:
            region_id: Unique identifier
            name: Region name
            level: Hierarchy level (0=country, 1=state, 2=district, etc.)
            parent_id: ID of parent region (None for top-level)
            bbox: Bounding box (minx, miny, maxx, maxy)
            center: {'lon': float, 'lat': float}
            properties: Additional properties
        """
        self.id = region_id
        self.name = name
        self.level = level
        self.parent_id = parent_id
        self.bbox = bbox
        self.center = center
        
        # Default properties
        self.properties = properties or {}
        self._set_defaults()
        
        # Statistics
        self.incident_count = self.properties.get('incident_count', 0)
        self.total_area_lost = self.properties.get('total_area_lost', 0)
        self.created_at = datetime.now().isoformat()
    
    def _set_defaults(self):
        """Set default property values."""
        defaults = {
            'country': None,
            'state': None,
            'district': None,
            'population': None,
            'area_sq_km': None,
            'protected_status': False,
            'incident_count': 0,
            'total_area_lost': 0,
            'last_updated': datetime.now().strftime('%Y-%m-%d')
        }
        
        for key, value in defaults.items():
            if key not in self.properties:
                self.properties[key] = value
    
    def get_full_path(self) -> str:
        """
        Get hierarchical path (e.g., "Brazil/Amazonas/Manaus").
        Note: Requires RegionHierarchy to build full path.
        
        Returns:
            Path string
        """
        return self.name  # Base implementation
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert region to dictionary.
        
        Returns:
            Dictionary representation
        """
        return {
            'id': self.id,
            'name': self.name,
            'level': self.level,
            'parent_id': self.parent_id,
            'bbox': self.bbox,
            'center': self.center,
            'incident_count': self.incident_count,
            'total_area_lost': self.total_area_lost,
            'created_at': self.created_at,
            'properties': self.properties
        }
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Region':
        """
        Create region from dictionary.
        
        Args:
            data: Dictionary with region data
            
        Returns:
            Region instance
        """
        return cls(
            region_id=data.get('id', str(uuid.uuid4())),
            name=data['name'],
            level=data.get('level', 0),
            parent_id=data.get('parent_id'),
            bbox=tuple(data['bbox']) if data.get('bbox') else None,
            center=data.get('center'),
            properties=data.get('properties', {})
        )
    
    def update_statistics(self, incident_count: int = None, total_area_lost: float = None):
        """
        Update region statistics.
        
        Args:
            incident_count: New incident count
            total_area_lost: New total area lost (hectares)
        """
        if incident_count is not None:
            self.incident_count = incident_count
            self.properties['incident_count'] = incident_count
        
        if total_area_lost is not None:
            self.total_area_lost = total_area_lost
            self.properties['total_area_lost'] = total_area_lost
        
        self.properties['last_updated'] = datetime.now().strftime('%Y-%m-%d')
    
    def increment_incidents(self, area_hectares: float = 0):
        """
        Increment incident count and area.
        
        Args:
            area_hectares: Area of new incident
        """
        self.incident_count += 1
        self.total_area_lost += area_hectares
        self.properties['incident_count'] = self.incident_count
        self.properties['total_area_lost'] = self.total_area_lost
        self.properties['last_updated'] = datetime.now().strftime('%Y-%m-%d')
    
    def is_protected(self) -> bool:
        """Check if region has protected status."""
        return self.properties.get('protected_status', False)
    
    def get_level_name(self) -> str:
        """
        Get human-readable level name.
        
        Returns:
            Level name (e.g., "Country", "State")
        """
        level_names = {
            0: 'Country',
            1: 'State/Province',
            2: 'District/County',
            3: 'Locality/Municipality',
            4: 'Village/Settlement'
        }
        return level_names.get(self.level, f'Level {self.level}')
    
    def __repr__(self):
        return f"Region(id={self.id}, name={self.name}, level={self.level})"
    
    def __str__(self):
        return (f"Region: {self.name}\n"
                f"  Level: {self.get_level_name()}\n"
                f"  Incidents: {self.incident_count}\n"
                f"  Area Lost: {self.total_area_lost:.2f} ha")


class RegionHierarchy:
    """
    Manages hierarchical relationships between regions.
    Provides tree-like navigation and path resolution.
    """
    
    def __init__(self):
        """Initialize empty hierarchy."""
        self.regions = {}  # {region_id: Region}
        self.children_map = {}  # {parent_id: [child_ids]}
        self.path_cache = {}  # {region_id: full_path}
        print("[INFO] RegionHierarchy initialized")
    
    def add_region(self, region: Region) -> bool:
        """
        Add region to hierarchy.
        
        Args:
            region: Region to add
            
        Returns:
            Success status
        """
        try:
            # Store region
            self.regions[region.id] = region
            
            # Update children map
            if region.parent_id:
                if region.parent_id not in self.children_map:
                    self.children_map[region.parent_id] = []
                self.children_map[region.parent_id].append(region.id)
            
            # Invalidate path cache for this region and descendants
            self._invalidate_path_cache(region.id)
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to add region: {e}")
            return False
    
    def get_region(self, region_id: str) -> Optional[Region]:
        """Get region by ID."""
        return self.regions.get(region_id)
    
    def get_region_by_name(self, name: str, level: Optional[int] = None) -> Optional[Region]:
        """
        Find region by name.
        
        Args:
            name: Region name (case-insensitive)
            level: Optional level filter
            
        Returns:
            First matching region or None
        """
        name_lower = name.lower()
        
        for region in self.regions.values():
            if region.name.lower() == name_lower:
                if level is None or region.level == level:
                    return region
        
        return None
    
    def get_children(self, region_id: str) -> List[Region]:
        """
        Get direct children of a region.
        
        Args:
            region_id: Parent region ID
            
        Returns:
            List of child regions
        """
        child_ids = self.children_map.get(region_id, [])
        return [self.regions[cid] for cid in child_ids if cid in self.regions]
    
    def get_parent(self, region_id: str) -> Optional[Region]:
        """
        Get parent region.
        
        Args:
            region_id: Child region ID
            
        Returns:
            Parent region or None
        """
        region = self.regions.get(region_id)
        if region and region.parent_id:
            return self.regions.get(region.parent_id)
        return None
    
    def get_ancestors(self, region_id: str) -> List[Region]:
        """
        Get all ancestors up to root.
        
        Args:
            region_id: Starting region ID
            
        Returns:
            List of ancestor regions (closest to farthest)
        """
        ancestors = []
        current = self.get_parent(region_id)
        
        while current:
            ancestors.append(current)
            current = self.get_parent(current.id)
        
        return ancestors
    
    def get_descendants(self, region_id: str) -> List[Region]:
        """
        Get all descendants recursively.
        
        Args:
            region_id: Parent region ID
            
        Returns:
            List of all descendant regions
        """
        descendants = []
        
        def collect_descendants(rid):
            children = self.get_children(rid)
            for child in children:
                descendants.append(child)
                collect_descendants(child.id)
        
        collect_descendants(region_id)
        return descendants
    
    def get_full_path(self, region_id: str) -> str:
        """
        Get full hierarchical path for region.
        
        Args:
            region_id: Region ID
            
        Returns:
            Path string (e.g., "Brazil/Amazonas/Manaus")
        """
        # Check cache
        if region_id in self.path_cache:
            return self.path_cache[region_id]
        
        region = self.regions.get(region_id)
        if not region:
            return ""
        
        # Build path from ancestors
        path_parts = [region.name]
        ancestors = self.get_ancestors(region_id)
        
        for ancestor in reversed(ancestors):
            path_parts.insert(0, ancestor.name)
        
        path = "/".join(path_parts)
        
        # Cache it
        self.path_cache[region_id] = path
        
        return path
    
    def _invalidate_path_cache(self, region_id: str):
        """Invalidate path cache for region and descendants."""
        if region_id in self.path_cache:
            del self.path_cache[region_id]
        
        for child in self.get_children(region_id):
            self._invalidate_path_cache(child.id)
    
    def get_regions_by_level(self, level: int) -> List[Region]:
        """
        Get all regions at specific hierarchy level.
        
        Args:
            level: Hierarchy level
            
        Returns:
            List of regions
        """
        return [r for r in self.regions.values() if r.level == level]
    
    def get_root_regions(self) -> List[Region]:
        """Get all top-level (root) regions."""
        return [r for r in self.regions.values() if r.parent_id is None]
    
    def update_statistics_recursive(self, region_id: str):
        """
        Update statistics for region and all ancestors.
        Aggregates child statistics upward.
        
        Args:
            region_id: Starting region ID
        """
        region = self.regions.get(region_id)
        if not region:
            return
        
        # Calculate statistics from children
        children = self.get_children(region_id)
        
        if children:
            total_incidents = sum(c.incident_count for c in children)
            total_area = sum(c.total_area_lost for c in children)
            
            region.update_statistics(total_incidents, total_area)
        
        # Recurse to parent
        if region.parent_id:
            self.update_statistics_recursive(region.parent_id)
    
    def get_statistics_summary(self) -> Dict[str, Any]:
        """
        Get hierarchy statistics.
        
        Returns:
            Summary dictionary
        """
        total_regions = len(self.regions)
        
        # Count by level
        level_counts = {}
        for region in self.regions.values():
            level_counts[region.level] = level_counts.get(region.level, 0) + 1
        
        # Total incidents
        total_incidents = sum(r.incident_count for r in self.regions.values())
        total_area_lost = sum(r.total_area_lost for r in self.regions.values())
        
        return {
            'total_regions': total_regions,
            'levels': len(level_counts),
            'regions_by_level': level_counts,
            'total_incidents': total_incidents,
            'total_area_lost_hectares': round(total_area_lost, 2)
        }
    
    def clear(self):
        """Clear all regions."""
        self.regions.clear()
        self.children_map.clear()
        self.path_cache.clear()
        print("[INFO] RegionHierarchy cleared")


class RegionManager:
    """
    High-level manager for region operations.
    Combines Region and RegionHierarchy functionality.
    """
    
    def __init__(self):
        """Initialize region manager."""
        self.hierarchy = RegionHierarchy()
        print("[INFO] RegionManager initialized")
    
    def create_region(
        self,
        name: str,
        level: int = 0,
        parent_name: Optional[str] = None,
        **kwargs
    ) -> Optional[Region]:
        """
        Create and add a new region.
        
        Args:
            name: Region name
            level: Hierarchy level
            parent_name: Name of parent region (optional)
            **kwargs: Additional region properties
            
        Returns:
            Created region or None on failure
        """
        try:
            # Find parent if specified
            parent_id = None
            if parent_name:
                parent = self.hierarchy.get_region_by_name(parent_name)
                if parent:
                    parent_id = parent.id
                    level = parent.level + 1  # Auto-set level
            
            # Create region
            region = Region(
                region_id=str(uuid.uuid4()),
                name=name,
                level=level,
                parent_id=parent_id,
                **kwargs
            )
            
            # Add to hierarchy
            if self.hierarchy.add_region(region):
                return region
            
            return None
            
        except Exception as e:
            print(f"[ERROR] Failed to create region: {e}")
            return None
    
    def import_hierarchical_path(
        self,
        path: str,
        separator: str = '/',
        **kwargs
    ) -> Optional[Region]:
        """
        Import region from hierarchical path.
        Creates all intermediate regions if needed.
        
        Args:
            path: Hierarchical path (e.g., "Brazil/Amazonas/Manaus")
            separator: Path separator
            **kwargs: Properties for leaf region
            
        Returns:
            Leaf region
        """
        try:
            parts = [p.strip() for p in path.split(separator) if p.strip()]
            
            if not parts:
                return None
            
            parent_region = None
            
            for level, part in enumerate(parts):
                # Check if region exists
                existing = self.hierarchy.get_region_by_name(
                    part,
                    level=level
                )
                
                if existing:
                    parent_region = existing
                else:
                    # Create new region
                    is_leaf = (level == len(parts) - 1)
                    props = kwargs if is_leaf else {}
                    
                    parent_region = self.create_region(
                        name=part,
                        level=level,
                        parent_name=parent_region.name if parent_region else None,
                        properties=props
                    )
            
            return parent_region
            
        except Exception as e:
            print(f"[ERROR] Failed to import path: {e}")
            return None
    
    def add_incident_to_region(
        self,
        region_name: str,
        area_hectares: float = 0
    ) -> bool:
        """
        Record incident in region and update statistics.
        
        Args:
            region_name: Name of region
            area_hectares: Area of incident
            
        Returns:
            Success status
        """
        try:
            region = self.hierarchy.get_region_by_name(region_name)
            
            if not region:
                return False
            
            # Update region
            region.increment_incidents(area_hectares)
            
            # Update ancestors
            self.hierarchy.update_statistics_recursive(region.id)
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to add incident: {e}")
            return False
    
    def get_hotspot_regions(self, top_n: int = 10) -> List[Region]:
        """
        Get regions with most incidents.
        
        Args:
            top_n: Number of regions to return
            
        Returns:
            List of regions sorted by incident count
        """
        all_regions = list(self.hierarchy.regions.values())
        all_regions.sort(key=lambda r: r.incident_count, reverse=True)
        return all_regions[:top_n]
    
    def get_regions_above_threshold(
        self,
        min_incidents: int = None,
        min_area_lost: float = None
    ) -> List[Region]:
        """
        Get regions above incident/area thresholds.
        
        Args:
            min_incidents: Minimum incident count
            min_area_lost: Minimum area lost (hectares)
            
        Returns:
            Filtered regions
        """
        results = []
        
        for region in self.hierarchy.regions.values():
            if min_incidents and region.incident_count < min_incidents:
                continue
            if min_area_lost and region.total_area_lost < min_area_lost:
                continue
            
            results.append(region)
        
        results.sort(key=lambda r: r.incident_count, reverse=True)
        return results
    
    def export_hierarchy(self) -> Dict[str, Any]:
        """
        Export entire hierarchy as nested dictionary.
        
        Returns:
            Nested hierarchy structure
        """
        def build_tree(region_id):
            region = self.hierarchy.get_region(region_id)
            if not region:
                return None
            
            tree = region.to_dict()
            children = self.hierarchy.get_children(region_id)
            
            if children:
                tree['children'] = [build_tree(c.id) for c in children]
            
            return tree
        
        # Build from roots
        roots = self.hierarchy.get_root_regions()
        return {
            'regions': [build_tree(r.id) for r in roots],
            'statistics': self.hierarchy.get_statistics_summary()
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics."""
        return self.hierarchy.get_statistics_summary()