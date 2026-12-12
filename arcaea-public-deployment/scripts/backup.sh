#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_dir="${ROOT_DIR}/backups/${timestamp}"
mkdir -p "${backup_dir}"

docker compose exec -T arcaea python - "${timestamp}" <<'PY'
import os
import sqlite3
import sys

timestamp = sys.argv[1]
backup_dir = f"/data/backup/{timestamp}"
os.makedirs(backup_dir, exist_ok=True)

for database_name in (
    "arcaea_database.db",
    "arcaea_log.db",
    "arcaea_database_deleted.db",
):
    source_path = f"/data/{database_name}"
    if not os.path.isfile(source_path):
        continue

    destination_path = os.path.join(backup_dir, database_name)
    with sqlite3.connect(source_path) as source:
        with sqlite3.connect(destination_path) as destination:
            source.backup(destination)
PY

docker compose cp "arcaea:/data/backup/${timestamp}/." "${backup_dir}/"
printf 'Backup written to %s\n' "${backup_dir}"
