#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(git rev-parse --show-toplevel)"
ARTIFACT_DIR="${ROOT_DIR}/test-results/lifecycle-control-gates"
LOG_FILE="${ARTIFACT_DIR}/lifecycle-control-gates.log"
SUMMARY_FILE="${ARTIFACT_DIR}/summary.md"

mkdir -p "${ARTIFACT_DIR}"
: > "${LOG_FILE}"

BRANCH_NAME="$(git branch --show-current)"
HEAD_SHA="$(git rev-parse HEAD)"
GENERATED_AT="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"

{
  echo "# Lifecycle/control gates summary"
  echo
  echo "- Branch: \`${BRANCH_NAME}\`"
  echo "- Head: \`${HEAD_SHA}\`"
  echo "- Generated (UTC): \`${GENERATED_AT}\`"
  echo
  echo "## Checks"
} > "${SUMMARY_FILE}"

failures=0

run_check() {
  local check_name="$1"
  shift

  echo "[lifecycle-control-gates] RUN ${check_name}" | tee -a "${LOG_FILE}"

  if "$@" >> "${LOG_FILE}" 2>&1; then
    echo "- PASS: \`${check_name}\`" >> "${SUMMARY_FILE}"
    echo "[lifecycle-control-gates] PASS ${check_name}" | tee -a "${LOG_FILE}"
  else
    local status=$?
    failures=$((failures + 1))
    echo "- FAIL(${status}): \`${check_name}\`" >> "${SUMMARY_FILE}"
    echo "[lifecycle-control-gates] FAIL ${check_name} (exit ${status})" | tee -a "${LOG_FILE}"
  fi
}

run_check "verify_service_catalog" python3 scripts/verify_service_catalog.py
run_check "verify_managed_nexus_deployment" python3 scripts/verify_managed_nexus_deployment.py
run_check "verify_provider_capabilities" python3 scripts/verify_provider_capabilities.py
run_check "verify_capabilities_catalog" python3 scripts/verify_capabilities_catalog.py
run_check "verify_offers_catalog" python3 scripts/verify_offers_catalog.py
run_check "verify_derived_offers_artifact" python3 scripts/verify_derived_offers_artifact.py
run_check "verify_governance_provider_slots" python3 scripts/verify_governance_provider_slots.py
run_check "verify_repository_references" python3 scripts/verify_repository_references.py
run_check "verify_ci_orb_pin" python3 scripts/verify_ci_orb_pin.py
run_check "verify_platform_economy" python3 scripts/verify_platform_economy.py
run_check "verify_vault_read_sop" python3 scripts/verify_vault_read_sop.py
run_check "verify_crypto_rail" python3 scripts/verify_crypto_rail.py
run_check "verify_revenue_path" python3 scripts/verify_revenue_path.py
run_check "verify_lifecycle_control_gates" python3 scripts/verify_lifecycle_control_gates.py
run_check "verify_bos_production_boundary" python3 scripts/verify_bos_production_boundary.py
run_check "verify_submodule_integrity" python3 scripts/verify_submodule_integrity.py
run_check "verify_contamination_guard" python3 scripts/verify_contamination_guard.py
run_check "verify_tracked_artifacts" python3 scripts/verify_tracked_artifacts.py
run_check "verify_release_hygiene" python3 scripts/verify_release_hygiene.py
run_check "verify_knowledge_retention" python3 scripts/verify_knowledge_retention.py
run_check "verify_knowledge_store" python3 scripts/kb/validate_store.py
run_check "verify_compose_env_templates" python3 scripts/verify_compose_env_templates.py
run_check "verify_compose_images" python3 scripts/verify_compose_images.py
run_check "verify_submodule_secret_filenames" python3 scripts/verify_submodule_secret_filenames.py
run_check "verify_pr_bos_classification" python3 scripts/verify_pr_bos_classification.py
run_check "verify_acceptance_claims" python3 scripts/acceptance/org_acceptance.py --check

if (( failures > 0 )); then
  echo >> "${SUMMARY_FILE}"
  echo "**Result:** FAIL (${failures} check(s))" >> "${SUMMARY_FILE}"
  cat "${SUMMARY_FILE}"
  return 1 2>/dev/null || builtin exit 1
fi

echo >> "${SUMMARY_FILE}"
echo "**Result:** PASS" >> "${SUMMARY_FILE}"

cat "${SUMMARY_FILE}"
