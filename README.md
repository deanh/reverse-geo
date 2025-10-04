# Reverse Geocoder

A simplified reverse geocoder using OpenStreetMap data and PostGIS for the US, Canada, and Europe.

## Features

- Fast reverse geocoding using PostGIS spatial indexes
- Returns country, state/province, and city/municipality
- Based on OpenStreetMap administrative boundaries
- Connection pooling for high-performance queries
- Simple Python API

## Prerequisites

### 1. PostgreSQL with PostGIS

Install PostgreSQL and PostGIS extension:

```bash
# Ubuntu/Debian
sudo apt-get install postgresql postgresql-contrib postgis

# macOS
brew install postgresql postgis
```

### 2. Database Setup

Create a PostgreSQL user and database:

```bash
# Connect as postgres superuser
sudo -u postgres psql

# Create user
CREATE USER reverse_geo WITH PASSWORD 'your_password_here';
ALTER USER reverse_geo CREATEDB;

# Exit
\q
```

### 3. Create Tablespace (Optional - for custom storage location)

If you want to store data on a specific filesystem (e.g., `/mnt/data`):

```bash
# Create directory
sudo mkdir -p /mnt/data/postgresql/reverse_geo
sudo chown postgres:postgres /mnt/data/postgresql/reverse_geo

# Connect as postgres
sudo -u postgres psql

# Create tablespace
CREATE TABLESPACE reverse_geo_space LOCATION '/mnt/data/postgresql/reverse_geo';
GRANT CREATE ON TABLESPACE reverse_geo_space TO reverse_geo;

# Exit
\q
```

## Installation

### Install from GitHub

```bash
pip install git+https://github.com/deanh/reverse-geo.git
```

### Install for local development

```bash
git clone https://github.com/deanh/reverse-geo.git
cd reverse-geo
pip install -e .
```

## Data Import

### 1. Configure Environment

Create a `.env` file in the project root:

```env
DB_HOST=localhost
DB_PORT=5432
DB_USER=reverse_geo
DB_PASSWORD=your_password_here
DB_NAME=reverse_geo
DB_TABLESPACE=reverse_geo_space  # Optional
```

### 2. Run Import Script

Import OSM administrative boundaries (this will take ~5-10 minutes):

```bash
# Create database and enable PostGIS (run as postgres superuser)
sudo -u postgres psql -c "CREATE DATABASE reverse_geo TABLESPACE reverse_geo_space;"  # Or without TABLESPACE
sudo -u postgres psql -d reverse_geo -c "CREATE EXTENSION postgis;"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE reverse_geo TO reverse_geo;"

# Import data
uv run python scripts/import_to_postgis.py
```

This will fetch and import administrative boundaries for:
- United States and Canada
- 37 European countries
- Admin levels: 2 (country), 4 (state/province), 8 (city/municipality)

**Expected database size:** 3-10 GB depending on data detail

### 3. Test the Import

```bash
uv run python scripts/test_import_postgis.py
```

## Usage

### Basic Usage

```python
from reverse_geocoder import ReverseGeocoder

# Initialize (uses .env or environment variables)
geocoder = ReverseGeocoder()

# Reverse geocode a coordinate (latitude, longitude)
location = geocoder.lookup(40.730610, -73.935242)

print(f"City: {location.city}")           # New York
print(f"State: {location.state}")         # New York
print(f"Country: {location.country}")     # United States
```

### Custom Database Connection

```python
geocoder = ReverseGeocoder(
    host='localhost',
    port='5432',
    user='reverse_geo',
    password='your_password',
    database='reverse_geo'
)

location = geocoder.lookup(48.8566, 2.3522)  # Paris
print(location.to_dict())
```

### Context Manager

```python
with ReverseGeocoder() as geocoder:
    location = geocoder.lookup(51.5074, -0.1278)  # London
    print(f"{location.city}, {location.country}")
```

### Batch Geocoding

```python
coordinates = [
    (40.730610, -73.935242),  # New York
    (48.8566, 2.3522),        # Paris
    (51.5074, -0.1278),       # London
]

locations = geocoder.lookup_batch(coordinates)
for loc in locations:
    print(f"{loc.city}, {loc.country}")
```

## API Reference

### `ReverseGeocoder`

**`__init__(host=None, port=None, user=None, password=None, database=None, min_conn=1, max_conn=10)`**

Initialize the geocoder with database connection parameters. Falls back to environment variables.

**`lookup(latitude: float, longitude: float) -> GeocodedLocation`**

Reverse geocode a single coordinate.

**`lookup_batch(coordinates: list[tuple[float, float]]) -> list[GeocodedLocation]`**

Reverse geocode multiple coordinates.

**`close()`**

Close all database connections.

### `GeocodedLocation`

Dataclass with the following fields:
- `latitude: float`
- `longitude: float`
- `country: Optional[str]`
- `country_code: Optional[str]`
- `state: Optional[str]`
- `state_code: Optional[str]`
- `city: Optional[str]`
- `city_code: Optional[str]`

**`to_dict() -> dict`**

Convert to dictionary.

## Direct SQL Queries

You can also query the database directly:

```sql
-- Find all boundaries containing a point (longitude, latitude)
SELECT name, admin_level, country_code
FROM boundaries
WHERE ST_Contains(geometry, ST_SetSRID(ST_Point(-73.935242, 40.730610), 4326))
ORDER BY admin_level;
```

**Note:** PostGIS uses (longitude, latitude) order, not (latitude, longitude).

## Coordinate Reference System

This library uses **SRID 4326 (WGS 84)**, which is the standard for:
- GPS coordinates
- Smartphone location data
- Web mapping APIs (Google Maps, OpenStreetMap, etc.)
- GeoJSON format

## Performance

- Initial query: ~10-50ms (depends on geometry complexity)
- Subsequent queries: ~5-20ms (PostGIS spatial indexes)
- Connection pooling for concurrent requests
- Scales well with proper database configuration

## Adding More Countries

To add additional countries, edit `config/countries.json` and add the ISO 3166-1 alpha-2 country codes:

```json
{
  "north_america": ["US", "CA", "MX"],
  "south_america": ["BR", "AR", "CL"],
  "europe": [...],
  "asia_pacific": ["AU", "JP", "NZ", "SG"],
  "africa": ["ZA", "KE", "NG"]
}
```

Then run the import script again:

```bash
uv run python scripts/import_to_postgis.py
```

The script will automatically skip countries already in the database and only fetch new ones.

[ISO country code reference](https://en.wikipedia.org/wiki/ISO_3166-1_alpha-2)

## Limitations

- Coverage depends on countries configured in `config/countries.json`
- Admin level 8 (city/municipality) may not be available for all locations
- Boundary precision depends on OSM data quality
- Does not include street-level geocoding

## License

MIT

## Contributing

Contributions welcome! Please open an issue or PR.

## Acknowledgments

- Data from [OpenStreetMap](https://www.openstreetmap.org/)
- Powered by [PostGIS](https://postgis.net/)
