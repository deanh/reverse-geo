#!/usr/bin/env python3
"""
Test PostGIS import with just Luxembourg.
"""

import os
import sys
from dotenv import load_dotenv
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

# Import functions from main script
from import_to_postgis import (
    create_database,
    create_table,
    import_country,
    ADMIN_LEVELS
)

# Load environment variables
load_dotenv()


def main():
    """Test import with Luxembourg only."""
    # Database configuration
    db_config = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': os.getenv('DB_PORT', '5432'),
        'user': os.getenv('DB_USER', 'postgres'),
        'password': os.getenv('DB_PASSWORD', 'postgres'),
        'database': os.getenv('DB_NAME', 'reverse_geo')
    }

    print("Database configuration:")
    print(f"  Host: {db_config['host']}:{db_config['port']}")
    print(f"  Database: {db_config['database']}")
    print(f"  User: {db_config['user']}")
    print("-" * 60)

    # Create database and enable PostGIS
    try:
        create_database(db_config)
    except Exception as e:
        print(f"Error creating database: {e}")
        print("\nMake sure PostgreSQL is running and credentials are correct.")
        sys.exit(1)

    # Connect to database
    conn = psycopg2.connect(**db_config)

    # Create table
    create_table(conn)

    # Import just Luxembourg
    print(f"\nImporting Luxembourg boundaries...")
    print(f"Admin levels: {ADMIN_LEVELS}")
    print("-" * 60)

    inserted = import_country(conn, "LU", ADMIN_LEVELS)

    # Show results
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            admin_level,
            COUNT(*) as count,
            STRING_AGG(DISTINCT name, ', ' ORDER BY name) as sample_names
        FROM boundaries
        GROUP BY admin_level
        ORDER BY admin_level
    """)

    print("\n" + "=" * 60)
    print(f"✓ Import complete! Total boundaries: {inserted}")
    print("\nBreakdown by admin level:")
    for row in cursor.fetchall():
        level_name = {2: "country", 4: "state/region", 8: "city/municipality"}.get(row[0], f"level {row[0]}")
        sample = row[2][:60] + "..." if len(row[2]) > 60 else row[2]
        print(f"  {level_name:20} {row[1]:4} features")
        print(f"    Sample: {sample}")

    # Test a reverse geocode query
    print("\n" + "=" * 60)
    print("Testing reverse geocode query...")
    print("Coordinates: 6.1296, 49.6116 (Luxembourg City)")

    cursor.execute("""
        SELECT name, admin_level
        FROM boundaries
        WHERE ST_Contains(geometry, ST_SetSRID(ST_Point(6.1296, 49.6116), 4326))
        ORDER BY admin_level
    """)

    results = cursor.fetchall()
    if results:
        print("\n✓ Found boundaries:")
        for name, level in results:
            level_name = {2: "country", 4: "state/region", 8: "city/municipality"}.get(level, f"level {level}")
            print(f"  {level_name:20} {name}")
    else:
        print("\n✗ No boundaries found at this location")

    cursor.close()
    conn.close()


if __name__ == "__main__":
    main()
