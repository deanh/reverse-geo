"""
Core reverse geocoding functionality.
"""

import os
from dataclasses import dataclass
from typing import Optional, Dict, Any
import psycopg2
from psycopg2.pool import SimpleConnectionPool
from dotenv import load_dotenv


@dataclass
class GeocodedLocation:
    """Result of a reverse geocode query."""
    latitude: float
    longitude: float
    country: Optional[str] = None
    country_code: Optional[str] = None
    state: Optional[str] = None
    state_code: Optional[str] = None
    city: Optional[str] = None
    city_code: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'latitude': self.latitude,
            'longitude': self.longitude,
            'country': self.country,
            'country_code': self.country_code,
            'state': self.state,
            'state_code': self.state_code,
            'city': self.city,
            'city_code': self.city_code,
        }


class ReverseGeocoder:
    """
    Reverse geocoder using PostGIS.

    Usage:
        geocoder = ReverseGeocoder()
        location = geocoder.lookup(40.730610, -73.935242)
        print(f"City: {location.city}, State: {location.state}, Country: {location.country}")
    """

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        database: Optional[str] = None,
        min_conn: int = 1,
        max_conn: int = 10
    ):
        """
        Initialize the reverse geocoder.

        Args:
            host: Database host (defaults to DB_HOST env var or 'localhost')
            port: Database port (defaults to DB_PORT env var or '5432')
            user: Database user (defaults to DB_USER env var or 'postgres')
            password: Database password (defaults to DB_PASSWORD env var)
            database: Database name (defaults to DB_NAME env var or 'reverse_geo')
            min_conn: Minimum connections in pool
            max_conn: Maximum connections in pool
        """
        # Load environment variables
        load_dotenv()

        # Database configuration
        self.db_config = {
            'host': host or os.getenv('DB_HOST', 'localhost'),
            'port': port or os.getenv('DB_PORT', '5432'),
            'user': user or os.getenv('DB_USER', 'postgres'),
            'password': password or os.getenv('DB_PASSWORD', ''),
            'database': database or os.getenv('DB_NAME', 'reverse_geo')
        }

        # Create connection pool
        self.pool = SimpleConnectionPool(
            min_conn,
            max_conn,
            **self.db_config
        )

    def lookup(self, latitude: float, longitude: float) -> GeocodedLocation:
        """
        Reverse geocode a latitude/longitude coordinate.

        Args:
            latitude: Latitude (e.g., 40.730610)
            longitude: Longitude (e.g., -73.935242)

        Returns:
            GeocodedLocation with country, state, and city information

        Note:
            Input is (latitude, longitude) but PostGIS uses (longitude, latitude) order.
        """
        conn = self.pool.getconn()
        try:
            cursor = conn.cursor()

            # Query for all admin levels
            # Note: PostGIS uses (lon, lat) order, not (lat, lon)
            cursor.execute("""
                SELECT
                    name,
                    admin_level,
                    iso_code,
                    country_code
                FROM boundaries
                WHERE ST_Contains(geometry, ST_SetSRID(ST_Point(%s, %s), 4326))
                ORDER BY admin_level
            """, (longitude, latitude))

            results = cursor.fetchall()
            cursor.close()

            # Parse results by admin level
            location = GeocodedLocation(latitude=latitude, longitude=longitude)

            for name, admin_level, iso_code, country_code in results:
                if admin_level == 2:  # Country
                    location.country = name
                    location.country_code = iso_code or country_code
                elif admin_level == 4:  # State/Province
                    location.state = name
                    location.state_code = iso_code
                elif admin_level == 8:  # City/Municipality
                    location.city = name
                    location.city_code = iso_code

            return location

        finally:
            self.pool.putconn(conn)

    def lookup_batch(self, coordinates: list[tuple[float, float]]) -> list[GeocodedLocation]:
        """
        Reverse geocode multiple coordinates in batch.

        Args:
            coordinates: List of (latitude, longitude) tuples

        Returns:
            List of GeocodedLocation objects
        """
        return [self.lookup(lat, lon) for lat, lon in coordinates]

    def close(self):
        """Close all database connections."""
        if self.pool:
            self.pool.closeall()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
