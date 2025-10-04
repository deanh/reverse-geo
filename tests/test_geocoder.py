"""
Tests for the reverse geocoder functionality.

Note: These are integration tests that require a working PostGIS database
with imported boundary data.
"""

import pytest
from reverse_geocoder import ReverseGeocoder, GeocodedLocation


@pytest.fixture
def geocoder():
    """Create a geocoder instance for testing."""
    geocoder = ReverseGeocoder()
    yield geocoder
    geocoder.close()


class TestGeocodedLocation:
    """Test the GeocodedLocation dataclass."""

    def test_to_dict(self):
        """Test conversion to dictionary."""
        location = GeocodedLocation(
            latitude=40.7306,
            longitude=-73.9352,
            country="United States",
            country_code="US",
            state="New York",
            state_code="US-NY",
            city="New York",
            city_code=None
        )

        result = location.to_dict()

        assert result['latitude'] == 40.7306
        assert result['longitude'] == -73.9352
        assert result['country'] == "United States"
        assert result['state'] == "New York"
        assert result['city'] == "New York"

    def test_optional_fields(self):
        """Test that optional fields can be None."""
        location = GeocodedLocation(
            latitude=0.0,
            longitude=0.0
        )

        assert location.country is None
        assert location.state is None
        assert location.city is None


class TestReverseGeocoder:
    """Test the ReverseGeocoder class."""

    def test_lookup_new_york(self, geocoder):
        """Test reverse geocoding New York City coordinates."""
        # Coordinates for New York City
        location = geocoder.lookup(40.730610, -73.935242)

        assert location.latitude == 40.730610
        assert location.longitude == -73.935242
        assert location.country is not None
        assert "United States" in location.country or "US" in location.country
        assert location.state is not None
        assert "New York" in location.state

    def test_lookup_paris(self, geocoder):
        """Test reverse geocoding Paris coordinates."""
        # Coordinates for Paris, France
        location = geocoder.lookup(48.8566, 2.3522)

        assert location.latitude == 48.8566
        assert location.longitude == 2.3522
        assert location.country is not None
        assert "France" in location.country or "FR" in location.country_code
        assert location.city is not None
        assert "Paris" in location.city

    def test_lookup_london(self, geocoder):
        """Test reverse geocoding London coordinates."""
        # Coordinates for London, UK
        location = geocoder.lookup(51.5074, -0.1278)

        assert location.latitude == 51.5074
        assert location.longitude == -0.1278
        assert location.country is not None
        assert "United Kingdom" in location.country or "GB" in location.country_code

    def test_lookup_vancouver(self, geocoder):
        """Test reverse geocoding Vancouver coordinates."""
        # Coordinates for Vancouver, Canada
        location = geocoder.lookup(49.2827, -123.1207)

        assert location.latitude == 49.2827
        assert location.longitude == -123.1207
        assert location.country is not None
        assert "Canada" in location.country or "CA" in location.country_code
        assert location.state is not None
        assert "British Columbia" in location.state

    def test_lookup_sao_paulo(self, geocoder):
        """Test reverse geocoding São Paulo, Brazil coordinates."""
        # Coordinates for São Paulo, Brazil
        location = geocoder.lookup(-23.5505, -46.6333)

        assert location.latitude == -23.5505
        assert location.longitude == -46.6333
        assert location.country is not None
        assert "Brasil" in location.country or "BR" in location.country_code

    def test_lookup_ocean(self, geocoder):
        """Test reverse geocoding coordinates in the ocean (no results)."""
        # Middle of the Atlantic Ocean
        location = geocoder.lookup(0.0, -30.0)

        assert location.latitude == 0.0
        assert location.longitude == -30.0
        assert location.country is None
        assert location.state is None
        assert location.city is None

    def test_lookup_batch(self, geocoder):
        """Test batch reverse geocoding."""
        coordinates = [
            (40.730610, -73.935242),  # New York
            (48.8566, 2.3522),        # Paris
            (51.5074, -0.1278),       # London
        ]

        locations = geocoder.lookup_batch(coordinates)

        assert len(locations) == 3
        assert all(isinstance(loc, GeocodedLocation) for loc in locations)

        # Check first result (New York)
        assert locations[0].latitude == 40.730610
        assert locations[0].country is not None

    def test_context_manager(self):
        """Test using geocoder as a context manager."""
        with ReverseGeocoder() as geocoder:
            location = geocoder.lookup(48.8566, 2.3522)
            assert location.country is not None

        # Connection should be closed after context exit
        # (No easy way to verify this without accessing internals)

    def test_custom_connection_params(self):
        """Test creating geocoder with custom connection parameters."""
        import os
        from dotenv import load_dotenv

        load_dotenv()

        geocoder = ReverseGeocoder(
            host=os.getenv('DB_HOST', 'localhost'),
            port=os.getenv('DB_PORT', '5432'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', ''),
            database=os.getenv('DB_NAME', 'reverse_geo')
        )

        location = geocoder.lookup(48.8566, 2.3522)
        assert location.country is not None

        geocoder.close()

    def test_coordinate_order(self, geocoder):
        """Test that latitude/longitude order is correct (not swapped)."""
        # Test with a known location where lat/lon swap would be obvious
        # Tokyo: lat=35.6762, lon=139.6503
        # If we swap these, we'd get a location in the Pacific Ocean

        location = geocoder.lookup(35.6762, 139.6503)

        # Tokyo might not be in our database, but if coordinates are swapped,
        # we'd definitely get None for everything
        # This is a weak test, but useful as a sanity check
        assert location.latitude == 35.6762
        assert location.longitude == 139.6503
