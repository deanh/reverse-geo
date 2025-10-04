#!/usr/bin/env python3
"""
Basic usage example for the reverse geocoder.
"""

from reverse_geocoder import ReverseGeocoder


def main():
    # Initialize geocoder (reads from .env or environment variables)
    geocoder = ReverseGeocoder()

    # Example coordinates
    locations = [
        (40.730610, -73.935242, "New York City"),
        (48.8566, 2.3522, "Paris"),
        (51.5074, -0.1278, "London"),
        (49.2827, -123.1207, "Vancouver"),
        (52.5200, 13.4050, "Berlin"),
    ]

    print("Reverse Geocoding Examples")
    print("=" * 60)

    for lat, lon, description in locations:
        location = geocoder.lookup(lat, lon)

        print(f"\n{description} ({lat}, {lon})")
        print(f"  Country: {location.country}")
        print(f"  State:   {location.state}")
        print(f"  City:    {location.city}")

    # Close connections
    geocoder.close()


if __name__ == "__main__":
    main()
