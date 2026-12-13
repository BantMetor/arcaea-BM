#!/usr/bin/env bash
set -euo pipefail

lab_root="${1:-/opt/scumaker-lab}"
cd "$lab_root"

sudo docker compose exec -T \
  -u discourse \
  -w /var/www/discourse \
  discourse \
  env RAILS_ENV=production bundle exec rails runner - <<'RUBY'
removed = UserAssociatedAccount.where(provider_name: "oidc").destroy_all
puts "Removed #{removed.size} OIDC association(s)"
RUBY
