#!/usr/bin/env bash
set -euo pipefail

# Encrypted PostgreSQL restore script for YDM HRMS
ENC_FILE="${1:?Usage: restore.sh <path-to-backup.sql.gz.enc>}"
PG_CONTAINER="${PG_CONTAINER:-postgres}"
PG_USER="${POSTGRES_USER:-ydm_hrms}"
PG_DB="${POSTGRES_DB:-ydm_hrms}"
BACKUP_ENC_PASSPHRASE="${BACKUP_ENC_PASSPHRASE:?Set BACKUP_ENC_PASSPHRASE before running}"

openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -pass env:BACKUP_ENC_PASSPHRASE -in "$ENC_FILE" \
  | gunzip \
  | docker compose exec -T "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB"

echo "Restore completed from $ENC_FILE"
