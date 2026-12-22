#!/usr/bin/env bash
# backup_postgres.sh — PostgreSQL backup script for TrialBridge
#
# Creates a compressed, optionally encrypted pg_dump backup and writes it to
# BACKUP_DIR (default: /backups/postgres).
#
# Usage:
#   PGPASSWORD=<password> ./scripts/backup_postgres.sh
#
# Required environment variables (or .env file):
#   POSTGRES_HOST     — database host (default: localhost)
#   POSTGRES_PORT     — database port (default: 5432)
#   POSTGRES_DB       — database name (default: trialbridge)
#   POSTGRES_USER     — database user (default: trialbridge)
#   PGPASSWORD        — database password (never hard-code)
#
# Optional:
#   BACKUP_DIR        — directory to write backups (default: /backups/postgres)
#   BACKUP_RETENTION_DAYS — delete backups older than N days (default: 30)
#   BACKUP_ENCRYPT    — set to "true" to encrypt with GPG (requires BACKUP_GPG_KEY_ID)
#   BACKUP_GPG_KEY_ID — GPG key ID or fingerprint for encryption
#
# Recovery: see docs/BACKUP_AND_RECOVERY.md

set -euo pipefail

POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
POSTGRES_DB="${POSTGRES_DB:-trialbridge}"
POSTGRES_USER="${POSTGRES_USER:-trialbridge}"
BACKUP_DIR="${BACKUP_DIR:-/backups/postgres}"
BACKUP_RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
BACKUP_ENCRYPT="${BACKUP_ENCRYPT:-false}"
BACKUP_GPG_KEY_ID="${BACKUP_GPG_KEY_ID:-}"
TIMESTAMP=$(date -u +"%Y%m%dT%H%M%SZ")
BACKUP_FILENAME="${POSTGRES_DB}_${TIMESTAMP}.dump.gz"
BACKUP_PATH="${BACKUP_DIR}/${BACKUP_FILENAME}"

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

echo "[backup] Starting PostgreSQL backup: ${POSTGRES_DB} -> ${BACKUP_PATH}"

pg_dump \
    --host="${POSTGRES_HOST}" \
    --port="${POSTGRES_PORT}" \
    --username="${POSTGRES_USER}" \
    --format=custom \
    --compress=9 \
    --no-password \
    "${POSTGRES_DB}" \
| gzip -9 > "${BACKUP_PATH}"

echo "[backup] Backup written: $(du -h "${BACKUP_PATH}" | cut -f1)"

# Optional GPG encryption.
if [ "${BACKUP_ENCRYPT}" = "true" ]; then
    if [ -z "${BACKUP_GPG_KEY_ID}" ]; then
        echo "[backup] ERROR: BACKUP_ENCRYPT=true but BACKUP_GPG_KEY_ID is not set." >&2
        exit 1
    fi
    echo "[backup] Encrypting backup with GPG key: ${BACKUP_GPG_KEY_ID}"
    gpg --batch --yes \
        --recipient "${BACKUP_GPG_KEY_ID}" \
        --output "${BACKUP_PATH}.gpg" \
        --encrypt "${BACKUP_PATH}"
    # Remove unencrypted copy after successful encryption.
    rm -f "${BACKUP_PATH}"
    BACKUP_PATH="${BACKUP_PATH}.gpg"
    echo "[backup] Encrypted backup: ${BACKUP_PATH}"
fi

# Rotate old backups.
echo "[backup] Removing backups older than ${BACKUP_RETENTION_DAYS} days..."
find "${BACKUP_DIR}" -name "${POSTGRES_DB}_*.dump.gz*" -mtime "+${BACKUP_RETENTION_DAYS}" -delete

echo "[backup] Done."
