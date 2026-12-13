#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DIR="${ROOT_DIR}/app"
REPOSITORY="https://github.com/Lost-MSth/Arcaea-server.git"
PINNED_COMMIT="c751b283bc4f4c02e0d99bcedb596a3599888128"

if [[ ! -d "${SOURCE_DIR}/.git" ]]; then
    git clone --filter=blob:none "${REPOSITORY}" "${SOURCE_DIR}"
fi

git -C "${SOURCE_DIR}" fetch --depth 1 origin "${PINNED_COMMIT}"
git -C "${SOURCE_DIR}" checkout --detach "${PINNED_COMMIT}"

python3 "${ROOT_DIR}/patches/patch-worldextend-memory-grant.py" \
    "${SOURCE_DIR}/latest version"

printf 'Arcaea source is ready at %s (%s)\n' "${SOURCE_DIR}" "${PINNED_COMMIT}"
