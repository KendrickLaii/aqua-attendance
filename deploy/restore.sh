#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ ! -f ".env" ]]; then
  echo "Missing .env. Copy .env.example to .env and set values first."
  exit 1
fi

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <backup-file.sql.gz> [uploads-file.tar.gz]"
  echo ""
  echo "Available backups:"
  ls -1 ./backups/*.sql.gz ./backups/uploads_*.tar.gz 2>/dev/null || echo "  (none)"
  exit 1
fi

BACKUP_FILE="$1"
if [[ ! -f "$BACKUP_FILE" ]]; then
  echo "Backup file not found: $BACKUP_FILE"
  exit 1
fi

UPLOADS_FILE="${2:-}"
if [[ -n "$UPLOADS_FILE" && ! -f "$UPLOADS_FILE" ]]; then
  echo "Uploads backup not found: $UPLOADS_FILE"
  exit 1
fi

# shellcheck source=/dev/null
source .env

echo "==> Stopping API to prevent writes during restore"
docker compose -f docker-compose.prod.yml stop api

echo "==> Dropping and recreating database"
docker compose -f docker-compose.prod.yml exec db \
  psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE IF EXISTS ${POSTGRES_DB}; CREATE DATABASE ${POSTGRES_DB} OWNER ${POSTGRES_USER};"

echo "==> Restoring from $BACKUP_FILE"
if [[ "$BACKUP_FILE" == *.gz ]]; then
  gunzip -c "$BACKUP_FILE" | docker compose -f docker-compose.prod.yml exec -T db \
    psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
else
  cat "$BACKUP_FILE" | docker compose -f docker-compose.prod.yml exec -T db \
    psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
fi

if [[ -n "$UPLOADS_FILE" ]]; then
  echo "==> Restoring uploaded files from $UPLOADS_FILE"
  docker compose -f docker-compose.prod.yml run --rm --no-deps -T api \
    sh -c 'find /data/uploads -mindepth 1 -delete && tar xzf - -C /data/uploads' < "$UPLOADS_FILE"
fi

echo "==> Restarting API"
docker compose -f docker-compose.prod.yml start api

echo "Restore completed."
