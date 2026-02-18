#!/usr/bin/env bash
# Initialize Kuzu and SQLite databases for Artemis Hunter.
# Usage: ./scripts/init_db.sh

set -euo pipefail

DATA_DIR="${KUZU_DB_PATH:-./data}"

echo "Creating data directories..."
mkdir -p "${DATA_DIR}"

echo "Initializing Kuzu schema..."
python -m backend.ontology.seed

echo "Database initialization complete."
