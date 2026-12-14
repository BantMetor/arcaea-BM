#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${ARCAEA_DEPLOY_ROOT:-$(pwd)}"
cd "${ROOT_DIR}"

if [[ ! -f compose.yaml && ! -f compose.yml && ! -f docker-compose.yml ]]; then
    echo "Compose file not found in ${ROOT_DIR}. Run this script from /srv/arcaea-public." >&2
    exit 2
fi

USER_NAME="${1:-BantMetor}"
SONG_ID="${2:-Eternity Break}"

echo "== Container =="
docker compose ps arcaea

echo "== Host songlist =="
sha256sum "app/latest version/database/songs/songlist"

echo "== Running container state =="
docker compose exec -T arcaea python - "${USER_NAME}" "${SONG_ID}" <<'PY'
import json
import os
import sys
import traceback
from urllib.parse import urlsplit

from core.download import DownloadList
from core.constant import Constant
from core.sql import Connect, MemoryDatabase
from core.user import UserOnline
from flask import Flask

app = Flask(__name__)
app.config["SERVER_NAME"] = "localhost"


@app.get("/download/<path:file_path>")
def download(file_path):
    return file_path

user_name = sys.argv[1]
song_id = sys.argv[2]
path = "./database/songs/songlist"
database_path = "/data/arcaea_database.db"

with open(path, "rb") as stream:
    data = json.load(stream)

song = next(
    (item for item in data.get("songs", []) if item.get("id") == song_id),
    None,
)
print("songlist_bytes", os.path.getsize(path))
print("song", json.dumps(song, ensure_ascii=False))
print("download_prefix", Constant.DOWNLOAD_LINK_PREFIX)

with Connect(database_path) as connection:
    user_row = connection.execute(
        'SELECT user_id, name, ticket, ban_flag FROM "user" WHERE name=?',
        (user_name,),
    ).fetchone()

if user_row is None:
    raise SystemExit(f"Unknown user: {user_name}")

user_id, resolved_name, ticket, ban_flag = user_row
print("user", user_id, resolved_name, "ticket", ticket, "ban_flag", ban_flag)

with app.app_context():
    MemoryDatabase()
    DownloadList.clear_all_cache()
    DownloadList.initialize_cache()

    with Connect(in_memory=True) as cache:
        with Connect(database_path) as connection:
            user = UserOnline(connection, user_id)
            print("packs", user.packs)
            download = DownloadList(cache, user)
            download.song_ids = [song_id]
            download.url_flag = True
            try:
                download.add_songs()
                result = download.urls.get(song_id, {})
                print("result_keys", sorted(result))
                print("chart_keys", sorted(result.get("chart", {})))
                print(
                    "audio_url_count",
                    int("url" in result.get("audio", {})),
                )
                print(
                    "chart_url_count",
                    sum(
                        1
                        for value in result.get("chart", {}).values()
                        if "url" in value
                    ),
                )
                url_values = []
                if "url" in result.get("audio", {}):
                    url_values.append(result["audio"]["url"])
                url_values.extend(
                    value["url"]
                    for value in result.get("chart", {}).values()
                    if "url" in value
                )
                print(
                    "url_origins",
                    sorted(
                        {
                            (
                                urlsplit(value).scheme,
                                urlsplit(value).hostname,
                                urlsplit(value).port,
                            )
                            for value in url_values
                        }
                    ),
                )
                print(
                    "url_paths",
                    sorted(
                        {
                            urlsplit(value).path.rstrip("/")
                            for value in url_values
                        }
                    ),
                )
            except Exception:
                traceback.print_exc()
PY

echo "== Download source state =="
docker compose exec -T arcaea sh -c \
  "grep -n 'FREE_PACK_NAME' core/constant.py core/download.py"

echo "== Recent server logs =="
docker compose logs --tail=120 arcaea
