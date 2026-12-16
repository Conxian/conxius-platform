#!/usr/bin/env python3
"""Verify the live branch rulesets against the declared protection contract.

The contract is `platform/branch-protection/rulesets.json`. The invariant that
matters is the one PR #1880 broke: a ruleset that carries `required_status_checks`
must not carry a bypass actor. When both live in one ruleset, an
`OrganizationAdmin` bypass turns every required check into an advisory one, and a
`gh pr merge --admin` call merges red.

Reads rulesets through the GitHub API. Ruleset reads need repository
administration access, so pass a token that has it:

    GH_TOKEN=<token> python3 scripts/verify_branch_protection.py

Exit codes: 0 contract satisfied, 1 violation or unverifiable, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "platform" / "branch-protection" / "rulesets.json"

REQUIRED_STATUS_CHECKS = "required_status_checks"
PULL_REQUEST = "pull_request"


def _api(url: str, token: str) -> Any:
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_rulesets(repository: str, token: str) -> list[dict[str, Any]]:
    base = f"https://api.github.com/repos/{repository}/rulesets"
    listing = _api(base, token)
    detailed: list[dict[str, Any]] = []
    for entry in listing:
        detailed.append(_api(f"{base}/{entry['id']}", token))
    return detailed


def _rule_types(ruleset: dict[str, Any]) -> set[str]:
    return {rule.get("type") for rule in ruleset.get("rules") or []}


def _status_contexts(ruleset: dict[str, Any]) -> list[str]:
    contexts: list[str] = []
    for rule in ruleset.get("rules") or []:
        if rule.get("type") != REQUIRED_STATUS_CHECKS:
            continue
        for check in (rule.get("parameters") or {}).get("required_status_checks") or []:
            context = check.get("context")
            if context:
                contexts.append(context)
    return contexts


def _targets(ruleset: dict[str, Any]) -> set[str]:
    include = ((ruleset.get("conditions") or {}).get("ref_name") or {}).get("include") or []
    return set(include)


def _bypass_actors(ruleset: dict[str, Any]) -> list[dict[str, Any]]:
    return list(ruleset.get("bypass_actors") or [])


def evaluate(
    rulesets: list[dict[str, Any]], manifest: dict[str, Any], branch: str = "refs/heads/main"
) -> tuple[list[str], list[str]]:
    """Return (violations, notes) for the live rulesets."""
    violations: list[str] = []
    notes: list[str] = []
    mandatory = list(manifest.get("mandatoryStatusChecks") or [])

    covering = [
        ruleset
        for ruleset in rulesets
        if ruleset.get("enforcement") == "active" and branch in _targets(ruleset)
    ]
    if not covering:
        return [f"No active ruleset covers {branch}."], notes

    # The invariant. A bypassed ruleset must never carry required status checks.
    for ruleset in covering:
        if _status_contexts(ruleset) and _bypass_actors(ruleset):
            actors = ", ".join(
                f"{actor.get('actor_type')}:{actor.get('bypass_mode')}"
                for actor in _bypass_actors(ruleset)
            )
            violations.append(
                f"Ruleset '{ruleset.get('name')}' carries required status checks AND a bypass "
                f"actor ({actors}). A bypass skips the checks, so a merge can land red. "
                "Move the required status checks into a ruleset with no bypass actor."
            )

    # Every mandatory context must be required by a bypass-free ruleset.
    enforceable: set[str] = set()
    for ruleset in covering:
        if not _bypass_actors(ruleset):
            enforceable.update(_status_contexts(ruleset))
    missing = [context for context in mandatory if context not in enforceable]
    if missing:
        violations.append(
            "These required checks are not enforced by any bypass-free ruleset covering "
            f"{branch}: {', '.join(missing)}."
        )

    review_rules = [
        ruleset
        for ruleset in covering
        if PULL_REQUEST in _rule_types(ruleset)
    ]
    if not review_rules:
        violations.append(f"No active ruleset requires a pull request on {branch}.")
    else:
        notes.append(
            "review rule present on: "
            + ", ".join(str(ruleset.get("name")) for ruleset in review_rules)
        )

    enforced_by = [
        str(ruleset.get("name"))
        for ruleset in covering
        if _status_contexts(ruleset) and not _bypass_actors(ruleset)
    ]
    notes.append("required checks enforced without bypass by: " + (", ".join(enforced_by) or "none"))
    covered = [context for context in mandatory if context in enforceable]
    notes.append(f"{len(covered)} of {len(mandatory)} mandatory contexts enforced")
    return violations, notes


def explain_http_error(error: urllib.error.HTTPError, repository: str) -> str:
    """Return an actionable message for a failed ruleset read.

    The realistic failure is a token that can merge but cannot read rulesets: a
    fine-grained PAT scoped to `contents` and `pull_requests` returns 403 here.
    Say which permission is missing rather than reporting a bare status code.
    """
    if error.code == 401:
        return (
            f"Cannot read rulesets for {repository}: the token was rejected "
            "(HTTP 401). It is expired, revoked, or not a valid GitHub token. "
            "An unreadable ruleset is unverified, not compliant."
        )
    if error.code == 403:
        return (
            f"Cannot read rulesets for {repository}: the token is authenticated but "
            "lacks permission (HTTP 403). Reading rulesets requires repository "
            "Administration read access — a classic PAT with the `repo` scope, or a "
            "fine-grained PAT with `Administration: read` on this repository. A token "
            "scoped only to `contents` and `pull_requests` can merge but cannot verify "
            "the rules it merges against. An unreadable ruleset is unverified, not "
            "compliant."
        )
    if error.code == 404:
        return (
            f"Cannot read rulesets for {repository}: HTTP 404. The repository is "
            "missing or the token cannot see it."
        )
    return (
        f"Cannot read rulesets for {repository}: HTTP {error.code} {error.reason}. "
        "An unreadable ruleset is unverified, not compliant."
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--branch", default="refs/heads/main")
    parser.add_argument("--rulesets-json", type=Path, help="Offline ruleset dump to check.")
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    repository = manifest["repository"]

    if args.rulesets_json:
        rulesets = json.loads(args.rulesets_json.read_text(encoding="utf-8"))
    else:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            print("GH_TOKEN or GITHUB_TOKEN is required to read rulesets.", file=sys.stderr)
            return 2
        try:
            rulesets = fetch_rulesets(repository, token)
        except urllib.error.HTTPError as error:
            print(explain_http_error(error, repository), file=sys.stderr)
            return 1
        except urllib.error.URLError as error:
            print(f"GitHub API unreachable: {error.reason}", file=sys.stderr)
            return 1

    violations, notes = evaluate(rulesets, manifest, args.branch)
    for note in notes:
        print(f"note: {note}")
    if violations:
        for violation in violations:
            print(f"VIOLATION: {violation}", file=sys.stderr)
        return 1
    print("Branch protection contract satisfied.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
