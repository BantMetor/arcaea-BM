#!/usr/bin/env bash
set -euo pipefail

lab_root="${1:-/opt/scumaker-lab}"
mkdir -p "$lab_root/data" "$lab_root/data/discourse" "$lab_root/data/auth-media" \
  "$lab_root/data/auth-templates" "$lab_root/data/mailpit"
chmod 700 "$lab_root" "$lab_root/data"
umask 077

if [[ -f "$lab_root/.env" ]]; then
  echo "Refusing to overwrite existing $lab_root/.env" >&2
  exit 1
fi

rand_hex() {
  openssl rand -hex "$1"
}

auth_db_password="$(rand_hex 24)"
forum_db_password="$(rand_hex 24)"
auth_secret="$(openssl rand -base64 48 | tr -d '\n')"
auth_admin_password="$(rand_hex 16)"
auth_bootstrap_token="$(rand_hex 32)"
legacy_password="$(rand_hex 12)"
oidc_password="$(rand_hex 12)"

cat >"$lab_root/.env" <<EOF
FORUM_HOST=bbs.43-128-47-72.sslip.io
AUTH_HOST=https://auth.43-128-47-72.sslip.io
LAB_MAIL_DOMAIN=scumaker.test
FORUM_ADMIN_EMAIL=legacy@example.test
AUTH_DB_NAME=authentik
AUTH_DB_USER=authentik
AUTH_DB_PASSWORD=${auth_db_password}
AUTHENTIK_SECRET_KEY=${auth_secret}
AUTHENTIK_BOOTSTRAP_EMAIL=admin@example.test
AUTHENTIK_BOOTSTRAP_PASSWORD=${auth_admin_password}
AUTHENTIK_BOOTSTRAP_TOKEN=${auth_bootstrap_token}
AUTHENTIK_HOST=${AUTH_HOST:-https://auth.43-128-47-72.sslip.io}
AUTHENTIK_COOKIE_DOMAIN=auth.43-128-47-72.sslip.io
FORUM_DB_NAME=discourse
FORUM_DB_USER=discourse
FORUM_DB_PASSWORD=${forum_db_password}
EOF

cat >"$lab_root/credentials.txt" <<EOF
Authentik admin
  URL: ${AUTH_HOST:-https://auth.43-128-47-72.sslip.io}
  Email: admin@example.test
  Password: ${auth_admin_password}
  API token: ${auth_bootstrap_token}

Legacy Discourse account
  URL: https://bbs.43-128-47-72.sslip.io
  Username: legacyuser
  Email: legacy@example.test
  Password: ${legacy_password}

Authentik OIDC test account
  Username: oidcuser
  Email: auth@example.test
  Password: ${oidc_password}
EOF

cat >"$lab_root/runtime-secrets.txt" <<EOF
LEGACY_PASSWORD=${legacy_password}
OIDC_PASSWORD=${oidc_password}
EOF

chmod 600 "$lab_root/.env" "$lab_root/credentials.txt" "$lab_root/runtime-secrets.txt"
echo "Generated $lab_root/.env"
echo "Credentials saved to $lab_root/credentials.txt"
