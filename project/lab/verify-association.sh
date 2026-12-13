#!/usr/bin/env bash
set -euo pipefail

lab_root="${1:-/opt/scumaker-lab}"
cd "$lab_root"

sudo docker compose exec -T \
  -u discourse \
  -w /var/www/discourse \
  discourse \
  env RAILS_ENV=production bundle exec rails runner - <<'RUBY'
UserAssociatedAccount.where(provider_name: "oidc").each do |association|
  puts({
    provider: association.provider_name,
    provider_uid: association.provider_uid,
    user_id: association.user_id,
    username: association.user&.username,
    email: association.info&.dig("email")
  }.inspect)
end
RUBY
