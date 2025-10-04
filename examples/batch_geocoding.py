#!/usr/bin/env python3
"""
Batch geocoding example.
"""

from reverse_geocoder import ReverseGeocoder


def main():
    # Initialize with context manager
    with ReverseGeocoder() as geocoder:
        # Batch of coordinates (latitude, longitude)
        coordinates = [
            (40.730610, -73.935242),  # New York
            (34.0522, -118.2437),     # Los Angeles
            (41.8781, -87.6298),      # Chicago
            (29.7604, -95.3698),      # Houston
            (33.4484, -112.0740),     # Phoenix
            (39.7392, -104.9903),     # Denver
            (47.6062, -122.3321),     # Seattle
        ]

        print("Batch Geocoding US Cities")
        print("=" * 60)

        # Process batch
        locations = geocoder.lookup_batch(coordinates)

        for i, location in enumerate(locations, 1):
            print(f"\n{i}. {location.city}, {location.state}")
            print(f"   Coordinates: {location.latitude}, {location.longitude}")

        # Export to JSON
        import json

        results = [loc.to_dict() for loc in locations]
        with open('geocoded_results.json', 'w') as f:
            json.dump(results, f, indent=2)

        print("\n✓ Results saved to geocoded_results.json")


if __name__ == "__main__":
    main()
