#!/usr/bin/env python3
"""Reject non-active repositories from active platform configuration.

Two separate jobs, deliberately kept apart:

1. Offline consistency (always runs). Reconciles `platform/repository-references.json`
   against `platform/services.catalog.json` so an archived or deleted repository
   cannot be listed as an active organization surface.

2. Live reconciliation (`--live`). Asks GitHub what each mapped repository actually is
   and compares it to what we recorded, then asks the organization for its full
   repository list and flags anything the map never mentions. Without this flag the
   recorded states are only internally consistent - they are never checked against
   reality, so a repository can be deleted or un-archived while every gate still
   passes. That is exactly how `conxius-orbit` stayed "archived" after it was deleted,
   and how `conxian.github.io` stayed "archived" after it was un-archived. The
   completeness half exists because a map can only be as correct as its coverage: every
   entry can be right while a new repository is simply missing, which is how
   `dual-spiral-research-extension` went unlisted.

`--live` fails closed when no token is available: an unverified claim is not a
passing claim.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "platform/services.catalog.json"
REFERENCES = ROOT / "platform/repository-references.json"

REPOSITORY = re.compile(r"^Conxian/[A-Za-z0-9._-]{1,100}$")
ORGANIZATION_STATES = {"active", "archived", "deprecated", "deleted"}
# States that must never back a deployable service or an active dependency.
NON_ACTIVE_STATES = {"archived", "deleted"}
# Architectural layer each repository occupies. `historical` covers deleted or
# retirement-scoped repositories and `research` covers non-deployable audits, so
# neither can be mistaken for a layer that serves traffic.
LAYERS = {"sdk", "infra", "product", "governance", "research", "historical"}
API_ROOT = "https://api.github.com"


def _token() -> str | None:
    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def _fetch(name: str, token: str) -> tuple[str, dict]:
    """Return (observed_state, payload). observed_state is 'deleted' on 404."""
    request = urllib.request.Request(
        f"{API_ROOT}/repos/{name}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "conxius-platform-repository-references",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return "deleted", {}
        raise
    return ("archived" if payload.get("archived") else "active"), payload


def _reconcile_live(references: dict, errors: list[str]) -> None:
    token = _token()
    if token is None:
        errors.append(
            "live reconciliation requested but no GITHUB_TOKEN/GH_TOKEN is set; "
            "recorded repository states cannot be verified"
        )
        return

    for name, item in sorted(references.items()):
        recorded = item.get("state")
        try:
            observed, payload = _fetch(name, token)
        except Exception as error:  # noqa: BLE001 - surface any transport failure
            errors.append(f"live check failed for {name}: {error}")
            continue

        if observed == "deleted":
            if recorded != "deleted":
                errors.append(
                    f"{name} does not exist on GitHub (HTTP 404) but is recorded as {recorded!r}"
                )
            continue

        if recorded == "deleted":
            errors.append(f"{name} is recorded as deleted but GitHub reports it as {observed!r}")
            continue

        # `deprecated` is a policy label applied to a live repository, so it is
        # compatible with a live repo; archived/active must match exactly.
        if recorded in {"archived", "active"} and recorded != observed:
            errors.append(
                f"{name} is recorded as {recorded!r} but GitHub reports {observed!r} "
                f"(pushed {payload.get('pushed_at')}, pages={payload.get('has_pages')})"
            )

        if observed == "archived" and item.get("activeDependency"):
            errors.append(f"{name} is archived on GitHub but marked activeDependency")


def _reconcile_live_completeness(references: dict, errors: list[str]) -> None:
    """Flag organization repositories that the map never mentions.

    `_reconcile_live` can only judge the repositories the map already names, so a
    repository created after the last map revision stays invisible to every gate.
    That is how `dual-spiral-research-extension` existed for two days while the map
    still reported a complete organization.
    """
    token = _token()
    if token is None:
        return  # _reconcile_live already reports the missing token

    organizations = sorted({name.split("/", 1)[0] for name in references if "/" in name})
    for organization in organizations:
        request = urllib.request.Request(
            f"{API_ROOT}/orgs/{organization}/repos?per_page=100&type=all",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "conxius-platform-repository-references",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.load(response)
        except Exception as error:  # noqa: BLE001 - surface any transport failure
            errors.append(f"live completeness check failed for {organization}: {error}")
            continue

        for repository in payload:
            name = f"{organization}/{repository.get('name', '')}"
            if name not in references:
                errors.append(
                    f"{name} exists in organization {organization} but is absent from "
                    "repository-references.json; the map is incomplete"
                )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="also compare recorded states against the GitHub API (fails closed without a token)",
    )
    args = parser.parse_args(argv)

    catalog = json.loads(CATALOG.read_text())
    references = json.loads(REFERENCES.read_text())["repositories"]
    non_active = {
        name for name, item in references.items() if item.get("state") in NON_ACTIVE_STATES
    }
    errors: list[str] = []

    for service in catalog.get("services", []):
        owner = service.get("ownerRepository")
        if owner in non_active:
            errors.append(f"service {service.get('id')} is owned by non-active repository {owner}")
        for dependency in service.get("dependencies", []):
            if dependency in non_active:
                errors.append(
                    f"service {service.get('id')} depends on non-active repository {dependency}"
                )

    organizations = catalog.get("organizationRepositories")
    if not isinstance(organizations, list) or not organizations:
        errors.append("organizationRepositories must be a non-empty list")
        organizations = []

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
        if entry.get("layer") not in LAYERS:
            errors.append(
                f"{name} must declare a layer in {sorted(LAYERS)}, got {entry.get('layer')!r}"
            )

        recorded = references.get(name, {}).get("state")
        if recorded is None:
            errors.append(f"{name} has no entry in repository-references.json")
        elif state != recorded:
            errors.append(
                f"{name} is listed as {state!r} but repository-references.json records {recorded!r}"
            )

    for service in catalog.get("services", []):
        owner = service.get("ownerRepository")
        if owner not in seen:
            errors.append(f"service {service.get('id')} owner {owner} is absent from organizationRepositories")

    for name, item in references.items():
        if item.get("state") in NON_ACTIVE_STATES and name not in seen:
            errors.append(f"non-active repository {name} is absent from organizationRepositories")

    if args.live:
        _reconcile_live(references, errors)
        _reconcile_live_completeness(references, errors)
    else:
        print(
            "repository-references: note: recorded states not checked against GitHub; "
            "run with --live to verify",
            file=sys.stderr,
        )

    if errors:
        for error in errors:
            print(f"repository-references: {error}", file=sys.stderr)
        return 1

    verified = "live-verified" if args.live else "unverified"
    print(
        "repository-references: PASS "
        f"({len(organizations)} organization repositories, {len(non_active)} non-active, "
        f"states {verified}, no active dependency)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
