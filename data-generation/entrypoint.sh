#!/bin/bash
set -e

echo "==> Waiting for PostgreSQL to be ready..."
until pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" 2>/dev/null; do
  sleep 2
done
echo "==> PostgreSQL is ready."

echo "==> Generating synthetic data..."
python generate_data.py

echo "==> Loading data into PostgreSQL..."
python load_data.py

echo "==> Phase 1 complete."
