#!/usr/bin/env python3
"""
Test script to fetch boundaries for a single small country.
"""

from fetch_boundaries import fetch_boundaries, convert_to_geojson, ADMIN_LEVELS
import json
from pathlib import Path


def main():
    # Test with a small country - Luxembourg
    test_country = "LU"

    print(f"Testing boundary fetch for {test_country}...")
    print(f"Admin levels: {ADMIN_LEVELS}")
    print("-" * 60)

    # Fetch data
    overpass_data = fetch_boundaries(test_country, ADMIN_LEVELS)

    if overpass_data:
        # Save raw Overpass response for inspection
        output_dir = Path("data/test")
        output_dir.mkdir(parents=True, exist_ok=True)

        raw_file = output_dir / f"{test_country.lower()}_raw.json"
        with open(raw_file, 'w', encoding='utf-8') as f:
            json.dump(overpass_data, f, indent=2, ensure_ascii=False)
        print(f"✓ Saved raw response to: {raw_file}")

        # Convert to GeoJSON
        geojson = convert_to_geojson(overpass_data)

        output_file = output_dir / f"{test_country.lower()}_test.geojson"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(geojson, f, indent=2, ensure_ascii=False)

        print(f"\n✓ Success! Fetched {len(geojson['features'])} features")
        print(f"✓ Saved to: {output_file}")

        # Print summary
        print("\nFeatures by admin level:")
        by_level = {}
        for feature in geojson['features']:
            level = feature['properties']['admin_level']
            by_level[level] = by_level.get(level, 0) + 1

        for level in sorted(by_level.keys()):
            level_name = {2: "country", 4: "state/region", 8: "city/municipality"}.get(level, "unknown")
            print(f"  Level {level} ({level_name}): {by_level[level]} features")
    else:
        print("✗ Failed to fetch data")


if __name__ == "__main__":
    main()
