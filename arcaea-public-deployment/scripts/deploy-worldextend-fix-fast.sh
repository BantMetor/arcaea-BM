#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${ARCAEA_DEPLOY_ROOT:-$(pwd)}"
cd "${ROOT_DIR}"

if [[ ! -f compose.yaml && ! -f compose.yml && ! -f docker-compose.yml ]]; then
    echo "Run this from /srv/arcaea-public or set ARCAEA_DEPLOY_ROOT." >&2
    exit 2
fi

for path in \
    scripts/prepare-source.sh \
    "app/latest version" \
    config/config.py \
    data
do
    if [[ ! -e "${path}" ]]; then
        echo "Required deployment path is missing: ${ROOT_DIR}/${path}" >&2
        exit 2
    fi
done

mkdir -p patches scripts

echo "== Downloading patch =="
curl -fL \
    'https://cdn.jsdelivr.net/gh/BantMetor/arcaea-BM@fb076fc/arcaea-public-deployment/patches/patch-worldextend-memory-grant.py' \
    -o patches/patch-worldextend-memory-grant.py

echo "== Refreshing patched source =="
bash scripts/prepare-source.sh

container_id="$(docker compose ps -a -q arcaea)"
if [[ -z "${container_id}" ]]; then
    echo "Arcaea container not found." >&2
    exit 2
fi

echo "== Applying source into existing image =="
docker compose stop arcaea

for path in \
    core/download.py \
    core/config_manager.py \
    core/constant.py \
    core/user.py \
    server/purchase.py
do
    docker cp \
        "app/latest version/${path}" \
        "${container_id}:/app/${path}"
done

docker commit "${container_id}" arcaea-server:local

echo "== Restarting Arcaea =="
docker compose up -d --no-build --force-recreate arcaea
container_id="$(docker compose ps -q arcaea)"

for _ in $(seq 1 30); do
    state="$(
        docker inspect \
            --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
            "${container_id}" 2>/dev/null || true
    )"
    if [[ "${state}" == "healthy" || "${state}" == "running" ]]; then
        break
    fi
    sleep 2
done

docker compose ps arcaea

echo "== Download prefix in running container =="
docker compose exec -T arcaea python -c \
    "from core.constant import Constant; print(Constant.DOWNLOAD_LINK_PREFIX)"

echo "== Single-song URL test =="
curl -fL \
    'https://cdn.jsdelivr.net/gh/BantMetor/arcaea-BM@a63abf3/arcaea-public-deployment/scripts/diagnose-worldextend-download.sh' \
    -o /tmp/diagnose-worldextend-download.sh

bash /tmp/diagnose-worldextend-download.sh BantMetor eligos
