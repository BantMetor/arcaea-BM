#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_PATH="${ROOT_DIR}/config/config.py"
cd "${ROOT_DIR}"

if [[ ! -f "${CONFIG_PATH}" ]]; then
    echo "Missing config file: ${CONFIG_PATH}" >&2
    exit 1
fi

backup_path="${CONFIG_PATH}.before-login-policy.$(date -u +%Y%m%dT%H%M%SZ)"
cp -p "${CONFIG_PATH}" "${backup_path}"

python3 - "${CONFIG_PATH}" <<'PY'
import pathlib
import re
import sys

path = pathlib.Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
settings = {
    "LOGIN_DEVICE_NUMBER_LIMIT": "5",
    "ALLOW_LOGIN_SAME_DEVICE": "True",
    "ALLOW_BAN_MULTIDEVICE_USER_AUTO": "False",
}

for name, value in settings.items():
    pattern = re.compile(rf"^(\s*{re.escape(name)}\s*=\s*).*$", re.MULTILINE)
    if pattern.search(text):
        text = pattern.sub(rf"\g<1>{value}", text, count=1)
    else:
        class_match = re.search(r"^\s*class Config:\s*$", text, re.MULTILINE)
        if not class_match:
            raise SystemExit("Could not locate class Config in config.py")
        insert_at = class_match.end()
        text = (
            text[:insert_at]
            + f"\n    {name} = {value}"
            + text[insert_at:]
        )

path.write_text(text, encoding="utf-8")
print(f"Updated login policy in {path}")
PY

echo "Config backup: ${backup_path}"
docker compose restart arcaea
docker compose ps arcaea
