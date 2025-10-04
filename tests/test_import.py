"""
Tests for import functionality.
"""

import json
from pathlib import Path
import pytest
from scripts.fetch_boundaries import (
    COUNTRIES,
    ADMIN_LEVELS,
    build_overpass_query,
    stitch_ways,
)


class TestCountriesConfig:
    """Test countries configuration."""

    def test_countries_loaded(self):
        """Test that countries are loaded from config."""
        assert isinstance(COUNTRIES, dict)
        assert len(COUNTRIES) > 0

    def test_countries_have_valid_codes(self):
        """Test that all country codes are 2-letter uppercase."""
        for region, countries in COUNTRIES.items():
            assert isinstance(countries, list)
            for code in countries:
                assert isinstance(code, str)
                assert len(code) == 2
                assert code.isupper()

    def test_config_file_exists(self):
        """Test that config file exists and is valid JSON."""
        config_path = Path(__file__).parent.parent / "config" / "countries.json"
        assert config_path.exists()

        with open(config_path) as f:
            data = json.load(f)

        assert isinstance(data, dict)
        assert len(data) > 0


class TestAdminLevels:
    """Test admin levels configuration."""

    def test_admin_levels_defined(self):
        """Test that admin levels are properly defined."""
        assert ADMIN_LEVELS == [2, 4, 8]

    def test_admin_levels_are_integers(self):
        """Test that all admin levels are integers."""
        assert all(isinstance(level, int) for level in ADMIN_LEVELS)


class TestOverpassQuery:
    """Test Overpass query building."""

    def test_build_query_single_level(self):
        """Test building query for a single admin level."""
        query = build_overpass_query("US", [2])

        assert "US" in query
        assert "admin_level" in query
        assert "2" in query

    def test_build_query_multiple_levels(self):
        """Test building query for multiple admin levels."""
        query = build_overpass_query("US", [2, 4, 8])

        assert "US" in query
        assert "admin_level" in query
        # Should use regex OR pattern
        assert "2|4|8" in query or ("2" in query and "4" in query and "8" in query)

    def test_build_query_includes_geometry(self):
        """Test that query includes geometry output."""
        query = build_overpass_query("FR", [2, 4, 8])

        assert "out geom" in query.lower()


class TestWayStitching:
    """Test way stitching functionality."""

    def test_stitch_single_way(self):
        """Test stitching a single way (should just close it)."""
        way = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
        result = stitch_ways([way])

        assert len(result) == 1
        assert result[0][0] == result[0][-1]  # Closed ring

    def test_stitch_empty_ways(self):
        """Test stitching empty ways list."""
        result = stitch_ways([])
        assert result == []

    def test_stitch_already_closed_way(self):
        """Test stitching a way that's already closed."""
        way = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.0, 0.0]]
        result = stitch_ways([way])

        assert len(result) == 1
        assert result[0][0] == result[0][-1]
        assert len(result[0]) == 5

    def test_stitch_connected_ways(self):
        """Test stitching two connected ways."""
        way1 = [[0.0, 0.0], [1.0, 0.0]]
        way2 = [[1.0, 0.0], [1.0, 1.0]]

        result = stitch_ways([way1, way2])

        assert len(result) == 1
        # Should connect and close
        assert result[0][0] == result[0][-1]

    def test_stitch_requires_minimum_points(self):
        """Test that stitched rings have minimum points and are closed."""
        # A valid polygon needs at least 2 distinct points + closing point = 3 total
        way = [[0.0, 0.0], [1.0, 0.0]]  # Only 2 points
        result = stitch_ways([way])

        # Should close the ring
        if result:
            assert len(result[0]) >= 3
            assert result[0][0] == result[0][-1]  # Must be closed
