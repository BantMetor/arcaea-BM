#!/usr/bin/env bash
set -euo pipefail

lab_root="${1:-/opt/scumaker-lab}"
cd "$lab_root"

set -a
. ./.env
. ./runtime-secrets.txt
set +a

base="http://127.0.0.1:9000/api/v3"
auth=(-H "Authorization: Bearer ${AUTHENTIK_BOOTSTRAP_TOKEN}")
json=(-H "Content-Type: application/json")

if ! grep -q '^OIDC_CLIENT_ID=' .env; then
  echo "OIDC_CLIENT_ID=$(openssl rand -hex 20)" >>.env
  echo "OIDC_CLIENT_SECRET=$(openssl rand -hex 32)" >>.env
fi

set -a
. ./.env
set +a

authorization_flow="$(
  curl -fsS "${auth[@]}" \
    "$base/flows/instances/?page_size=100" |
    jq -r '.results[] | select(.slug == "default-provider-authorization-implicit-consent") | .pk'
)"
invalidation_flow="$(
  curl -fsS "${auth[@]}" \
    "$base/flows/instances/?page_size=100" |
    jq -r '.results[] | select(.slug == "default-provider-invalidation-flow") | .pk'
)"
signing_key="$(
  curl -fsS "${auth[@]}" \
    "$base/crypto/certificatekeypairs/?page_size=20" |
    jq -r '.results[] | select(.name == "authentik Self-signed Certificate") | .pk'
)"

scopes="$(
  curl -fsS "${auth[@]}" \
    "$base/propertymappings/provider/scope/?page_size=100" |
    jq -c '[
      .results[] |
      select(.scope_name == "openid" or .scope_name == "email" or .scope_name == "profile") |
      .pk
    ]'
)"

user_json="$(
  curl -fsS "${auth[@]}" \
    "$base/core/users/?page_size=100" |
    jq -c '.results[] | select(.username == "oidcuser")'
)"

if [[ -z "$user_json" ]]; then
  payload="$(
    jq -n \
      --arg password "$OIDC_PASSWORD" \
      '{
        username: "oidcuser",
        name: "OIDC User",
        email: "auth@example.test",
        is_active: true,
        attributes: {
          email_verified_address: "auth@example.test"
        },
        path: "users"
      }'
  )"
  user_json="$(
    curl -fsS "${auth[@]}" "${json[@]}" \
      -X POST \
      -d "$payload" \
      "$base/core/users/"
  )"
fi

user_id="$(jq -r '.pk' <<<"$user_json")"
curl -fsS "${auth[@]}" "${json[@]}" \
  -X POST \
  -d "$(jq -n --arg password "$OIDC_PASSWORD" '{password: $password}')" \
  "$base/core/users/$user_id/set_password/" >/dev/null

provider_json="$(
  curl -fsS "${auth[@]}" \
    "$base/providers/oauth2/?page_size=100" |
    jq -c '.results[] | select(.name == "Discourse")'
)"

if [[ -z "$provider_json" ]]; then
  payload="$(
    jq -n \
      --arg authorization_flow "$authorization_flow" \
      --arg invalidation_flow "$invalidation_flow" \
      --arg signing_key "$signing_key" \
      --arg client_id "$OIDC_CLIENT_ID" \
      --arg client_secret "$OIDC_CLIENT_SECRET" \
      --argjson scopes "$scopes" \
      '{
        name: "Discourse",
        authorization_flow: $authorization_flow,
        invalidation_flow: $invalidation_flow,
        client_type: "confidential",
        grant_types: ["authorization_code", "refresh_token"],
        client_id: $client_id,
        client_secret: $client_secret,
        property_mappings: $scopes,
        redirect_uris: [
          {
            matching_mode: "strict",
            url: "https://bbs.43-128-47-72.sslip.io/auth/oidc/callback"
          }
        ],
        include_claims_in_id_token: true,
        sub_mode: "hashed_user_id",
        issuer_mode: "per_provider",
        access_code_validity: "minutes=1",
        access_token_validity: "minutes=5",
        refresh_token_validity: "days=30",
        signing_key: $signing_key
      }'
  )"
  provider_json="$(
    curl -fsS "${auth[@]}" "${json[@]}" \
      -X POST \
      -d "$payload" \
      "$base/providers/oauth2/"
  )"
fi

provider_id="$(jq -r '.pk' <<<"$provider_json")"

application_json="$(
  curl -fsS "${auth[@]}" \
    "$base/core/applications/?page_size=100" |
    jq -c '.results[] | select(.slug == "discourse")'
)"

if [[ -z "$application_json" ]]; then
  payload="$(
    jq -n \
      --argjson provider "$provider_id" \
      '{
        name: "Discourse Lab",
        slug: "discourse",
        provider: $provider,
        meta_launch_url: "https://bbs.43-128-47-72.sslip.io",
        meta_description: "Local Discourse and OIDC practice forum",
        meta_publisher: "SCU Maker Lab",
        policy_engine_mode: "any"
      }'
  )"
  application_json="$(
    curl -fsS "${auth[@]}" "${json[@]}" \
      -X POST \
      -d "$payload" \
      "$base/core/applications/"
  )"
fi

discovery="https://auth.43-128-47-72.sslip.io/application/o/discourse/.well-known/openid-configuration"

sudo docker compose exec -T \
  -u discourse \
  -w /var/www/discourse \
  discourse \
  env \
  RAILS_ENV=production \
  OIDC_CLIENT_ID="$OIDC_CLIENT_ID" \
  OIDC_CLIENT_SECRET="$OIDC_CLIENT_SECRET" \
  OIDC_DISCOVERY="$discovery" \
  bundle exec rails runner - <<'RUBY'
SiteSetting.openid_connect_discovery_document = ENV.fetch("OIDC_DISCOVERY")
SiteSetting.openid_connect_client_id = ENV.fetch("OIDC_CLIENT_ID")
SiteSetting.openid_connect_client_secret = ENV.fetch("OIDC_CLIENT_SECRET")
SiteSetting.openid_connect_authorize_scope = "openid email profile"
SiteSetting.openid_connect_match_by_email = true
SiteSetting.openid_connect_overrides_email = false
SiteSetting.openid_connect_allow_association_change = true
SiteSetting.openid_connect_email_verified_claim_fallback = false
SiteSetting.enable_local_logins = true
SiteSetting.openid_connect_enabled = true

puts({
  oidc_enabled: SiteSetting.openid_connect_enabled,
  local_logins: SiteSetting.enable_local_logins,
  match_by_email: SiteSetting.openid_connect_match_by_email,
  association_change: SiteSetting.openid_connect_allow_association_change,
  discovery: SiteSetting.openid_connect_discovery_document
}.inspect)
RUBY

echo "OIDC test user id: $user_id"
echo "OAuth2 provider id: $provider_id"
echo "Application slug: discourse"
echo "Discovery URL: $discovery"
