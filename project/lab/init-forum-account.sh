#!/usr/bin/env bash
set -euo pipefail

lab_root="${1:-/opt/scumaker-lab}"
cd "$lab_root"

set -a
. ./runtime-secrets.txt
set +a

sudo docker compose exec -T \
  -u discourse \
  -w /var/www/discourse \
  discourse \
  env RAILS_ENV=production LEGACY_PASSWORD="$LEGACY_PASSWORD" bundle exec rails runner - <<'RUBY'
user = User.find_by(username: "legacyuser")
user ||= User.new(
  username: "legacyuser",
  email: "legacy@example.test",
  name: "Legacy User",
)

user.email = "legacy@example.test"
user.password = ENV.fetch("LEGACY_PASSWORD") if user.new_record?
user.active = true
user.save! if user.new_record? || user.changed?
user.grant_admin! unless user.admin?
user.activate

puts({
  id: user.id,
  username: user.username,
  email: user.email,
  admin: user.admin?,
  active: user.active?
}.inspect)
RUBY
