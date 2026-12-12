#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

if ! command -v docker >/dev/null 2>&1; then
    echo "Docker is not installed." >&2
    exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
    echo "Docker Compose is not available through 'docker compose'." >&2
    exit 1
fi

if ! command -v openssl >/dev/null 2>&1; then
    echo "openssl is required." >&2
    exit 1
fi

mkdir -p secrets config data logs

if [[ ! -f .env ]]; then
    cp .env.example .env
fi

if [[ ! -f secrets/admin_password.txt ]]; then
    openssl rand -base64 36 > secrets/admin_password.txt
fi

if [[ ! -f secrets/session_secret.txt ]]; then
    openssl rand -hex 48 > secrets/session_secret.txt
fi

if [[ ! -f secrets/api_token.txt ]]; then
    openssl rand -hex 48 > secrets/api_token.txt
fi

if [[ ! -f config/config.py ]]; then
    cp config/config.py.example config/config.py
fi

chmod 700 secrets
chmod 600 secrets/*.txt .env
chmod 644 config/config.py

if [[ ! -d app/.git ]]; then
    bash scripts/prepare-source.sh
fi

sudo chown 10001:10001 secrets/*.txt
sudo chown -R 10001:10001 data logs
docker compose config >/dev/null

echo "Initialization complete."
echo "Start with: docker compose up -d --build"
echo "Check with: docker compose ps && docker compose logs --tail=100 caddy"
