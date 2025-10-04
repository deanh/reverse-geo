#!/usr/bin/env python3
"""
Import OSM administrative boundaries directly into PostGIS.
"""

import os
import sys
import time
from pathlib import Path
from typing import Optional
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv
from fetch_boundaries import (
    fetch_boundaries,
    stitch_ways,
    COUNTRIES,
    ADMIN_LEVELS
)

# Load environment variables from .env file
load_dotenv()


def create_database(db_config: dict, tablespace: str = None):
    """Create database and enable PostGIS extension."""
    # Connect to postgres database to create our database
    conn = psycopg2.connect(
        host=db_config['host'],
        port=db_config['port'],
        user=db_config['user'],
        password=db_config['password'],
        database='postgres'
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cursor = conn.cursor()

    # Check if database exists
    cursor.execute(
        "SELECT 1 FROM pg_database WHERE datname = %s",
        (db_config['database'],)
    )
    exists = cursor.fetchone()

    if not exists:
        tablespace_clause = f" TABLESPACE {tablespace}" if tablespace else ""
        print(f"Creating database '{db_config['database']}'{' in tablespace ' + tablespace if tablespace else ''}...")
        cursor.execute(f"CREATE DATABASE {db_config['database']}{tablespace_clause}")
    else:
        print(f"Database '{db_config['database']}' already exists")

    cursor.close()
    conn.close()

    # Connect to the new database and enable PostGIS
    conn = psycopg2.connect(**db_config)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cursor = conn.cursor()

    print("Enabling PostGIS extension...")
    cursor.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    cursor.close()
    conn.close()


def create_table(conn, tablespace: str = None):
    """Create the boundaries table with spatial index if it doesn't exist."""
    cursor = conn.cursor()

    # Check if table exists
    cursor.execute("""
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_name = 'boundaries'
        )
    """)
    table_exists = cursor.fetchone()[0]

    if table_exists:
        print("✓ Table 'boundaries' already exists, skipping creation")
        cursor.close()
        return

    tablespace_clause = f" TABLESPACE {tablespace}" if tablespace else ""

    print(f"Creating boundaries table{' in tablespace ' + tablespace if tablespace else ''}...")
    cursor.execute(f"""
        CREATE TABLE boundaries (
            id SERIAL PRIMARY KEY,
            osm_id BIGINT NOT NULL,
            name VARCHAR(255),
            name_en VARCHAR(255),
            admin_level INTEGER NOT NULL,
            iso_code VARCHAR(10),
            country_code CHAR(2) NOT NULL,
            geometry GEOMETRY(GEOMETRY, 4326) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ){tablespace_clause};

        -- Create spatial index
        CREATE INDEX boundaries_geom_idx ON boundaries USING GIST (geometry){tablespace_clause};

        -- Create attribute indexes for queries
        CREATE INDEX boundaries_admin_level_idx ON boundaries (admin_level){tablespace_clause};
        CREATE INDEX boundaries_country_code_idx ON boundaries (country_code){tablespace_clause};
        CREATE INDEX boundaries_osm_id_idx ON boundaries (osm_id){tablespace_clause};
    """)

    conn.commit()
    cursor.close()
    print("✓ Table created with spatial index")


def geometry_to_wkt(geometry: dict) -> Optional[str]:
    """Convert GeoJSON geometry to WKT format for PostGIS."""
    geom_type = geometry['type']
    coords = geometry['coordinates']

    def coords_to_wkt(coord_list):
        return ', '.join(f"{lon} {lat}" for lon, lat in coord_list)

    try:
        if geom_type == 'Polygon':
            rings = []
            for ring in coords:
                rings.append(f"({coords_to_wkt(ring)})")
            return f"POLYGON({', '.join(rings)})"

        elif geom_type == 'MultiPolygon':
            polygons = []
            for polygon in coords:
                rings = []
                for ring in polygon:
                    rings.append(f"({coords_to_wkt(ring)})")
                polygons.append(f"({', '.join(rings)})")
            return f"MULTIPOLYGON({', '.join(polygons)})"

    except Exception as e:
        print(f"Error converting geometry to WKT: {e}")
        return None

    return None


def import_country(conn, country_code: str, admin_levels: list[int]) -> int:
    """Import boundaries for a single country."""
    print(f"\nFetching {country_code}...")

    # Fetch from Overpass API
    overpass_data = fetch_boundaries(country_code, admin_levels)

    if not overpass_data:
        return 0

    cursor = conn.cursor()
    inserted = 0

    for element in overpass_data.get('elements', []):
        if element['type'] != 'relation':
            continue

        # Extract geometry
        geometry = None
        if 'members' in element:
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
                else:
                    outer_ways.append(coords)

            outer_rings = stitch_ways(outer_ways)
            inner_rings = stitch_ways(inner_ways)

            if outer_rings:
                if len(outer_rings) == 1:
                    geometry = {
                        "type": "Polygon",
                        "coordinates": [outer_rings[0]] + inner_rings
                    }
                else:
                    geometry = {
                        "type": "MultiPolygon",
                        "coordinates": [[outer] for outer in outer_rings]
                    }

        if not geometry:
            continue

        # Convert to WKT
        wkt = geometry_to_wkt(geometry)
        if not wkt:
            continue

        # Extract properties
        tags = element.get('tags', {})

        try:
            cursor.execute("""
                INSERT INTO boundaries
                (osm_id, name, name_en, admin_level, iso_code, country_code, geometry)
                VALUES (%s, %s, %s, %s, %s, %s, ST_GeomFromText(%s, 4326))
            """, (
                element['id'],
                tags.get('name', ''),
                tags.get('name:en', ''),
                int(tags.get('admin_level', 0)),
                tags.get('ISO3166-1') or tags.get('ISO3166-2', ''),
                country_code,
                wkt
            ))
            inserted += 1
        except Exception as e:
            print(f"  Error inserting boundary {element['id']}: {e}")
            conn.rollback()
            continue

    conn.commit()
    cursor.close()
    print(f"✓ Inserted {inserted} boundaries for {country_code}")
    return inserted


def main():
    """Main import function."""
    # Database configuration
    db_config = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': os.getenv('DB_PORT', '5432'),
        'user': os.getenv('DB_USER', 'postgres'),
        'password': os.getenv('DB_PASSWORD', 'postgres'),
        'database': os.getenv('DB_NAME', 'reverse_geo')
    }

    # Tablespace configuration (optional)
    tablespace = os.getenv('DB_TABLESPACE', 'reverse_geo_space')

    print("Database configuration:")
    print(f"  Host: {db_config['host']}:{db_config['port']}")
    print(f"  Database: {db_config['database']}")
    print(f"  User: {db_config['user']}")
    print(f"  Tablespace: {tablespace}")
    print("-" * 60)

    # Create database and enable PostGIS
    try:
        create_database(db_config, tablespace)
    except Exception as e:
        print(f"Error creating database: {e}")
        print("\nMake sure PostgreSQL is running and credentials are correct.")
        print("Set environment variables: DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME")
        sys.exit(1)

    # Connect to database
    conn = psycopg2.connect(**db_config)

    # Create table
    create_table(conn, tablespace)

    # Import all countries from all regions
    all_countries = []
    for region in COUNTRIES.values():
        all_countries.extend(region)
    total_inserted = 0

    # Check which countries are already imported
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT country_code FROM boundaries")
    existing_countries = {row[0] for row in cursor.fetchall()}
    cursor.close()

    # Filter out already imported countries
    countries_to_import = [c for c in all_countries if c not in existing_countries]

    if existing_countries:
        print(f"\nAlready imported: {len(existing_countries)} countries")
        print(f"  {', '.join(sorted(existing_countries))}")

    if not countries_to_import:
        print("\n✓ All countries already imported!")
        conn.close()
        return

    print(f"\nImporting boundaries for {len(countries_to_import)} countries...")
    print(f"Admin levels: {ADMIN_LEVELS}")
    print("-" * 60)

    for i, country_code in enumerate(countries_to_import, 1):
        print(f"[{i}/{len(countries_to_import)}] {country_code}")

        inserted = import_country(conn, country_code, ADMIN_LEVELS)
        total_inserted += inserted

        # Be nice to Overpass API
        if i < len(countries_to_import):
            time.sleep(5)

    conn.close()

    print("\n" + "=" * 60)
    print(f"✓ Import complete! Total boundaries: {total_inserted}")
    print(f"✓ Database: {db_config['database']}")
    print("\nTo query, connect to PostgreSQL and run:")
    print("  SELECT name, admin_level FROM boundaries LIMIT 10;")


if __name__ == "__main__":
    main()
