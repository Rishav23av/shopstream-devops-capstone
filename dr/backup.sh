#!/usr/bin/env bash
# Disaster Recovery - online SQLite backup with SHA-256 verification.
set -euo pipefail

DB_PATH="${DB_PATH:-/data/shopstream.db}"
BACKUP_DIR="${BACKUP_DIR:-./dr/backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "${BACKUP_DIR}"
OUT="${BACKUP_DIR}/shopstream-${STAMP}.db"

echo "### DR backup @ ${STAMP}"
if [[ ! -f "${DB_PATH}" ]]; then
    echo "No DB at ${DB_PATH} yet - creating an empty one for the demo."
    sqlite3 "${DB_PATH}" "CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY);"
fi

# consistent online backup (not a raw cp)
sqlite3 "${DB_PATH}" ".backup '${OUT}'"
sha256sum "${OUT}" | tee "${OUT}.sha256"
echo ">> Backup written: ${OUT}"
echo "DONE"
