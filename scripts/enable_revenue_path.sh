#!/usr/bin/env bash
# Enable the revenue path on a gateway host, in one run, with verification.
#
# What it does, in order:
#   1. back up the gateway env file
#   2. upsert the Lightning and pricing variables
#   3. restart the gateway
#   4. verify: every paid plan quotes, and the Lightning rail reports a backend
#
# It exits non-zero when verification fails, so it is safe to run unattended.
#
# Usage:
#   ./scripts/enable_revenue_path.sh --nwc-uri 'nostr+walletconnect://...'
#   ./scripts/enable_revenue_path.sh --invoice-url https://lnbits --invoice-key KEY
#   ./scripts/enable_revenue_path.sh --nwc-uri '...' --btc-reference 95000
#
# See docs/operations/BILLING_RAIL_ENABLEMENT_SOP.md before running this.

set -euo pipefail

ENV_FILE="/etc/conxian-gateway.env"
SERVICE=""
BASE_URL="https://api.conxian-labs.com"
NWC_URI=""
INVOICE_URL=""
INVOICE_KEY=""
BTC_REFERENCE=""
DRY_RUN=0

PAID_PLANS=("indie" "business")

die() { printf 'enable-revenue-path: %s\n' "$*" >&2; exit 1; }
info() { printf '  %s\n' "$*"; }

usage() {
  sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --nwc-uri)        NWC_URI="${2:-}"; shift 2 ;;
    --invoice-url)    INVOICE_URL="${2:-}"; shift 2 ;;
    --invoice-key)    INVOICE_KEY="${2:-}"; shift 2 ;;
    --btc-reference)  BTC_REFERENCE="${2:-}"; shift 2 ;;
    --env-file)       ENV_FILE="${2:-}"; shift 2 ;;
    --service)        SERVICE="${2:-}"; shift 2 ;;
    --base-url)       BASE_URL="${2:-}"; shift 2 ;;
    --dry-run)        DRY_RUN=1; shift ;;
    -h|--help)        usage 0 ;;
    *) die "unknown argument: $1 (try --help)" ;;
  esac
done

[ "$(id -u)" -eq 0 ] || [ "$DRY_RUN" -eq 1 ] || die "must run as root to edit $ENV_FILE and restart the service"

if [ -z "$NWC_URI" ] && [ -z "$INVOICE_URL" ]; then
  die "nothing to enable: pass --nwc-uri (L402 settlement) or --invoice-url (subscriptions)"
fi

if [ -n "$NWC_URI" ]; then
  case "$NWC_URI" in
    nostr+walletconnect://*) ;;
    *) die "--nwc-uri must start with nostr+walletconnect://" ;;
  esac
fi

if [ -n "$INVOICE_URL" ] && [ -z "$INVOICE_KEY" ]; then
  die "--invoice-url requires --invoice-key"
fi

[ -f "$ENV_FILE" ] || die "env file not found: $ENV_FILE"

if [ -z "$SERVICE" ]; then
  SERVICE="$(systemctl list-units --type=service --no-legend 2>/dev/null \
    | awk '{print $1}' | grep -i gateway | head -1 || true)"
fi
[ -n "$SERVICE" ] || die "could not detect the gateway service; pass --service NAME"
info "service: $SERVICE"
info "env file: $ENV_FILE"

backup="${ENV_FILE}.bak.$(date +%Y%m%d%H%M%S)"
if [ "$DRY_RUN" -eq 1 ]; then
  info "dry-run: would back up to $backup"
else
  cp "$ENV_FILE" "$backup"
  info "backed up to $backup"
fi

# upsert KEY VALUE — replace an existing assignment or append. Never echoes the value.
upsert() {
  local key="$1" value="$2"
  if grep -q "^${key}=" "$ENV_FILE" 2>/dev/null; then
    if [ "$DRY_RUN" -eq 1 ]; then
      info "dry-run: would update $key"
      return
    fi
    # Rewrite via a temp file so a secret never lands in argv of another tool.
    local tmp; tmp="$(mktemp)"
    awk -v k="$key" -v v="$value" '
      BEGIN { done = 0 }
      $0 ~ "^" k "=" { print k "=" v; done = 1; next }
      { print }
      END { if (!done) print k "=" v }
    ' "$ENV_FILE" > "$tmp"
    chmod --reference="$ENV_FILE" "$tmp"
    mv "$tmp" "$ENV_FILE"
    info "updated $key"
  else
    if [ "$DRY_RUN" -eq 1 ]; then
      info "dry-run: would add $key"
      return
    fi
    printf '%s=%s\n' "$key" "$value" >> "$ENV_FILE"
    info "added $key"
  fi
}

if [ -n "$NWC_URI" ]; then
  upsert NWC_URI "$NWC_URI"
fi
if [ -n "$INVOICE_URL" ]; then
  upsert LIGHTNING_INVOICE_CREATE_URL "${INVOICE_URL%/}/api/v1/payments"
  upsert LIGHTNING_INVOICE_CHECK_URL "${INVOICE_URL%/}/api/v1/payments"
  upsert LIGHTNING_INVOICE_API_KEY "$INVOICE_KEY"
fi

# Prefer sats-native pricing. BILLING_PRICING_MODE only exists on builds that carry it,
# so fall back to the fiat anchor the current build already reads.
if [ -n "$BTC_REFERENCE" ]; then
  upsert BILLING_PRICING_MODE "sats"
  upsert BILLING_BTC_USD_REFERENCE "$BTC_REFERENCE"
  info "note: sats pricing requested; BILLING_BTC_USD_REFERENCE set as the pre-build fallback"
else
  upsert BILLING_PRICING_MODE "sats"
fi

if [ "$DRY_RUN" -eq 1 ]; then
  info "dry-run: stopping before restart and verification"
  exit 0
fi

info "restarting $SERVICE"
systemctl restart "$SERVICE"

info "waiting for the gateway to answer"
for _ in $(seq 1 30); do
  code="$(curl -s -o /dev/null -m 3 -w '%{http_code}' "${BASE_URL%/}/api/v1/agent/capabilities" || true)"
  case "$code" in
    200|401) break ;;
  esac
  sleep 2
done

status=0

for plan in "${PAID_PLANS[@]}"; do
  code="$(curl -s -o /tmp/rp-quote.json -m 10 -w '%{http_code}' \
    -X POST -H 'Content-Type: application/json' \
    -d "{\"plan\":\"$plan\"}" "${BASE_URL%/}/api/v1/billing/quote" || true)"
  if [ "$code" = "200" ]; then
    info "plan $plan quotes (HTTP 200)"
  else
    printf '  plan %s FAILED: HTTP %s — %s\n' "$plan" "$code" "$(head -c 200 /tmp/rp-quote.json 2>/dev/null)" >&2
    status=1
  fi
done

rail="$(curl -s -m 10 "${BASE_URL%/}/api/v1/agent/capabilities" || true)"
if printf '%s' "$rail" | grep -qi 'lightning'; then
  info "lightning rail reported by /api/v1/agent/capabilities"
else
  printf '  lightning rail not reported; check NWC_URI or LIGHTNING_INVOICE_*\n' >&2
  status=1
fi

if [ -f scripts/verify_revenue_path.py ]; then
  if python3 scripts/verify_revenue_path.py --live --base-url "$BASE_URL"; then
    info "verify_revenue_path --live: PASS"
  else
    status=1
  fi
fi

if [ "$status" -eq 0 ]; then
  printf '\nenable-revenue-path: PASS\n'
  printf 'Next: confirm one real payment, then record its preimage in platform/crypto-rail.evidence.json.\n'
else
  printf '\nenable-revenue-path: FAIL — see messages above. Restore %s if needed.\n' "$backup" >&2
fi
exit "$status"
