#!/usr/bin/env python3
"""Fail-closed validation of provider capability manifests.

The platform may display and orchestrate only capabilities a provider has
declared with a bound, fresh, signed, per-capability evidence record. This
validator enforces that boundary; it never promotes a capability on the strength
of code presence, unit tests, or an aggregate total.

Usage:
    verify_provider_capabilities.py [--now ISO8601] [--taxonomy PATH] [manifest ...]

With no manifest arguments, every manifest in ``platform/provider-manifests/``
is validated against the live taxonomy lock. An empty directory is a valid
pass: the platform then renders no production-supported capability, which is the
honest state until a provider owner publishes a pinned taxonomy.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "platform/provider-capability-manifest.schema.json"
TAXONOMY_LOCK = ROOT / "platform/provider-taxonomy.lock.json"
MANIFEST_DIR = ROOT / "platform/provider-manifests"
TRUST_ROOTS = ROOT / "platform/provider-trust-roots.json"
DEFAULT_MANIFESTS = sorted(MANIFEST_DIR.glob("*.manifest.json"))

SCHEMA_VERSION = "conxian.provider-capability-manifest.v1"
PROVIDER_IDS = {"gateway", "nexus", "core", "sdk", "governance", "platform"}
ALGORITHMS = {"ed25519", "secp256k1"}
LIFECYCLE_STATES = {"known", "configured", "healthy", "production-supported"}
OPERATION_CLASSES = {"read", "write", "route", "settle", "observe"}
EVIDENCE_DIMENSIONS = ("api", "implementation", "integration", "independentReview", "productionSupport")
EVIDENCE_STATES = {"not_evidenced", "evidenced"}

CAPABILITY_ID = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*){1,4}$")
REPOSITORY = re.compile(r"^Conxian/[A-Za-z0-9._-]{1,100}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")

TOP_LEVEL_KEYS = {"$schema", "schemaVersion", "provider", "scope", "binding", "signature", "capabilities"}
PROVIDER_KEYS = {"id", "repository", "sourceCommit", "taxonomyVersion", "observedAt"}
BINDING_KEYS = {"capabilityDigest", "trustRoot"}
SIGNATURE_KEYS = {"keyId", "algorithm", "signature"}
CAPABILITY_KEYS = {
    "capabilityId", "lifecycleState", "ownerRepository", "operationClasses", "bitcoinRooted",
    "aggregateOnly", "custody", "evidenceObservedAt", "maxEvidenceAgeSeconds", "evidence",
}
EVIDENCE_KEYS = set(EVIDENCE_DIMENSIONS) | {"references"}


class Rejection(Exception):
    """A manifest the platform must refuse to render or orchestrate."""


def parse_timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise Rejection(f"{field} must be an ISO 8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise Rejection(f"{field} is not a valid ISO 8601 timestamp: {exc}") from exc
    if parsed.tzinfo is None:
        raise Rejection(f"{field} must carry an explicit UTC offset")
    return parsed.astimezone(timezone.utc)


def capability_digest(capabilities: list[dict]) -> str:
    """Digest over the canonicalised capability list, sorted by id."""
    canonical = json.dumps(
        sorted(capabilities, key=lambda item: item.get("capabilityId", "")),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def check_closed_object(value: object, expected: set[str], label: str) -> dict:
    if not isinstance(value, dict):
        raise Rejection(f"{label} must be an object")
    unknown = set(value) - expected
    if unknown:
        raise Rejection(f"{label} has unknown fields: {sorted(unknown)}")
    missing = expected - set(value)
    if missing:
        raise Rejection(f"{label} is missing fields: {sorted(missing)}")
    return value


def load_trust_roots() -> dict:
    if not TRUST_ROOTS.exists():
        return {}
    try:
        document = json.loads(TRUST_ROOTS.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise Rejection(f"provider trust roots are unreadable: {exc}") from exc
    return document.get("providers") or {}


def verify_signature(provider_id: str, signature: dict, capabilities: list[dict]) -> None:
    """Verify the Ed25519 signature when a trust root exists for the provider.

    A provider with a registered trust root cannot opt out by inventing a key id,
    so this closes the bypass for every provider that has published a key.
    Providers without a trust root are shape-checked only, which is the residual
    gap recorded in docs/GAPS.md.
    """
    roots = load_trust_roots()
    root = roots.get(provider_id)
    if root is None:
        return
    if signature["keyId"] != root.get("keyId"):
        raise Rejection(
            f"provider {provider_id!r} has a registered trust root {root.get('keyId')!r} but the "
            f"manifest is signed by {signature['keyId']!r}"
        )
    if signature["algorithm"] != root.get("algorithm"):
        raise Rejection(f"signature algorithm {signature['algorithm']!r} does not match the registered trust root")
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:  # pragma: no cover - dependency is present in CI
        raise Rejection(f"cannot verify signature: {exc}") from exc

    public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(root["publicKeyHex"]))
    digest = capability_digest(capabilities)
    try:
        public_key.verify(bytes.fromhex(signature["signature"]), digest.encode("utf-8"))
    except (InvalidSignature, ValueError) as exc:
        raise Rejection(f"signature does not verify against the registered trust root: {exc}") from exc


def validate_manifest(manifest: object, taxonomy: dict, now: datetime) -> dict:
    document = check_closed_object(manifest, TOP_LEVEL_KEYS, "manifest")

    if document["schemaVersion"] != SCHEMA_VERSION:
        raise Rejection(f"unsupported schemaVersion {document['schemaVersion']!r}")

    provider = check_closed_object(document["provider"], PROVIDER_KEYS, "provider")
    provider_id = provider["id"]
    if provider_id not in PROVIDER_IDS:
        raise Rejection(f"unsupported provider id {provider_id!r}")
    if not isinstance(provider["repository"], str) or not REPOSITORY.fullmatch(provider["repository"]):
        raise Rejection("provider.repository is not a Conxian repository identifier")
    if not isinstance(provider["sourceCommit"], str) or not COMMIT.fullmatch(provider["sourceCommit"]):
        raise Rejection("provider.sourceCommit must be a full 40-character lowercase commit sha")
    taxonomy_version = provider["taxonomyVersion"]
    if not isinstance(taxonomy_version, str) or not 1 <= len(taxonomy_version) <= 64:
        raise Rejection("provider.taxonomyVersion must be a non-empty string of at most 64 characters")
    observed_at = parse_timestamp(provider["observedAt"], "provider.observedAt")

    pinned = taxonomy.get("providers", {}).get(provider_id)
    if pinned is None:
        raise Rejection(f"provider {provider_id!r} is absent from the taxonomy lock")
    if provider["repository"] != pinned.get("repository"):
        raise Rejection(
            f"provider {provider_id!r} must be owned by {pinned.get('repository')!r}, "
            f"not {provider['repository']!r}"
        )
    accepted = pinned.get("acceptedTaxonomyVersions") or []
    if taxonomy_version not in accepted:
        raise Rejection(
            f"taxonomyVersion {taxonomy_version!r} is not pinned for {provider_id!r} "
            f"(accepted: {accepted or 'none'}) — cross-repository contract drift"
        )

    if document["scope"] not in {"bitcoin-l1", "universal-chain"}:
        raise Rejection(f"unsupported scope {document['scope']!r}")

    binding = check_closed_object(document["binding"], BINDING_KEYS, "binding")
    if binding["trustRoot"] != "bitcoin-l1":
        raise Rejection("binding.trustRoot must be bitcoin-l1")
    if not isinstance(binding["capabilityDigest"], str) or not DIGEST.fullmatch(binding["capabilityDigest"]):
        raise Rejection("binding.capabilityDigest must be a sha256:<64 hex> digest")

    signature = check_closed_object(document["signature"], SIGNATURE_KEYS, "signature")
    if not isinstance(signature["keyId"], str) or not signature["keyId"].strip():
        raise Rejection("signature.keyId is required; unsigned manifests are rejected")
    if signature["algorithm"] not in ALGORITHMS:
        raise Rejection(f"unsupported signature algorithm {signature['algorithm']!r}")
    if not isinstance(signature["signature"], str) or len(signature["signature"]) < 32:
        raise Rejection("signature.signature is missing or too short to be a real signature")

    capabilities = document["capabilities"]
    if not isinstance(capabilities, list):
        raise Rejection("capabilities must be a list")
    if len(capabilities) > 512:
        raise Rejection("capabilities exceeds the 512-entry bound")

    seen: set[str] = set()
    states: dict[str, int] = {state: 0 for state in LIFECYCLE_STATES}
    for index, capability in enumerate(capabilities):
        label = f"capabilities[{index}]"
        entry = check_closed_object(capability, CAPABILITY_KEYS, label)
        capability_id = entry["capabilityId"]
        if not isinstance(capability_id, str) or not CAPABILITY_ID.fullmatch(capability_id):
            raise Rejection(f"{label}.capabilityId {capability_id!r} is not a namespaced identifier")
        if capability_id in seen:
            # Aggregate totals are not capabilities; duplicates collapse rows into one.
            raise Rejection(f"{label}.capabilityId {capability_id!r} is duplicated")
        seen.add(capability_id)

        state = entry["lifecycleState"]
        if state not in LIFECYCLE_STATES:
            raise Rejection(f"{label}.lifecycleState {state!r} is not a known lifecycle state")
        states[state] += 1

        if entry["ownerRepository"] != provider["repository"]:
            raise Rejection(
                f"{label}.ownerRepository {entry['ownerRepository']!r} does not match the manifest provider"
            )
        if entry["aggregateOnly"] is not False:
            raise Rejection(f"{label}.aggregateOnly must be false; aggregate rows are not capabilities")
        if entry["custody"] is not False:
            raise Rejection(f"{label}.custody must be false; the platform never holds funds or keys")
        if not isinstance(entry["bitcoinRooted"], bool):
            raise Rejection(f"{label}.bitcoinRooted must be a boolean")
        if document["scope"] == "bitcoin-l1" and entry["bitcoinRooted"] is not True:
            raise Rejection(f"{label} is not bitcoin-rooted but the manifest scope is bitcoin-l1")

        classes = entry["operationClasses"]
        if not isinstance(classes, list) or not classes:
            raise Rejection(f"{label}.operationClasses must be a non-empty list")
        unknown_classes = set(classes) - OPERATION_CLASSES
        if unknown_classes:
            raise Rejection(f"{label}.operationClasses has unsupported values {sorted(unknown_classes)}")

        evidence = check_closed_object(entry["evidence"], EVIDENCE_KEYS, f"{label}.evidence")
        for dimension in EVIDENCE_DIMENSIONS:
            if evidence[dimension] not in EVIDENCE_STATES:
                raise Rejection(f"{label}.evidence.{dimension} {evidence[dimension]!r} is not a known evidence state")
        if not isinstance(evidence["references"], list):
            raise Rejection(f"{label}.evidence.references must be a list")

        evidenced = {dimension for dimension in EVIDENCE_DIMENSIONS if evidence[dimension] == "evidenced"}

        age_bound = entry["maxEvidenceAgeSeconds"]
        if not isinstance(age_bound, int) or isinstance(age_bound, bool) or not 60 <= age_bound <= 7_776_000:
            raise Rejection(f"{label}.maxEvidenceAgeSeconds must be an integer in [60, 7776000]")
        evidence_at = parse_timestamp(entry["evidenceObservedAt"], f"{label}.evidenceObservedAt")
        if evidence_at > now + timedelta(minutes=5):
            raise Rejection(f"{label}.evidenceObservedAt is in the future")
        if now - evidence_at > timedelta(seconds=age_bound):
            raise Rejection(
                f"{label} evidence is stale: observed {evidence_at.isoformat()} exceeds "
                f"the {age_bound}s freshness bound"
            )

        if state == "production-supported":
            missing = sorted(set(EVIDENCE_DIMENSIONS) - evidenced)
            if missing:
                raise Rejection(
                    f"{label} claims production-supported without evidence for {missing}"
                )
        if state in {"healthy", "production-supported"}:
            for dimension in ("implementation", "integration"):
                if dimension not in evidenced:
                    raise Rejection(f"{label} claims {state} without {dimension} evidence")
        if evidenced and not evidence["references"]:
            raise Rejection(f"{label} claims evidence without any reference")

    if observed_at > now + timedelta(minutes=5):
        raise Rejection("provider.observedAt is in the future")

    verify_signature(provider_id, signature, capabilities)

    computed = capability_digest(capabilities)
    if computed != binding["capabilityDigest"]:
        raise Rejection(
            "binding.capabilityDigest does not match the capability list "
            f"(declared {binding['capabilityDigest']}, computed {computed})"
        )

    return {"provider": provider_id, "capabilities": len(capabilities), "states": states}


def main(argv: list[str]) -> int:
    now = datetime.now(timezone.utc)
    paths: list[Path] = []
    taxonomy_path = TAXONOMY_LOCK
    index = 0
    while index < len(argv):
        argument = argv[index]
        if argument in {"--now", "--taxonomy"}:
            index += 1
            if index >= len(argv):
                print(f"provider-capabilities: {argument} requires a value", file=sys.stderr)
                return 2
            if argument == "--now":
                now = parse_timestamp(argv[index], "--now")
            else:
                taxonomy_path = Path(argv[index])
        elif argument.startswith("--now="):
            now = parse_timestamp(argument.split("=", 1)[1], "--now")
        elif argument.startswith("--taxonomy="):
            taxonomy_path = Path(argument.split("=", 1)[1])
        else:
            paths.append(Path(argument))
        index += 1

    try:
        schema = json.loads(SCHEMA.read_text())
        taxonomy = json.loads(taxonomy_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"provider-capabilities: cannot read contract: {exc}", file=sys.stderr)
        return 1
    if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
        print("provider-capabilities: schema must use JSON Schema 2020-12", file=sys.stderr)
        return 1

    manifests = paths or DEFAULT_MANIFESTS
    failures = 0
    total = 0
    for path in manifests:
        try:
            document = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            print(f"provider-capabilities: {path.name}: unreadable manifest: {exc}", file=sys.stderr)
            failures += 1
            continue
        try:
            summary = validate_manifest(document, taxonomy, now)
        except Rejection as rejection:
            print(f"provider-capabilities: {path.name}: REJECTED — {rejection}", file=sys.stderr)
            failures += 1
            continue
        total += summary["capabilities"]
        claimed = {state: count for state, count in summary["states"].items() if count}
        print(
            f"provider-capabilities: {path.name}: accepted "
            f"({summary['provider']}, {summary['capabilities']} capabilities, "
            f"states {json.dumps(claimed, sort_keys=True)})"
        )

    if failures:
        print(f"provider-capabilities: {failures} manifest(s) rejected", file=sys.stderr)
        return 1

    print(f"provider-capabilities: PASS ({len(manifests)} manifest(s), {total} capability claims)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
