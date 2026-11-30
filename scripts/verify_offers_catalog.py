#!/usr/bin/env python3
"""Refuse an offer catalog that could promise something the system cannot prove.

The catalog is a dependency declaration, not a price list. This gate enforces
that structurally: an offer may not carry an availability claim of its own, every
capability it requires must exist and be live, and the derived result must agree
with the registry's own production-supported count.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from derive_offers import DELIVERY_MODES, derive  # noqa: E402

CATALOG = ROOT / "platform/offers.catalog.json"
REGISTRY = ROOT / "schemas/capabilities.json"
REFERENCES = ROOT / "platform/repository-references.json"

REQUIRED_OFFER = {"id", "name", "description", "deliveryMode", "customerFacing", "tier", "requiresCapabilities"}
TIERS = {"supported", "operational"}
FORBIDDEN_OFFER_KEYS = {"availability", "available", "productionSupported", "supported", "price", "priceUsd"}
NON_SELLABLE_STATES = {"historical", "unavailable"}


def fail(message: str) -> None:
    print(f"offers-catalog: {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> int:
    try:
        catalog = json.loads(CATALOG.read_text())
        registry = json.loads(REGISTRY.read_text())
        references = json.loads(REFERENCES.read_text())["repositories"]
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read inputs: {exc}")

    offers = catalog.get("offers")
    if not isinstance(offers, list) or not offers:
        fail("offers must be a non-empty list")

    minimum = catalog.get("minimumEvidenceClass")
    if minimum not in {"none", "declaration-only", "code-presence", "provider-manifest", "independent-review"}:
        fail(f"minimumEvidenceClass {minimum!r} is not an evidence class")

    capabilities = {item["id"]: item for item in registry.get("capabilities", []) if "id" in item}
    archived = {name for name, item in references.items() if item.get("state") == "archived"}

    seen: set[str] = set()
    for offer in offers:
        if not isinstance(offer, dict):
            fail("every offer must be an object")
        identifier = offer.get("id")
        if not isinstance(identifier, str) or not identifier:
            fail("every offer needs a non-empty id")
        if identifier in seen:
            fail(f"duplicate offer id {identifier!r}")
        seen.add(identifier)

        missing = REQUIRED_OFFER - set(offer)
        if missing:
            fail(f"{identifier} is missing {sorted(missing)}")
        forbidden = FORBIDDEN_OFFER_KEYS & set(offer)
        if forbidden:
            fail(
                f"{identifier} declares {sorted(forbidden)}. Availability is derived, never declared; "
                "remove the field rather than keeping it in sync by hand"
            )
        if offer.get("tier") not in TIERS:
            fail(f"{identifier} has unknown tier {offer.get('tier')!r}")
        if offer["deliveryMode"] not in DELIVERY_MODES:
            fail(f"{identifier} has unknown deliveryMode {offer['deliveryMode']!r}")
        if not isinstance(offer["customerFacing"], bool):
            fail(f"{identifier} customerFacing must be a boolean")

        required = offer["requiresCapabilities"]
        if not isinstance(required, list) or not required:
            fail(f"{identifier} must require at least one capability")
        if len(set(required)) != len(required):
            fail(f"{identifier} repeats a capability")
        for capability_id in required:
            capability = capabilities.get(capability_id)
            if capability is not None and offer.get("tier") == "operational":
                effect = capability.get("sideEffectClass")
                if effect != "read":
                    fail(
                        f"{identifier} is an operational-tier offer but requires {capability_id!r} with "
                        f"sideEffectClass {effect!r}; only read-class capability may be sold below the supported tier"
                    )
            if capability is None:
                fail(f"{identifier} requires {capability_id!r}, which is not in the registry")
            disposition = capability.get("disposition") or {}
            owner = disposition.get("ownerRepository")
            if owner in archived:
                fail(f"{identifier} requires {capability_id!r} from archived repository {owner}")

    derived = derive(catalog, registry)
    supported = sum(1 for item in capabilities.values() if (item.get("disposition") or {}).get("productionSupported"))

    supported_tier_available = [item["id"] for item in derived["offers"] if item["tier"] == "supported" and item["availability"] == "available"]
    if supported == 0 and supported_tier_available:
        fail(
            f"{supported_tier_available} derive as available at the supported tier while the registry reports "
            "0 production-supported capabilities; the two sources disagree"
        )
    for offer in derived["offers"]:
        if offer["tier"] == "supported" and offer["availability"] == "available" and supported == 0:
            fail(f"{offer['id']} is available at the supported tier with nothing production-supported")

    for offer in derived["offers"]:
        if offer["availability"] == "available":
            for capability_id in next(o for o in offers if o["id"] == offer["id"])["requiresCapabilities"]:
                state = (capabilities[capability_id].get("disposition") or {}).get("lifecycleState")
                if state in NON_SELLABLE_STATES:
                    fail(f"{offer['id']} derives as available on {capability_id!r} whose state is {state!r}")

    print(
        f"offers-catalog: {len(offers)} offer(s), {derived['summary']['available']} available, "
        f"{derived['summary']['unavailable']} unavailable, {supported} production-supported capability(ies)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
