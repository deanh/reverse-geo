"""
Reverse Geocoder - Simple reverse geocoding using OSM data and PostGIS.
"""

from .geocoder import ReverseGeocoder, GeocodedLocation

__version__ = "0.1.0"
__all__ = ["ReverseGeocoder", "GeocodedLocation"]
