#!/usr/bin/env bash
set -euo pipefail

public_host="${1:-43.128.47.72}"
key_dir="/etc/arcaea-tunnel"
private_key="${key_dir}/id_ed25519"

if [[ ${EUID} -ne 0 ]]; then
	printf 'Run this script with sudo.\n' >&2
	exit 1
fi

install -d -m 0700 "${key_dir}"

if [[ ! -f "${private_key}" ]]; then
	ssh-keygen \
		-t ed25519 \
		-f "${private_key}" \
		-N "" \
		-C "arcaea-public@bm"
fi

chmod 0600 "${private_key}"
chmod 0644 "${private_key}.pub"

ssh-keyscan \
	-T 10 \
	-t ed25519 \
	"${public_host}" \
	2>/dev/null \
	| install -m 0600 /dev/stdin "${key_dir}/known_hosts"

printf '\nAdd the following line to the arcaea-tunnel account on %s:\n\n' "${public_host}"
printf 'restrict,port-forwarding,permitlisten="127.0.0.1:18080" %s\n' "$(cat "${private_key}.pub")"
