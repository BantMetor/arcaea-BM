#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

bash scripts/backup.sh

docker compose exec -T arcaea python - <<'PY'
import sqlite3
import time

DATABASE_PATH = "/data/arcaea_database.db"
GRANT = 9000
MIGRATION = "bantmetor_grant_9000_memories_v1"

with sqlite3.connect(DATABASE_PATH, timeout=30) as connection:
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS bantmetor_migration (
            migration_name TEXT PRIMARY KEY,
            applied_at INTEGER NOT NULL
        )
        """
    )
    cursor.execute(
        "SELECT 1 FROM bantmetor_migration WHERE migration_name = ?",
        (MIGRATION,),
    )
    if cursor.fetchone() is not None:
        print(f"Migration {MIGRATION} was already applied; no memories granted.")
    else:
        cursor.execute(
            "SELECT COUNT(*), COALESCE(SUM(COALESCE(ticket, 0)), 0) FROM user"
        )
        user_count, total_before = cursor.fetchone()
        cursor.execute(
            "UPDATE user SET ticket = COALESCE(ticket, 0) + ?",
            (GRANT,),
        )
        cursor.execute(
            "INSERT INTO bantmetor_migration(migration_name, applied_at) "
            "VALUES (?, ?)",
            (MIGRATION, int(time.time())),
        )
        connection.commit()
        print(
            f"Granted {GRANT} memories to {user_count} accounts "
            f"(total before: {total_before}, total after: "
            f"{total_before + user_count * GRANT})."
        )
PY
