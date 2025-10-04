#!/bin/bash
# Load .env and connect to psql

set -a
source .env
set +a

psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME"
