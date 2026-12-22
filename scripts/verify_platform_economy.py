#!/usr/bin/env python3
"""Fail closed when the universal platform contract owns client/protocol economics or wallet custody."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
# This guard protects the universal platform contract surface. Legacy product,
# governance, and adapter implementations are tracked separately for migration.
SCAN_ROOTS = ("platform",)
REQUIRED_WALLET_CONTRACT_KEYS = {
    "schemaVersion", "ownerRepository", "consumer", "boundary", "platformMay",
    "platformMustNot", "requiredEvidence", "resourcePolicy", "availability",
}
FORBIDDEN = (
    "CONXIAN_PRIVATE_KEY", "NOSTR_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY",
    "private_key", "treasury", "yield_split", "liquidity_desk", "liquidity-desk",
    "protocol_fee", "founder_vesting", "custody", "sign_transaction",
)
SCANNED_SUFFIXES = {".ts", ".tsx", ".js", ".py", ".rs", ".json"}
ALLOWLIST = {
    # These contracts declare custody as a prohibited constant
    # ("custody": {"const": false}). verify_provider_capabilities.py enforces the
    # prohibition, so the token appears only as a guard, never as a claim.
    "platform/domain-service-map.json",
    "platform/neutral-m2m-intent.schema.json",
    "platform/platform.manifest.json",
    "platform/services.catalog.json",
    "platform/wallet-capability-sdk.contract.json",
    "platform/provider-capability-manifest.schema.json",
    # These two name treasury/execution capability ids precisely so the boundary is
    # visible. They are checked by _check_client_owned_offers instead of by substring.
    "platform/offers.catalog.json",
    "platform/derived-offers.json",
    # The payment provider registry names custody in order to require a
    # per-provider declaration and to block conversion/custody activities from
    # ever being marked available. The token is a control here, never a claim
    # that the platform holds funds: verify_revenue_path.py refuses a provider
    # with a gated activity whose status is "available", and refuses a sellable
    # surface on a rail with no permitted provider. That is the compensating
    # check, so the substring scan would only produce noise.
    "platform/payment-providers.json",
    "platform/revenue-path.json",
}
IGNORED_DIRS = {"__tests__", "tests", "docs", "openspec", ".next", "node_modules"}
LEGACY_SURFACES = {
    "src/governance",
    "src/conxian_nexus",
    "services/admin-dashboard/src/lib/governance",
    "services/admin-dashboard/src/app/page.tsx",
    "services/elizaos-plugin-conxian/src/actions.ts",
    "services/elizaos-plugin-conxian/src/conxianClient.ts",
}
# A provider manifest must declare custody:false on every capability, and
# verify_provider_capabilities.py rejects anything else. The token is therefore a
# prohibition here. Allowlisting the directory would hide a real custody claim, so
# assert the prohibition instead and skip only that one token.
PROVIDER_MANIFEST_PREFIX = "platform/provider-manifests/"


def _check_wallet_contract(root: Path) -> list[str]:
    contract = root / "platform" / "wallet-capability-sdk.contract.json"
    if not contract.exists():
        return ["platform/wallet-capability-sdk.contract.json: missing"]
    document = json.loads(contract.read_text())
    violations = []
    missing = REQUIRED_WALLET_CONTRACT_KEYS - document.keys()
    if missing:
        violations.append(f"platform/wallet-capability-sdk.contract.json: missing keys {sorted(missing)}")
    if (
        document.get("boundary") != "sdk-only"
        or document.get("resourcePolicy", {}).get("destructiveMigration") is not False
    ):
        violations.append(
            "platform/wallet-capability-sdk.contract.json: wallet boundary must remain SDK-only and non-destructive"
        )
    return violations


def _check_manifest_custody(path: Path, relative: str) -> list[str]:
    try:
        document = json.loads(path.read_text())
    except json.JSONDecodeError as error:
        return [f"{relative}: unreadable provider manifest ({error.msg})"]
    violations = []
    for entry in document.get("capabilities") or []:
        capability_id = entry.get("capabilityId", "<unnamed>")
        if entry.get("custody") is not False:
            violations.append(
                f"{relative}: {capability_id}.custody must be false; the platform never holds funds or keys"
            )
    return violations


OFFER_DOCUMENTS = ("platform/offers.catalog.json", "platform/derived-offers.json")
CLIENT_OWNED_MARKERS = ("treasury", "execute")


def _check_client_owned_offers(root: Path) -> list[str]:
    """Any offer naming execution or treasury capability must stay client-owned and unavailable."""
    violations = []
    for relative in OFFER_DOCUMENTS:
        path = root / relative
        if not path.exists():
            continue
        document = json.loads(path.read_text())
        for offer in document.get("offers") or []:
            declared = json.dumps(offer).lower()
            if not any(marker in declared for marker in CLIENT_OWNED_MARKERS):
                continue
            label = offer.get("id", "<unnamed>")
            if offer.get("deliveryMode") != "client-owned":
                violations.append(f"{relative}: {label} must stay client-owned")
            if "availability" in offer and offer["availability"] != "unavailable":
                violations.append(f"{relative}: {label} must stay unavailable")
    return violations


def scan(root: Path) -> list[str]:
    violations = _check_wallet_contract(root)
    violations.extend(_check_client_owned_offers(root))
    for scan_root in SCAN_ROOTS:
        base = root / scan_root
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            if any(part in IGNORED_DIRS for part in path.relative_to(root).parts):
                continue
            if any(relative == legacy or relative.startswith(f"{legacy}/") for legacy in LEGACY_SURFACES):
                continue
            if relative in ALLOWLIST or path.suffix not in SCANNED_SUFFIXES:
                continue
            skipped = set()
            if relative.startswith(PROVIDER_MANIFEST_PREFIX):
                violations.extend(_check_manifest_custody(path, relative))
                skipped.add("custody")
            for number, line in enumerate(path.read_text(errors="ignore").splitlines(), 1):
                lowered = line.lower()
                for token in FORBIDDEN:
                    if token in skipped:
                        continue
                    if token.lower() in lowered:
                        violations.append(f"{relative}:{number}: {line.strip()}")
    return violations


def main() -> int:
    violations = scan(ROOT)
    if violations:
        print("Platform economy boundary violations detected:", file=sys.stderr)
        print("\n".join(violations), file=sys.stderr)
        return 1
    print("Platform economy boundary verified: no wallet custody or client/protocol economics detected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
