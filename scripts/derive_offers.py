#!/usr/bin/env python3
"""Derive what we can offer from what we can prove.

An offer names the capabilities it needs. Its availability is computed from the
capability registry's dispositions and evidence, never declared. A capability is
only good enough for a customer-facing offer when it is production-supported,
carries provider-level evidence with references, and was observed recently
enough. Anything else yields ``unavailable`` with the blocking capability named,
because an unexplained "unavailable" is indistinguishable from a bug.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "platform/offers.catalog.json"
REGISTRY = ROOT / "schemas/capabilities.json"

EVIDENCE_ORDER = [
    "none",
    "declaration-only",
    "code-presence",
    "provider-manifest",
    "independent-review",
]

DELIVERY_MODES = {"managed", "self-hosted", "client-owned"}
TIER_STATES = {
    "supported": {"production-supported"},
    "operational": {"healthy", "production-supported"},
}
DEFAULT_TIER = "supported"


def evidence_rank(evidence: str) -> int:
    try:
        return EVIDENCE_ORDER.index(evidence)
    except ValueError:
        return -1


def parse_timestamp(value: str) -> datetime:
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def evaluate_capability(
    capability: dict, minimum_evidence: str, now: datetime, tier: str = DEFAULT_TIER
) -> list[dict]:
    """Return the reasons this capability cannot support an offer tier. Empty means it can."""
    disposition = capability.get("disposition") or {}
    state = disposition.get("lifecycleState")
    reasons: list[dict] = []

    def block(reason: str, detail: str) -> None:
        reasons.append({"reason": reason, "detail": detail})

    if disposition.get("productionSupported") is True and state != "production-supported":
        block("state-contradicts-support", f"lifecycleState={state!r}")
    elif state not in TIER_STATES[tier]:
        block(
            "not-production-supported" if tier == "supported" else "not-operational",
            f"lifecycleState={state!r} is below the {tier!r} tier",
        )

    if not disposition.get("evidenceRefs"):
        block("no-evidence-reference", "evidenceRefs is empty")

    evidence = disposition.get("evidence")
    if evidence_rank(evidence) < evidence_rank(minimum_evidence):
        block("evidence-class-insufficient", f"{evidence!r} below {minimum_evidence!r}")

    observed = disposition.get("evidenceObservedAt")
    max_age = disposition.get("maxEvidenceAgeSeconds")
    if not observed:
        block("no-observation-timestamp", "evidenceObservedAt is absent, so freshness cannot be established")
    elif not isinstance(max_age, int) or max_age <= 0:
        block("no-freshness-bound", "maxEvidenceAgeSeconds is absent or non-positive")
    else:
        try:
            age = now - parse_timestamp(observed)
        except ValueError:
            block("unparseable-observation-timestamp", repr(observed))
        else:
            if age > timedelta(seconds=max_age):
                block("evidence-stale", f"age={int(age.total_seconds())}s exceeds {max_age}s")

    return reasons


def derive_offer(offer: dict, capabilities: dict[str, dict], minimum_evidence: str, now: datetime) -> dict:
    tier = offer.get("tier", DEFAULT_TIER)
    minimum = offer.get("minimumEvidenceClass", minimum_evidence)
    blocking: list[dict] = []
    for identifier in offer.get("requiresCapabilities", []):
        capability = capabilities.get(identifier)
        if capability is None:
            blocking.append({"capabilityId": identifier, "reason": "capability-missing", "detail": "not in the registry"})
            continue
        for reason in evaluate_capability(capability, minimum, now, tier):
            blocking.append({"capabilityId": identifier, **reason})

    required = len(offer.get("requiresCapabilities", []))
    blocked_ids = {item["capabilityId"] for item in blocking}
    return {
        "id": offer.get("id"),
        "name": offer.get("name"),
        "deliveryMode": offer.get("deliveryMode"),
        "tier": tier,
        "customerFacing": bool(offer.get("customerFacing")),
        "availability": "unavailable" if blocking else "available",
        "requiredCapabilities": required,
        "supportedCapabilities": required - len(blocked_ids),
        "blocking": blocking,
    }


def derive(catalog: dict, registry: dict, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    minimum = catalog.get("minimumEvidenceClass", "provider-manifest")
    capabilities = {item["id"]: item for item in registry.get("capabilities", []) if "id" in item}
    offers = [derive_offer(offer, capabilities, minimum, now) for offer in catalog.get("offers", [])]
    available = [item["id"] for item in offers if item["availability"] == "available"]
    return {
        "contractVersion": catalog.get("contractVersion"),
        "observedAt": now.isoformat().replace("+00:00", "Z"),
        "minimumEvidenceClass": minimum,
        "summary": {
            "total": len(offers),
            "available": len(available),
            "unavailable": len(offers) - len(available),
        },
        "offers": offers,
    }


ARTIFACT = ROOT / "platform/derived-offers.json"


def main(argv: list[str]) -> int:
    out = None
    write = False
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg == "--write":
            write = True
        elif arg == "--out":
            if not args:
                print("derive-offers: --out needs a path", file=sys.stderr)
                return 2
            out = Path(args.pop(0))
        else:
            print(f"derive-offers: unknown argument {arg!r}", file=sys.stderr)
            return 2

    try:
        catalog = json.loads(CATALOG.read_text())
        registry = json.loads(REGISTRY.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"derive-offers: cannot read inputs: {exc}", file=sys.stderr)
        return 2

    result = derive(catalog, registry)
    payload = json.dumps(result, indent=2) + "\n"
    if write:
        (out or ARTIFACT).write_text(payload)
        print(f"derive-offers: wrote {out or ARTIFACT}", file=sys.stderr)
        return 0
    sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
