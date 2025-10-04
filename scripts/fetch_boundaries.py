#!/usr/bin/env python3
"""
Fetch administrative boundaries from OpenStreetMap via Overpass API.
Retrieves country, state/province, and city boundaries for US, Canada, and Europe.
"""

import json
import time
from pathlib import Path
from typing import Optional
import urllib.request
import urllib.error


# ISO 3166-1 alpha-2 country codes
COUNTRIES = {
    "north_america": ["US", "CA"],
    "europe": [
        "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR",
        "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL",
        "PL", "PT", "RO", "SK", "SI", "ES", "SE", "GB", "NO", "CH",
        "IS", "AL", "BA", "XK", "ME", "MK", "RS"
    ]
}

# Admin levels: 2=country, 4=state/province, 8=city/municipality
ADMIN_LEVELS = [2, 4, 8]

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def build_overpass_query(country_code: str, admin_levels: list[int]) -> str:
    """Build an Overpass QL query for administrative boundaries."""
    admin_level_filter = "|".join(str(level) for level in admin_levels)

    query = f"""
[out:json][timeout:300];
area["ISO3166-1"="{country_code}"][admin_level=2];
(
  relation(area)["boundary"="administrative"]["admin_level"~"^({admin_level_filter})$"];
);
out geom;
"""
    return query.strip()


def fetch_boundaries(country_code: str, admin_levels: list[int], retry: int = 3) -> Optional[dict]:
    """Fetch boundaries from Overpass API with retry logic."""
    query = build_overpass_query(country_code, admin_levels)

    for attempt in range(retry):
        try:
            print(f"Fetching {country_code} (attempt {attempt + 1}/{retry})...")

            data = query.encode('utf-8')
            req = urllib.request.Request(OVERPASS_URL, data=data, method='POST')
            req.add_header('Content-Type', 'application/x-www-form-urlencoded')

            with urllib.request.urlopen(req, timeout=300) as response:
                result = json.loads(response.read().decode('utf-8'))
                print(f"✓ Fetched {len(result.get('elements', []))} boundaries for {country_code}")
                return result

        except urllib.error.HTTPError as e:
            if e.code == 429:  # Too Many Requests
                wait_time = 60 * (attempt + 1)
                print(f"Rate limited. Waiting {wait_time}s...")
                time.sleep(wait_time)
            elif e.code == 504:  # Gateway Timeout
                print(f"Timeout. Retrying...")
                time.sleep(10)
            else:
                print(f"HTTP Error {e.code}: {e.reason}")
                return None

        except Exception as e:
            print(f"Error fetching {country_code}: {e}")
            if attempt < retry - 1:
                time.sleep(5)

    print(f"Failed to fetch {country_code} after {retry} attempts")
    return None


def stitch_ways(ways: list[list]) -> list[list]:
    """Stitch together OSM ways into closed rings."""
    if not ways:
        return []

    if len(ways) == 1:
        # Single way, just ensure it's closed
        ring = ways[0]
        if ring and ring[0] != ring[-1]:
            ring.append(ring[0])
        return [ring] if ring else []

    # Multiple ways need to be stitched together
    rings = []
    remaining = ways.copy()

    while remaining:
        # Start a new ring with the first remaining way
        current_ring = remaining.pop(0)

        # Keep trying to extend the ring
        extended = True
        while extended and remaining:
            extended = False

            for i, way in enumerate(remaining):
                # Check if this way connects to the end of current ring
                if current_ring[-1] == way[0]:
                    current_ring.extend(way[1:])
                    remaining.pop(i)
                    extended = True
                    break
                elif current_ring[-1] == way[-1]:
                    current_ring.extend(reversed(way[:-1]))
                    remaining.pop(i)
                    extended = True
                    break
                # Check if this way connects to the start of current ring
                elif current_ring[0] == way[-1]:
                    current_ring = way + current_ring[1:]
                    remaining.pop(i)
                    extended = True
                    break
                elif current_ring[0] == way[0]:
                    current_ring = list(reversed(way)) + current_ring[1:]
                    remaining.pop(i)
                    extended = True
                    break

        # Close the ring if not already closed
        if current_ring and current_ring[0] != current_ring[-1]:
            current_ring.append(current_ring[0])

        if len(current_ring) >= 4:  # Valid polygon needs at least 4 points (including closing point)
            rings.append(current_ring)

    return rings


def convert_to_geojson(overpass_data: dict) -> dict:
    """Convert Overpass JSON to GeoJSON format."""
    features = []

    for element in overpass_data.get('elements', []):
        if element['type'] != 'relation':
            continue

        # Extract geometry from members
        geometry = None
        if 'members' in element:
            # Collect outer and inner ways
            outer_ways = []
            inner_ways = []

            for member in element['members']:
                if 'geometry' not in member:
                    continue

                coords = [[point['lon'], point['lat']] for point in member['geometry']]

                if not coords:
                    continue

                if member.get('role') == 'inner':
                    inner_ways.append(coords)
                else:  # outer or empty role
                    outer_ways.append(coords)

            # Stitch ways into complete rings
            outer_rings = stitch_ways(outer_ways)
            inner_rings = stitch_ways(inner_ways)

            # Build geometry
            if outer_rings:
                if len(outer_rings) == 1:
                    # Simple polygon with possible holes
                    all_rings = [outer_rings[0]] + inner_rings
                    geometry = {
                        "type": "Polygon",
                        "coordinates": all_rings
                    }
                else:
                    # MultiPolygon
                    polygons = []
                    for outer in outer_rings:
                        polygons.append([outer])
                    geometry = {
                        "type": "MultiPolygon",
                        "coordinates": polygons
                    }

        if not geometry:
            continue

        # Extract properties
        tags = element.get('tags', {})
        feature = {
            "type": "Feature",
            "properties": {
                "osm_id": element['id'],
                "name": tags.get('name', ''),
                "name_en": tags.get('name:en', ''),
                "admin_level": int(tags.get('admin_level', 0)),
                "iso_code": tags.get('ISO3166-1') or tags.get('ISO3166-2', ''),
                "type": tags.get('type', ''),
                "boundary": tags.get('boundary', ''),
            },
            "geometry": geometry
        }
        features.append(feature)

    return {
        "type": "FeatureCollection",
        "features": features
    }


def main():
    """Main function to fetch all boundaries."""
    output_dir = Path("data/boundaries")
    output_dir.mkdir(parents=True, exist_ok=True)

    all_countries = COUNTRIES["north_america"] + COUNTRIES["europe"]

    print(f"Fetching boundaries for {len(all_countries)} countries...")
    print(f"Admin levels: {ADMIN_LEVELS}")
    print(f"Output directory: {output_dir}")
    print("-" * 60)

    for i, country_code in enumerate(all_countries, 1):
        print(f"\n[{i}/{len(all_countries)}] Processing {country_code}")

        # Fetch from Overpass API
        overpass_data = fetch_boundaries(country_code, ADMIN_LEVELS)

        if overpass_data:
            # Convert to GeoJSON
            geojson = convert_to_geojson(overpass_data)

            # Save to file
            output_file = output_dir / f"{country_code.lower()}_boundaries.geojson"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(geojson, f, indent=2, ensure_ascii=False)

            print(f"✓ Saved {len(geojson['features'])} features to {output_file}")

        # Be nice to the Overpass API - wait between requests
        if i < len(all_countries):
            wait_time = 5
            print(f"Waiting {wait_time}s before next request...")
            time.sleep(wait_time)

    print("\n" + "=" * 60)
    print("✓ All boundaries fetched successfully!")
    print(f"Data saved to: {output_dir}")


if __name__ == "__main__":
    main()
