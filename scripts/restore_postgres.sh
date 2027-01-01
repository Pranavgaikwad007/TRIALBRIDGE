#!/usr/bin/env bash
# restore_postgres.sh — PostgreSQL restore script for TrialBridge
#
# Restores a pg_dump backup created by backup_postgres.sh.
# This script is DESTRUCTIVE: it drops and recreates the target database.
# Always review the backup file and confirm the target environment before running.
#
# Usage:
#   PGPASSWORD=<password> ./scripts/restore_postgres.sh <backup_file>
#
# Example:
#   PGPASSWORD=secret ./scripts/restore_postgres.sh /backups/postgres/trialbridge_20260101T030000Z.dump.gz
#
# Required environment variables:
#   POSTGRES_HOST     — database host (default: localhost)
#   POSTGRES_PORT     — database port (default: 5432)
#   POSTGRES_DB       — target database name (default: trialbridge)
#   POSTGRES_USER     — database superuser (must be able to drop/create DBs)
#   PGPASSWORD        — password for POSTGRES_USER

set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <backup_file>" >&2
    exit 1
fi

BACKUP_FILE="$1"
POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
POSTGRES_DB="${POSTGRES_DB:-trialbridge}"
POSTGRES_USER="${POSTGRES_USER:-trialbridge}"

# Validate SQL identifiers to prevent injection into psql commands.
if [[ ! "${POSTGRES_DB}" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
    echo "[restore] ERROR: Invalid POSTGRES_DB identifier." >&2
    exit 1
fi
if [[ ! "${POSTGRES_USER}" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
    echo "[restore] ERROR: Invalid POSTGRES_USER identifier." >&2
    exit 1
fi

if [ ! -f "${BACKUP_FILE}" ]; then
    echo "[restore] ERROR: backup file not found: ${BACKUP_FILE}" >&2
    exit 1
fi

# Decrypt if the file is GPG-encrypted, ensuring temp file cleanup on any exit.
WORK_FILE="${BACKUP_FILE}"
TEMP_DECRYPTED=""
cleanup() {
    if [ -n "${TEMP_DECRYPTED}" ] && [ -f "${TEMP_DECRYPTED}" ]; then
        rm -f "${TEMP_DECRYPTED}"
    fi
}
trap cleanup EXIT

if [[ "${BACKUP_FILE}" == *.gpg ]]; then
    echo "[restore] Decrypting GPG-encrypted backup..."
    TEMP_DECRYPTED=$(mktemp)
    chmod 600 "${TEMP_DECRYPTED}"
    WORK_FILE="${TEMP_DECRYPTED}"
    gpg --batch --yes --decrypt --output "${WORK_FILE}" "${BACKUP_FILE}"
fi

echo "[restore] WARNING: This will DROP and recreate the database '${POSTGRES_DB}' on ${POSTGRES_HOST}."
read -r -p "Type 'yes' to confirm: " CONFIRM
if [ "${CONFIRM}" != "yes" ]; then
    echo "[restore] Aborted."
    exit 0
fi

# Drop existing connections, then drop and recreate the database.
psql \
    --host="${POSTGRES_HOST}" \
    --port="${POSTGRES_PORT}" \
    --username="${POSTGRES_USER}" \
    --dbname=postgres \
    --no-password \
    -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='${POSTGRES_DB}' AND pid <> pg_backend_pid();"

psql \
    --host="${POSTGRES_HOST}" \
    --port="${POSTGRES_PORT}" \
    --username="${POSTGRES_USER}" \
    --dbname=postgres \
    --no-password \
    -c "DROP DATABASE IF EXISTS \"${POSTGRES_DB}\";"

psql \
    --host="${POSTGRES_HOST}" \
    --port="${POSTGRES_PORT}" \
    --username="${POSTGRES_USER}" \
    --dbname=postgres \
    --no-password \
    -c "CREATE DATABASE \"${POSTGRES_DB}\" OWNER \"${POSTGRES_USER}\";"

echo "[restore] Restoring from: ${WORK_FILE}"

# Decompress and restore.
zcat "${WORK_FILE}" | pg_restore \
    --host="${POSTGRES_HOST}" \
    --port="${POSTGRES_PORT}" \
    --username="${POSTGRES_USER}" \
    --dbname="${POSTGRES_DB}" \
    --no-password \
    --no-owner \
    --no-privileges \
    --verbose

# Clean up decrypted temp file if we decrypted one.
if [[ "${BACKUP_FILE}" == *.gpg ]] && [ -f "${WORK_FILE}" ]; then
    rm -f "${WORK_FILE}"
fi

echo "[restore] Restore complete. Run 'alembic upgrade head' to verify migration state."
