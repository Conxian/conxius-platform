#!/usr/bin/env bash
set -euo pipefail

MIN_HOURS="${1-}"
SOURCE_SHA="${2-}"
NOW_EPOCH="${3-}"

FLOOR_HOURS=12
HIGH_RISK_HOURS="${HIGH_RISK_DWELL_HOURS:-24}"
CRITICAL_HOURS="${CRITICAL_DWELL_HOURS:-48}"

case "$MIN_HOURS" in
  ''|*[!0-9]*)
    echo "error=MIN_MAINNET_DWELL_HOURS must be a non-negative integer" >&2
    exit 2
    ;;
esac

if [ "$MIN_HOURS" -lt "$FLOOR_HOURS" ]; then
  echo "error=MIN_MAINNET_DWELL_HOURS must be at least ${FLOOR_HOURS}" >&2
  exit 2
fi

for value in "$HIGH_RISK_HOURS" "$CRITICAL_HOURS"; do
  case "$value" in
    ''|*[!0-9]*)
      echo "error=HIGH_RISK_DWELL_HOURS and CRITICAL_DWELL_HOURS must be non-negative integers" >&2
      exit 2
      ;;
  esac
done

case "$NOW_EPOCH" in
  ''|*[!0-9]*)
    echo "error=current epoch must be a non-negative integer" >&2
    exit 2
    ;;
esac

if ! git cat-file -e "${SOURCE_SHA}^{commit}" 2>/dev/null; then
  echo "error=source SHA is not an available commit" >&2
  exit 3
fi

read -r _ FIRST_PARENT SECOND_PARENT EXTRA <<EOF
$(git rev-list --parents -n 1 "$SOURCE_SHA")
EOF

if [ -z "${FIRST_PARENT:-}" ] || [ -z "${SECOND_PARENT:-}" ] || [ -n "${EXTRA:-}" ]; then
  echo "error=staged head must be an exact two-parent merge commit; staged-entry evidence is unavailable" >&2
  exit 4
fi

STAGED_ENTRY_EPOCH=$(git show -s --format=%ct "$SOURCE_SHA")
if [ "$NOW_EPOCH" -lt "$STAGED_ENTRY_EPOCH" ]; then
  echo "error=staged-entry timestamp is in the future" >&2
  exit 5
fi

EFFECTIVE_HOURS="$MIN_HOURS"
RISK="standard"
REASONS=()

CHANGED=$(git diff --name-only "$FIRST_PARENT" "$SOURCE_SHA" || true)
if printf '%s\n' "$CHANGED" | grep -Eq '^(security/|\.github/workflows/|attestations/|docs/runbooks/ROLLBACK\.md|scripts/(verify_|sign_|release_))'; then
  RISK="high"
  REASONS+=("security or release-control paths changed")
  if [ "$EFFECTIVE_HOURS" -lt "$HIGH_RISK_HOURS" ]; then
    EFFECTIVE_HOURS="$HIGH_RISK_HOURS"
  fi
fi

if printf '%s\n' "$CHANGED" | grep -Eq '^(contracts/|attestations/trust/)'; then
  RISK="critical"
  REASONS+=("contracts or trust-root paths changed")
  if [ "$EFFECTIVE_HOURS" -lt "$CRITICAL_HOURS" ]; then
    EFFECTIVE_HOURS="$CRITICAL_HOURS"
  fi
fi

if git show "$SOURCE_SHA:release/checklist.json" 2>/dev/null | grep -Eq '"breaking_changes"[[:space:]]*:[[:space:]]*true'; then
  RISK="high"
  REASONS+=("breaking change checklist")
  if [ "$EFFECTIVE_HOURS" -lt "$HIGH_RISK_HOURS" ]; then
    EFFECTIVE_HOURS="$HIGH_RISK_HOURS"
  fi
fi

AGE_SECONDS=$((NOW_EPOCH - STAGED_ENTRY_EPOCH))
MINIMUM_SECONDS=$((EFFECTIVE_HOURS * 3600))

echo "staged_entry_epoch=$STAGED_ENTRY_EPOCH"
echo "age_seconds=$AGE_SECONDS"
echo "minimum_seconds=$MINIMUM_SECONDS"
echo "minimum_hours=$EFFECTIVE_HOURS"
echo "risk=$RISK"
echo "risk_reasons=$(IFS=';'; echo "${REASONS[*]:-none}")"
if [ "$AGE_SECONDS" -ge "$MINIMUM_SECONDS" ]; then
  echo "eligible=true"
else
  echo "eligible=false"
fi
