#!/usr/bin/env python3
"""Validate the PaaS service catalog against the local workspace."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "platform/services.catalog.json"
CAPABILITY_REGISTRY = ROOT / "schemas/capabilities.json"
ALLOWED_STATES = {"active", "source-consumed", "quarantined", "deprecated", "archived"}
REQUIRED = {"id", "path", "state", "ownerRepository", "runtime", "entrypoint", "contracts", "dependencies", "deployment", "removalCriteria", "capabilityRelationships"}
REQUIRED_RELATIONSHIP = {"capabilities", "upgradeGates", "rollbackGates"}
OWNER_NAMESPACE = {"platform": "platform", "orbit": "orbit", "market": "market", "governance": "governance"}


def registry_capability_ids() -> set[str]:
    """Capability ids as the UI namespaces them: `<owner-namespace>.<id>`."""
    try:
        registry = json.loads(CAPABILITY_REGISTRY.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read capability registry: {exc}")
    records = registry.get("capabilities")
    if not isinstance(records, list):
        fail("capability registry has no capabilities list")
    identifiers: set[str] = set()
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("id"), str):
            fail("capability registry has a record without an id")
        owner = record.get("owner")
        if owner not in OWNER_NAMESPACE:
            fail(f"capability {record['id']!r} has unknown owner {owner!r}")
        identifiers.add(f"{OWNER_NAMESPACE[owner]}.{record['id']}")
    return identifiers


def fail(message: str) -> None:
    print(f"service-catalog: {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> int:
    try:
        data = json.loads(CATALOG.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read catalog: {exc}")
    services = data.get("services")
    if not isinstance(services, list) or not services:
        fail("services must be a non-empty list")
    known_capabilities = registry_capability_ids()
    ids: set[str] = set()
    for service in services:
        if not isinstance(service, dict):
            fail("each service must be an object")
        missing = REQUIRED - service.keys()
        if missing:
            fail(f"{service.get('id', '<unknown>')} missing {sorted(missing)}")
        service_id = service["id"]
        if service_id in ids:
            fail(f"duplicate service id: {service_id}")
        ids.add(service_id)
        if service["state"] not in ALLOWED_STATES:
            fail(f"{service_id} has invalid lifecycle state {service['state']!r}")
        path = ROOT / service["path"]
        if not path.is_dir():
            fail(f"{service_id} path does not exist: {service['path']}")
        if "/" not in service["ownerRepository"].strip():
            fail(f"{service_id} has invalid owner repository identifier")
        if not service["contracts"]:
            fail(f"{service_id} must declare at least one contract")
        if not service["removalCriteria"].strip():
            fail(f"{service_id} must declare removal criteria")

        relationships = service["capabilityRelationships"]
        if not isinstance(relationships, dict):
            fail(f"{service_id} capabilityRelationships must be an object")
        missing = REQUIRED_RELATIONSHIP - relationships.keys()
        if missing:
            fail(f"{service_id} capabilityRelationships missing {sorted(missing)}")
        capabilities = relationships["capabilities"]
        if not isinstance(capabilities, list) or any(not isinstance(item, str) for item in capabilities):
            fail(f"{service_id} capabilityRelationships.capabilities must be a string array")
        for capability in capabilities:
            if capability not in known_capabilities:
                fail(
                    f"{service_id} references unknown capability {capability!r}. "
                    f"A relationship must resolve to a registry record, so a service cannot "
                    f"claim a capability the registry does not declare."
                )
        for gate_field in ("upgradeGates", "rollbackGates"):
            gates = relationships[gate_field]
            if not isinstance(gates, list) or not gates or any(not isinstance(item, str) or not item.strip() for item in gates):
                fail(f"{service_id} {gate_field} must be a non-empty string array")
    related = sum(len(service["capabilityRelationships"]["capabilities"]) for service in services)
    print(
        f"service-catalog: PASS ({len(services)} local services, "
        f"{related} capability relationships, "
        f"{len(data.get('externalRepositories', []))} external repositories)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
