#!/usr/bin/env python3
"""Reject archived repositories from active platform configuration.

The previous version only inspected `services[].ownerRepository` and
`services[].dependencies`, so an archived repository could still be listed as an
active organization surface without failing CI. This version also reconciles the
`organizationRepositories` block against the recorded reference states.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "platform/services.catalog.json"
REFERENCES = ROOT / "platform/repository-references.json"

REPOSITORY = re.compile(r"^Conxian/[A-Za-z0-9._-]{1,100}$")
ORGANIZATION_STATES = {"active", "archived", "deprecated"}


def main() -> int:
    catalog = json.loads(CATALOG.read_text())
    references = json.loads(REFERENCES.read_text())["repositories"]
    archived = {name for name, item in references.items() if item.get("state") == "archived"}
    errors: list[str] = []

    for service in catalog.get("services", []):
        owner = service.get("ownerRepository")
        if owner in archived:
            errors.append(f"service {service.get('id')} is owned by archived repository {owner}")
        for dependency in service.get("dependencies", []):
            if dependency in archived:
                errors.append(f"service {service.get('id')} depends on archived repository {dependency}")

    organizations = catalog.get("organizationRepositories")
    if not isinstance(organizations, list) or not organizations:
        errors.append("organizationRepositories must be a non-empty list")
    else:
        seen: set[str] = set()
        for entry in organizations:
            name = entry.get("repository")
            state = entry.get("state")
            if not isinstance(name, str) or not REPOSITORY.fullmatch(name):
                errors.append(f"invalid organization repository identifier {name!r}")
                continue
            if name in seen:
                errors.append(f"duplicate organization repository {name}")
            seen.add(name)
            if state not in ORGANIZATION_STATES:
                errors.append(f"{name} has invalid organization state {state!r}")
            if not str(entry.get("role", "")).strip():
                errors.append(f"{name} must declare a role")
            if name in archived and state != "archived":
                errors.append(f"{name} is archived in repository-references.json but listed as {state!r}")
            if state == "archived" and name not in archived:
                errors.append(f"{name} is listed as archived but repository-references.json does not record it")

        for service in catalog.get("services", []):
            owner = service.get("ownerRepository")
            if owner not in seen:
                errors.append(f"service {service.get('id')} owner {owner} is absent from organizationRepositories")

        for name in archived:
            if name not in seen:
                errors.append(f"archived repository {name} is absent from organizationRepositories")

    if errors:
        for error in errors:
            print(f"repository-references: {error}", file=sys.stderr)
        return 1
    print(
        "repository-references: PASS "
        f"({len(organizations)} organization repositories, {len(archived)} archived, no active dependency)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
