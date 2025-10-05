"""
incident.py
----------
Data model for deforestation incidents.
Provides structured representation, validation, and builder pattern.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
import uuid
import json
from shapely.geometry import shape, mapping

class Incident:
    """
    Deforestation incident data model.
    Represents a single detected deforestation event with spatial and temporal attributes.
    """
    
    def __init__(
        self,
        incident_id: str,
        geometry: Dict[str, Any],
        date_detected: str,
        area_hectares: float,
        severity: int,
        centroid: Dict[str, float],
        properties: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize incident.
        
        Args:
            incident_id: Unique identifier
            geometry: GeoJSON geometry (Polygon/MultiPolygon)
            date_detected: Detection date (YYYY-MM-DD or ISO format)
            area_hectares: Deforested area in hectares
            severity: Severity level (1-5)
            centroid: {'lon': float, 'lat': float}
            properties: Additional properties
        """
        self.id = incident_id
        self.geometry = geometry
        self.date_detected = self._parse_date(date_detected)
        self.area_hectares = float(area_hectares)
        self.severity = int(severity)
        self.centroid = centroid
        
        # Default properties
        self.properties = properties or {}
        self._set_defaults()
        
        # Calculated fields
        self.area_sqm = self.area_hectares * 10000
        self.severity_label = self._get_severity_label()
        self.timestamp = datetime.now().isoformat()
    
    def _parse_date(self, date_input):
        """Parse date string to consistent ISO format."""
        try:
            if isinstance(date_input, datetime):
                return date_input.strftime('%Y-%m-%d')
            elif isinstance(date_input, str):
                # Try parsing and reformatting
                dt = datetime.fromisoformat(str(date_input).replace('Z', '+00:00'))
                return dt.strftime('%Y-%m-%d')
            else:
                return datetime.now().strftime('%Y-%m-%d')
        except:
            return datetime.now().strftime('%Y-%m-%d')
    
    def _set_defaults(self):
        """Set default property values if not provided."""
        defaults = {
            'detection_method': 'NDVI_comparison',
            'sensor': 'Sentinel-2',
            'status': 'unverified',
            'confidence': 'medium',
            'region': 'unknown',
            'notes': '',
            'verified_by': None,
            'verification_date': None
        }
        
        for key, value in defaults.items():
            if key not in self.properties:
                self.properties[key] = value
    
    def _get_severity_label(self):
        """Convert severity number to label."""
        labels = {
            1: 'LOW',
            2: 'LOW-MEDIUM',
            3: 'MEDIUM',
            4: 'HIGH',
            5: 'CRITICAL'
        }
        return labels.get(self.severity, 'UNKNOWN')
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert incident to dictionary.
        
        Returns:
            Dictionary representation
        """
        return {
            'id': self.id,
            'type': 'Feature',
            'geometry': self.geometry,
            'properties': {
                'id': self.id,
                'date_detected': self.date_detected,
                'timestamp': self.timestamp,
                'area_hectares': self.area_hectares,
                'area_sqm': self.area_sqm,
                'severity': self.severity,
                'severity_label': self.severity_label,
                'centroid': self.centroid,
                **self.properties
            }
        }
    
    def to_geojson(self) -> Dict[str, Any]:
        """
        Convert to GeoJSON Feature format.
        
        Returns:
            GeoJSON Feature dictionary
        """
        return self.to_dict()
    
    def to_json(self) -> str:
        """
        Convert to JSON string.
        
        Returns:
            JSON string
        """
        return json.dumps(self.to_dict(), indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Incident':
        """
        Create incident from dictionary.
        
        Args:
            data: Dictionary with incident data
            
        Returns:
            Incident instance
        """
        props = data.get('properties', {})
        
        return cls(
            incident_id=data.get('id') or props.get('id') or str(uuid.uuid4()),
            geometry=data.get('geometry', {}),
            date_detected=props.get('date_detected', datetime.now().strftime('%Y-%m-%d')),
            area_hectares=props.get('area_hectares', 0),
            severity=props.get('severity', 1),
            centroid=props.get('centroid', {'lon': 0, 'lat': 0}),
            properties={k: v for k, v in props.items() 
                       if k not in ['id', 'date_detected', 'area_hectares', 'severity', 'centroid']}
        )
    
    @classmethod
    def from_geojson_feature(cls, feature: Dict[str, Any]) -> 'Incident':
        """
        Create incident from GeoJSON feature.
        
        Args:
            feature: GeoJSON Feature dictionary
            
        Returns:
            Incident instance
        """
        return cls.from_dict(feature)
    
    def update_severity(self, new_severity: int):
        """Update severity level."""
        if 1 <= new_severity <= 5:
            self.severity = new_severity
            self.severity_label = self._get_severity_label()
            return True
        return False
    
    def update_status(self, new_status: str, verified_by: Optional[str] = None):
        """
        Update verification status.
        
        Args:
            new_status: New status (e.g., 'verified', 'false_positive')
            verified_by: Name/ID of verifier
        """
        self.properties['status'] = new_status
        if verified_by:
            self.properties['verified_by'] = verified_by
            self.properties['verification_date'] = datetime.now().strftime('%Y-%m-%d')
    
    def add_note(self, note: str):
        """Add a note to the incident."""
        if 'notes' not in self.properties:
            self.properties['notes'] = note
        else:
            self.properties['notes'] += f"\n{note}"
    
    def get_age_days(self) -> int:
        """
        Get age of incident in days.
        
        Returns:
            Days since detection
        """
        try:
            detected = datetime.strptime(self.date_detected, '%Y-%m-%d')
            age = (datetime.now() - detected).days
            return age
        except:
            return 0
    
    def is_recent(self, days: int = 30) -> bool:
        """
        Check if incident is recent.
        
        Args:
            days: Threshold in days
            
        Returns:
            True if detected within last N days
        """
        return self.get_age_days() <= days
    
    def is_critical(self) -> bool:
        """Check if incident is critical severity."""
        return self.severity == 5
    
    def is_verified(self) -> bool:
        """Check if incident has been verified."""
        return self.properties.get('status') == 'verified'
    
    def __repr__(self):
        return f"Incident(id={self.id}, area={self.area_hectares}ha, severity={self.severity_label})"
    
    def __str__(self):
        return (f"Deforestation Incident {self.id}\n"
                f"  Date: {self.date_detected}\n"
                f"  Area: {self.area_hectares} hectares\n"
                f"  Severity: {self.severity_label}\n"
                f"  Location: {self.centroid['lat']:.4f}, {self.centroid['lon']:.4f}\n"
                f"  Status: {self.properties.get('status', 'unknown')}")


class IncidentBuilder:
    """
    Builder pattern for constructing Incident objects.
    Provides fluent interface for step-by-step construction.
    """
    
    def __init__(self):
        """Initialize builder with default values."""
        self._id = None
        self._geometry = None
        self._date_detected = None
        self._area_hectares = 0
        self._severity = 1
        self._centroid = None
        self._properties = {}
    
    def with_id(self, incident_id: str) -> 'IncidentBuilder':
        """Set incident ID."""
        self._id = incident_id
        return self
    
    def with_geometry(self, geometry: Dict[str, Any]) -> 'IncidentBuilder':
        """Set geometry."""
        self._geometry = geometry
        return self
    
    def with_date(self, date: str) -> 'IncidentBuilder':
        """Set detection date."""
        self._date_detected = date
        return self
    
    def with_area(self, area_hectares: float) -> 'IncidentBuilder':
        """Set area."""
        self._area_hectares = area_hectares
        return self
    
    def with_severity(self, severity: int) -> 'IncidentBuilder':
        """Set severity (1-5)."""
        self._severity = severity
        return self
    
    def with_centroid(self, lon: float, lat: float) -> 'IncidentBuilder':
        """Set centroid coordinates."""
        self._centroid = {'lon': lon, 'lat': lat}
        return self
    
    def with_property(self, key: str, value: Any) -> 'IncidentBuilder':
        """Add custom property."""
        self._properties[key] = value
        return self
    
    def with_properties(self, properties: Dict[str, Any]) -> 'IncidentBuilder':
        """Set multiple properties."""
        self._properties.update(properties)
        return self
    
    def with_region(self, region: str) -> 'IncidentBuilder':
        """Set region name."""
        self._properties['region'] = region
        return self
    
    def with_ndvi_change(self, ndvi_change: float) -> 'IncidentBuilder':
        """Set NDVI change value."""
        self._properties['ndvi_change'] = ndvi_change
        return self
    
    def build(self) -> Incident:
        """
        Build and return Incident instance.
        
        Returns:
            Constructed Incident
            
        Raises:
            ValueError: If required fields are missing
        """
        # Generate ID if not provided
        if not self._id:
            self._id = str(uuid.uuid4())
        
        # Validate required fields
        if not self._geometry:
            raise ValueError("Geometry is required")
        
        if not self._date_detected:
            self._date_detected = datetime.now().strftime('%Y-%m-%d')
        
        # Calculate centroid if not provided
        if not self._centroid:
            try:
                geom = shape(self._geometry)
                centroid = geom.centroid
                self._centroid = {'lon': centroid.x, 'lat': centroid.y}
            except:
                self._centroid = {'lon': 0, 'lat': 0}
        
        return Incident(
            incident_id=self._id,
            geometry=self._geometry,
            date_detected=self._date_detected,
            area_hectares=self._area_hectares,
            severity=self._severity,
            centroid=self._centroid,
            properties=self._properties
        )


class IncidentValidator:
    """
    Validator for incident data.
    Checks data integrity and consistency.
    """
    
    @staticmethod
    def validate(incident: Incident) -> tuple[bool, List[str]]:
        """
        Validate incident data.
        
        Args:
            incident: Incident to validate
            
        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        errors = []
        
        # Check ID
        if not incident.id:
            errors.append("Missing incident ID")
        
        # Check geometry
        if not incident.geometry:
            errors.append("Missing geometry")
        else:
            try:
                geom = shape(incident.geometry)
                if not geom.is_valid:
                    errors.append("Invalid geometry")
            except Exception as e:
                errors.append(f"Geometry error: {e}")
        
        # Check area
        if incident.area_hectares <= 0:
            errors.append("Area must be positive")
        elif incident.area_hectares > 100000:
            errors.append("Area suspiciously large (>100,000 ha)")
        
        # Check severity
        if not 1 <= incident.severity <= 5:
            errors.append("Severity must be between 1 and 5")
        
        # Check date
        try:
            date = datetime.strptime(incident.date_detected, '%Y-%m-%d')
            if date > datetime.now():
                errors.append("Detection date cannot be in the future")
        except:
            errors.append("Invalid date format")
        
        # Check centroid
        if not incident.centroid or 'lon' not in incident.centroid or 'lat' not in incident.centroid:
            errors.append("Missing or invalid centroid")
        else:
            lon = incident.centroid['lon']
            lat = incident.centroid['lat']
            if not -180 <= lon <= 180:
                errors.append("Longitude out of range")
            if not -90 <= lat <= 90:
                errors.append("Latitude out of range")
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    @staticmethod
    def validate_dict(data: Dict[str, Any]) -> tuple[bool, List[str]]:
        """
        Validate incident dictionary before creating Incident object.
        
        Args:
            data: Dictionary with incident data
            
        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        try:
            incident = Incident.from_dict(data)
            return IncidentValidator.validate(incident)
        except Exception as e:
            return False, [f"Failed to parse incident: {e}"]
    
    @staticmethod
    def validate_batch(incidents: List[Incident]) -> Dict[str, Any]:
        """
        Validate multiple incidents and return summary.
        
        Args:
            incidents: List of incidents
            
        Returns:
            Validation summary dictionary
        """
        valid_count = 0
        invalid_count = 0
        all_errors = []
        
        for i, incident in enumerate(incidents):
            is_valid, errors = IncidentValidator.validate(incident)
            
            if is_valid:
                valid_count += 1
            else:
                invalid_count += 1
                all_errors.append({
                    'incident_id': incident.id,
                    'index': i,
                    'errors': errors
                })
        
        return {
            'total': len(incidents),
            'valid': valid_count,
            'invalid': invalid_count,
            'errors': all_errors,
            'success_rate': valid_count / len(incidents) if incidents else 0
        }