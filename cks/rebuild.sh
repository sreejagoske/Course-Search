#!/usr/bin/env bash
# Rebuild the database from scratch: tables, views, indexes and all rows (incl. embeddings).
# Usage: ./rebuild.sh [dbname]      (default cks; uses the usual PG* environment variables)
set -euo pipefail
DB="${1:-cks}"
createdb "$DB" 2>/dev/null || true
psql -X -q -v ON_ERROR_STOP=1 -d "$DB" -c "CREATE EXTENSION IF NOT EXISTS vector;"
psql -X -q -v ON_ERROR_STOP=1 -d "$DB" -f "$(dirname "$0")/db/schema.sql"
psql -X -q -v ON_ERROR_STOP=1 -d "$DB" -f "$(dirname "$0")/db/data.sql"
for m in "$(dirname "$0")"/db/migrations/*.sql; do psql -X -q -v ON_ERROR_STOP=1 -d "$DB" -f "$m"; done
psql -X -At -d "$DB" -c "SELECT 'documents: '||count(*) FROM document UNION ALL SELECT 'chunks: '||count(*) FROM chunk UNION ALL SELECT 'users: '||count(*) FROM app_user;"
