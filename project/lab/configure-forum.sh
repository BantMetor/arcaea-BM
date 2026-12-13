#!/usr/bin/env bash
set -euo pipefail

lab_root="${1:-/opt/scumaker-lab}"
cd "$lab_root"

sudo docker compose exec -T \
  -u discourse \
  -w /var/www/discourse \
  discourse \
  env RAILS_ENV=production bundle exec rails runner - <<'RUBY'
SiteSetting.force_https = true
SiteSetting.title = "SCU Maker OIDC Lab"
SiteSetting.site_description = "Discourse + authentik practice environment"
SiteSetting.login_required = false

puts({
  title: SiteSetting.title,
  force_https: SiteSetting.force_https,
  local_logins: SiteSetting.enable_local_logins,
  oidc_enabled: SiteSetting.openid_connect_enabled,
  association: SiteSetting.openid_connect_allow_association_change
}.inspect)
RUBY
