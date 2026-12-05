#!/usr/bin/env bash
set -euo pipefail

# Encrypted PostgreSQL backup script for YDM HRMS
BACKUP_DIR="${BACKUP_DIR:-/var/backups/ydm-hrms}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
PG_CONTAINER="${PG_CONTAINER:-postgres}"
PG_USER="${POSTGRES_USER:-ydm_hrms}"
PG_DB="${POSTGRES_DB:-ydm_hrms}"
BACKUP_ENC_PASSPHRASE="${BACKUP_ENC_PASSPHRASE:?Set BACKUP_ENC_PASSPHRASE before running}"

mkdir -p "$BACKUP_DIR"
OUT_FILE="$BACKUP_DIR/ydm_hrms_${TIMESTAMP}.sql.gz.enc"

docker compose exec -T "$PG_CONTAINER" pg_dump -U "$PG_USER" -d "$PG_DB" --clean --if-exists \
  | gzip -9 \
  | openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -salt -pass env:BACKUP_ENC_PASSPHRASE -out "$OUT_FILE"

find "$BACKUP_DIR" -type f -name "*.sql.gz.enc" -mtime "+$RETENTION_DAYS" -delete
echo "Backup created: $OUT_FILE"
