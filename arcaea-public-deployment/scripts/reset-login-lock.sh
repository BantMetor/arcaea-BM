#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

if [[ "$#" -lt 1 ]]; then
    echo "Usage: $0 <username> [username ...]" >&2
    exit 2
fi

# Keep a recoverable database copy before changing account authentication data.
bash scripts/backup.sh

docker compose exec -T arcaea python - "$@" <<'PY'
import sqlite3
import sys

database_path = "/data/arcaea_database.db"
requested_names = list(dict.fromkeys(sys.argv[1:]))
missing = []

with sqlite3.connect(database_path) as database:
    placeholders = ",".join("?" for _ in requested_names)
    users = database.execute(
        f'SELECT user_id, name FROM "user" WHERE name IN ({placeholders})',
        requested_names,
    ).fetchall()
    found_names = {name for _, name in users}
    missing = [name for name in requested_names if name not in found_names]

    if missing:
        raise SystemExit(f"Unknown username(s): {', '.join(missing)}")

    for user_id, name in users:
        deleted = database.execute(
            "DELETE FROM login WHERE user_id=?",
            (user_id,),
        ).rowcount
        database.execute(
            'UPDATE "user" SET ban_flag=NULL WHERE user_id=?',
            (user_id,),
        )
        print(f"{name} (user_id={user_id}): cleared {deleted} device login(s)")

    database.commit()
PY

echo "Login state cleared. The application restart is not required."
