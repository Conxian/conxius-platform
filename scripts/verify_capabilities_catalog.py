#!/usr/bin/env python3
"""Keep the static capability registry honest.

A capability record is a declaration. This gate refuses a registry that presents
an archived, product-owned, or unevidenced record as production-supported, and
refuses a registry that describes conxius-orbit as a live execution surface.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "schemas/capabilities.json"
REFERENCES = ROOT / "platform/repository-references.json"
SERVICE_CATALOG = ROOT / "platform/services.catalog.json"

LIFECYCLE_STATES = {"known", "configured", "healthy", "production-supported", "unavailable", "historical"}
REQUIRED_CAPABILITY = {"id", "name", "owner", "description", "sideEffectClass", "authentication", "retryability", "disposition"}
REQUIRED_DISPOSITION = {"lifecycleState", "ownerRepository", "productionSupported", "evidence", "evidenceRefs", "bitcoinRooted", "note"}
OPTIONAL_DISPOSITION = {"evidenceObservedAt", "maxEvidenceAgeSeconds"}
DISPOSITION_KEYS = REQUIRED_DISPOSITION | OPTIONAL_DISPOSITION
EVIDENCE_CLASSES = {"none", "declaration-only", "code-presence", "provider-manifest", "independent-review"}
FRESH_CLASSES = {"provider-manifest", "independent-review"}


def fail(message: str) -> None:
    print(f"capabilities-catalog: {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> int:
    try:
        registry = json.loads(REGISTRY.read_text())
        references = json.loads(REFERENCES.read_text())["repositories"]
        catalog = json.loads(SERVICE_CATALOG.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read registry inputs: {exc}")

    # `deleted` must be excluded exactly like `archived`: a repository that no longer
    # exists cannot back a production-supported claim either.
    archived = {
        name
        for name, item in references.items()
        if item.get("state") in {"archived", "deleted"}
    }
    capabilities = registry.get("capabilities")
    if not isinstance(capabilities, list) or not capabilities:
        fail("capabilities must be a non-empty list")

    first_wave = registry.get("firstWaveCapabilitySet")
    if not isinstance(first_wave, list) or not first_wave:
        fail("firstWaveCapabilitySet must be a non-empty list")

    ids = [capability.get("id") for capability in capabilities]
    if len(ids) != len(set(ids)):
        fail("capability ids must be unique")
    if set(first_wave) != set(ids):
        fail("firstWaveCapabilitySet must match the declared capability ids exactly")

    orbit = registry.get("orbitDisposition") or {}
    if orbit.get("activeDependency") is not False:
        fail("orbitDisposition must record activeDependency=false")
    orbit_repository = orbit.get("repository")
    orbit_recorded = references.get(orbit_repository, {}).get("state")
    if orbit_recorded not in {"archived", "deleted"}:
        fail(
            "orbitDisposition.repository must be recorded as archived or deleted in "
            f"platform/repository-references.json (found {orbit_recorded!r})"
        )
    if orbit.get("state") != orbit_recorded:
        fail(
            "orbitDisposition.state must match repository-references.json: "
            f"{orbit.get('state')!r} != {orbit_recorded!r}"
        )

    service_owners = {service["ownerRepository"] for service in catalog.get("services", [])}
    supported = 0

    for capability in capabilities:
        identifier = capability.get("id", "<unknown>")
        missing = REQUIRED_CAPABILITY - capability.keys()
        if missing:
            fail(f"{identifier} missing {sorted(missing)}")

        disposition = capability["disposition"]
        if not isinstance(disposition, dict):
            fail(f"{identifier} disposition must be an object")
        unknown = set(disposition) - DISPOSITION_KEYS
        if unknown:
            fail(f"{identifier} disposition has unknown fields {sorted(unknown)}")
        missing = REQUIRED_DISPOSITION - disposition.keys()
        if missing:
            fail(f"{identifier} disposition missing {sorted(missing)}")

        state = disposition["lifecycleState"]
        if state not in LIFECYCLE_STATES:
            fail(f"{identifier} has invalid lifecycle state {state!r}")

        owner_repository = disposition["ownerRepository"]
        if "/" not in owner_repository:
            fail(f"{identifier} has an invalid ownerRepository")

        is_supported = disposition["productionSupported"]
        if not isinstance(is_supported, bool):
            fail(f"{identifier} productionSupported must be a boolean")

        if is_supported:
            supported += 1
            if state != "production-supported":
                fail(f"{identifier} claims productionSupported but its lifecycle state is {state!r}")
            if not disposition["evidenceRefs"]:
                fail(f"{identifier} claims productionSupported without any evidence reference")
            if owner_repository in archived:
                fail(f"{identifier} claims productionSupported from archived repository {owner_repository}")

        if owner_repository in archived and state not in {"historical", "unavailable"}:
            fail(f"{identifier} is owned by archived {owner_repository} and must be historical or unavailable, not {state!r}")

        if state in {"historical", "unavailable"} and is_supported:
            fail(f"{identifier} is {state} but claims productionSupported")

        if disposition["evidence"] not in EVIDENCE_CLASSES:
            fail(f"{identifier} has an unknown evidence class {disposition['evidence']!r}")

        # A class that implies a provider observation is worthless without the
        # observation time and its bound, so demand both rather than trusting prose.
        if disposition["evidence"] in FRESH_CLASSES:
            observed = disposition.get("evidenceObservedAt")
            bound = disposition.get("maxEvidenceAgeSeconds")
            if not isinstance(observed, str) or not observed:
                fail(f"{identifier} claims {disposition['evidence']} evidence without evidenceObservedAt")
            if not isinstance(bound, int) or isinstance(bound, bool) or bound <= 0:
                fail(f"{identifier} claims {disposition['evidence']} evidence without a positive maxEvidenceAgeSeconds")
            try:
                from datetime import datetime as _dt

                parsed = _dt.fromisoformat(observed.replace("Z", "+00:00"))
            except ValueError:
                fail(f"{identifier} evidenceObservedAt is not ISO 8601: {observed!r}")
            if parsed.tzinfo is None:
                fail(f"{identifier} evidenceObservedAt must carry a UTC offset")

        if not isinstance(disposition["bitcoinRooted"], bool):
            fail(f"{identifier} disposition.bitcoinRooted must be a boolean")
        if registry.get("registryStatus", {}).get("scope") == "bitcoin-l1" and disposition["bitcoinRooted"] is False:
            # Market records are the only declared exception, and they are unavailable.
            if state not in {"unavailable", "historical"}:
                fail(f"{identifier} is not Bitcoin-rooted under bitcoin-l1 scope and must be unavailable or historical")

        if not isinstance(disposition["evidenceRefs"], list):
            fail(f"{identifier} evidenceRefs must be a list")
        if disposition["evidence"] in {"provider-manifest", "independent-review"} and not disposition["evidenceRefs"]:
            fail(f"{identifier} declares evidence class {disposition['evidence']!r} without references")

        if not str(disposition["note"]).strip():
            fail(f"{identifier} disposition requires a note stating what is unavailable")

        owner = capability["owner"]
        if owner == "platform" and owner_repository not in service_owners and owner_repository != "Conxian/conxius-platform":
            fail(f"{identifier} is platform-owned but {owner_repository} is not a platform service owner")

    status = registry.get("registryStatus") or {}
    if status.get("productionSupportedCount") != supported:
        fail(
            "registryStatus.productionSupportedCount "
            f"({status.get('productionSupportedCount')}) does not match the {supported} supported record(s)"
        )

    for banned in ("Platform\u2013Orbit", "Platform-Orbit"):
        if banned in str(registry.get("title", "")) or banned in str(registry.get("description", "")):
            fail("registry title/description must not present Orbit as an active platform surface")

    print(
        f"capabilities-catalog: PASS ({len(capabilities)} records, "
        f"{supported} production-supported, {len(archived)} archived repositories excluded)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
