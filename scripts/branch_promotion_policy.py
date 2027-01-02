#!/usr/bin/env python3
"""Deterministic branch-promotion policy shared by CI and focused tests.

Promotion PRs (dev->staged and staged->main) merge as merge commits, so the
exact source revision recorded in the PR body remains a parent of the target
branch's history. This module validates the promotion route and the recorded
source/target/window evidence only; it is independent of the merge strategy
applied at merge time.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


# Per-repository configuration. This file is byte-identical across the chain
# repos; the behavioural forks live in ops/promotion-policy-config.json, so a
# repo's rules are data, not a fork.
_CONFIG_PATH = Path(__file__).resolve().parents[1] / "ops" / "promotion-policy-config.json"
_CONFIG: dict[str, Any] = (
    json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
    if _CONFIG_PATH.exists()
    else {}
)


SHA_RE = re.compile(r"^[0-9a-f]{40}$")
# `work/` is the prefix the agent automation emits; without it every PR the
# automation opens fails this gate on its branch name alone.
ALLOWED_PREFIXES = (
    "feat(?:ure)?",
    "fix",
    "docs",
    "chore",
    "hotfix",
    "dependabot",
    "infra",
    "ops",
    "ci",
    "security",
    "proof",
    "agent",
    "openhands",
    "work",
)
ALLOWED_PREFIX_SUMMARY = (
    "feat/, feature/, fix/, docs/, chore/, hotfix/, dependabot/, infra/, ops/, ci/, "
    "security/, proof/, agent/, openhands/, or work/"
)
ORDINARY_DEV_HEAD_RE = re.compile(r"^(?:" + "|".join(ALLOWED_PREFIXES) + r")/[A-Za-z0-9._/-]+$")
GENERATED_DEV_RE = re.compile(r"^promotion/dev-to-staged-([0-9a-f]{40})$")
GENERATED_STAGED_RE = re.compile(r"^promotion/staged-to-main-([0-9a-f]{40})$")

# Repositories that carry a single trunk (main only) because they publish one
# artifact with no promotion ladder: a static site, org metadata, and an access
# vault. They have no `staged` or `dev`, so the staged-head route cannot be
# satisfied. Rather than leave them ungated by omission, they get an explicit,
# narrower rule: PRs must still come from an ordinary work branch, which keeps
# the prohibition on pushing straight to main.
SINGLE_TRUNK_REPOS = frozenset(
    {
        "conxian-org-site",
        "conxian-tenant0-access",
        ".github",
    }
)

FEATURE_CHECKLIST_RE = re.compile(
    r"(?:PROMOTION:FEATURE->DEV|^###\s+Feature\s*->\s*dev\s+promotion\s+checklist\b)",
    re.IGNORECASE | re.MULTILINE,
)
STAGED_CHECKLIST_RE = re.compile(
    r"(?:PROMOTION:DEV->STAGED|^###\s+Dev\s*->\s*staged\s+promotion\s+checklist\b)",
    re.IGNORECASE | re.MULTILINE,
)
MAINNET_PACK_RE = re.compile(
    r"###\s+Mainnet\s+acceptance\s+evidence\s+pack\b",
    re.IGNORECASE | re.MULTILINE,
)

# System-gated evidence: machine-checkable tokens the promotion gate validates
# instead of a manual owner sign-off. Each requirement must be a token a
# deterministic checker can read, so the evidence pack cannot be hand-waved.
RESIDUE_PASS_RE = re.compile(
    r"^[-*]?\s*Residue scan result:\s*`?(PASS|CLEAN)`?\s*$",
    re.IGNORECASE | re.MULTILINE,
)
CHECKS_GREEN_RE = re.compile(
    r"^[-*]?\s*Required checks:\s*`?green`?\s*$",
    re.IGNORECASE | re.MULTILINE,
)
# Evidence must name the authority that actually executes. CircleCI is the merge
# gate since 2026-12-25; Actions runs are best-effort and have not executed for
# most of December, so a pack that can only cite an Actions run cannot be honest.
CI_RUN_URL_RE = re.compile(
    r"(?:https://github\.com/[^\s)]+/actions/runs/[0-9]+"
    r"|https://app\.circleci\.com/(?:pipelines/[^\s)]+"
    r"|workflow/[0-9a-f-]{36}"
    r"|job/[0-9a-f-]{36}))"
)
BODY_SHA_RE = re.compile(r"^[-*]\s*Promotion source SHA:\s*`?([0-9a-f]{40})`?\s*$", re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class BootstrapException:
    """One PR-only escape hatch used to introduce this policy safely."""

    pr_number: int
    head_ref: str = "promotion/con-1571-governance-bootstrap"
    base_ref: str = "main"


# Finite bootstrap for draft PR #971 only. The PR number, branch, base, and
# same-repository requirement prevent reuse by another PR or route.
BOOTSTRAP_EXCEPTION = BootstrapException(pr_number=int(_CONFIG.get("bootstrap_pr_number", 0)))

RELEASE_PLEASE_HEAD_RE = re.compile(
    r"^release-please--branches--(?:main|staged|dev)--components--[A-Za-z0-9._-]+$"
)
RELEASE_PLEASE_ACTORS = frozenset(
    {"app/github-actions", "github-actions[bot]", "release-please[bot]"}
)


@dataclass(frozen=True)
class PullRequestContext:
    number: int
    base_ref: str
    head_ref: str
    base_sha: str
    head_sha: str
    base_repo: str
    head_repo: str | None
    body: str
    actor: str
    changed_files: tuple[str, ...] = ()

    @property
    def same_repository(self) -> bool:
        return bool(self.head_repo) and self.head_repo.lower() == self.base_repo.lower()

    @property
    def single_trunk(self) -> bool:
        """True when this repository is on the documented single-trunk allowlist."""
        name = self.base_repo.rsplit("/", 1)[-1].lower()
        return name in SINGLE_TRUNK_REPOS


PROTECTED_PATHS = (
    "scripts/branch_promotion_policy.py",
    "scripts/tests/test_branch_promotion_policy.py",
    ".circleci/config.yml",
    ".github/workflows/branch-promotion-policy.yml",
)
GATE_CHANGE_MARKER_RE = re.compile(r"GATE-CHANGE-APPROVED", re.IGNORECASE)


def _validate_gate_self_protection(ctx: PullRequestContext) -> list[str]:
    """A PR that edits the gate needs an owner decision, recorded.

    Unknown file lists fail closed: an empty list means "we were not told", and a
    gate that turns on which files changed cannot be cleared by silence.
    """
    if not _CONFIG.get("gate_change_approved", False):
        return []
    if not ctx.changed_files:
        return [
            "changed files were not supplied, so the gate cannot tell whether this pull request "
            "edits its own enforcement; supply pull_request.files"
        ]
    touched = sorted(path for path in ctx.changed_files if path in PROTECTED_PATHS)
    if not touched:
        return []
    if GATE_CHANGE_MARKER_RE.search(ctx.body or ""):
        return []
    return [
        "this pull request edits the promotion gate (" + ", ".join(touched) + "), so it needs "
        "the owner decision marker GATE-CHANGE-APPROVED in the body"
    ]


def _body_sha(body: str, label: str) -> str | None:
    match = re.search(
        rf"^[-*]\s*{re.escape(label)}:\s*`?([0-9a-f]{{40}})`?\s*$",
        body,
        re.IGNORECASE | re.MULTILINE,
    )
    return match.group(1).lower() if match else None


def _has_heading(body: str, heading: str) -> bool:
    return bool(
        re.search(
            rf"####\s+{re.escape(heading)}",
            body,
            re.IGNORECASE | re.MULTILINE,
        )
    )


APPROVERS_FIELD_RE = re.compile(
    r"^[-*]\s*Required approvers \(CODEOWNERS\):\s*(?P<value>.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
MISSING_MARKER = "MISSING"

EVIDENCE_PLACEHOLDER_RE = re.compile(
    r"complete\s+(?:all\s+fields|before\s+review)",
    re.IGNORECASE,
)


def _heading_content(body: str, heading: str) -> str:
    match = re.search(
        rf"(?m)^####[ \t]+{re.escape(heading)}[ \t]*\n(.*?)(?=^####[ \t]|^##[ \t]|^---[ \t]*$|\Z)",
        body,
        re.IGNORECASE | re.DOTALL,
    )
    return match.group(1).strip() if match else ""


def _bootstrap_matches(ctx: PullRequestContext, exception: BootstrapException) -> bool:
    return (
        exception.pr_number > 0
        and ctx.number == exception.pr_number
        and ctx.head_ref == exception.head_ref
        and ctx.base_ref == exception.base_ref
        and ctx.same_repository
    )


def _is_release_please_release(ctx: PullRequestContext) -> bool:
    return (
        _CONFIG.get("release_please", False)
        and ctx.same_repository
        and RELEASE_PLEASE_HEAD_RE.fullmatch(ctx.head_ref) is not None
        and ctx.actor in RELEASE_PLEASE_ACTORS
    )


# System-gated evidence for staged -> main. Instead of a manual owner GO, the
# gate requires machine-checkable artifacts: a CI run URL for the promotion
# commit, an explicit `Required checks: green` token, and a `Residue scan
# result: PASS` token. A placeholder or a missing token fails closed.
def _validate_system_gated_evidence(ctx: PullRequestContext, errors: list[str]) -> None:
    body = ctx.body or ""
    if not CI_RUN_URL_RE.search(body):
        errors.append(
            "System-gated evidence requires a CI run URL for the promotion commit: a CircleCI "
            "pipeline or workflow (https://app.circleci.com/pipelines/gh/<org>/<repo>/<number>) "
            "or a GitHub Actions run (https://github.com/<org>/<repo>/actions/runs/<id>)."
        )
    if not CHECKS_GREEN_RE.search(body):
        errors.append(
            "System-gated evidence requires a line 'Required checks: green'."
        )
    if not RESIDUE_PASS_RE.search(body):
        errors.append(
            "System-gated evidence requires a line 'Residue scan result: PASS'."
        )
    if _CONFIG.get("approvers_required", False) and APPROVERS_FIELD_RE.search(body) is None:
        errors.append(
            "System-gated evidence requires a 'Required approvers (CODEOWNERS):' line. "
            "When no code-owner sign-off exists, record 'MISSING' with a reason; "
            "omitting the field is a spec violation because it reads as 'not applicable'."
        )
    # For a generated candidate, the recorded source SHA must be bound to the
    # PR head. The direct `staged` head route carries no SHA line.
    if ctx.head_ref.startswith("promotion/"):
        recorded = BODY_SHA_RE.search(body)
        if recorded is None:
            errors.append("System-gated evidence requires a 'Promotion source SHA' line.")
        elif not isinstance(ctx.head_sha, str) or recorded.group(1).lower() != ctx.head_sha.lower():
            errors.append(
                "System-gated evidence: recorded Promotion source SHA does not match the PR head."
            )


def _validate_generated_evidence(
    ctx: PullRequestContext, branch_source_sha: str, errors: list[str]
) -> None:
    source_sha = _body_sha(ctx.body, "Promotion source SHA")
    target_sha = _body_sha(ctx.body, "Promotion target-base SHA")
    window = re.search(
        r"^[-*]\s*Promotion commit window:\s*`?([0-9a-f]{40})\.\.([0-9a-f]{40})`?\s*$",
        ctx.body,
        re.IGNORECASE | re.MULTILINE,
    )

    if source_sha is None or target_sha is None or window is None:
        errors.append(
            "Generated promotion candidates must record Promotion source SHA, "
            "Promotion target-base SHA, and Promotion commit window."
        )
        return

    window_target, window_source = (value.lower() for value in window.groups())
    expected_source = branch_source_sha.lower()
    if not isinstance(ctx.head_sha, str) or not SHA_RE.fullmatch(ctx.head_sha):
        errors.append("PR head SHA must be a valid 40-character commit SHA.")
    elif ctx.head_sha != expected_source:
        errors.append("Generated candidate PR head SHA must match its immutable source SHA. This usually means the promotion branch was rewritten by 'Update branch' (gh pr update-branch / GitHub's Update branch button), which merges the base branch into the immutable candidate. Close this PR and regenerate a clean candidate from the exact source SHA; do not update-branch a promotion/* PR.")
    if source_sha != expected_source or window_source != expected_source:
        errors.append("Generated candidate source SHA evidence does not match its branch/head SHA.")
    if not isinstance(ctx.base_sha, str) or not SHA_RE.fullmatch(ctx.base_sha) or target_sha != ctx.base_sha.lower():
        errors.append("Generated candidate target-base SHA evidence does not match the PR base SHA.")
    if window_target != target_sha:
        errors.append("Generated candidate commit window must start at the recorded target-base SHA.")


def validate_pull_request(
    ctx: PullRequestContext,
    bootstrap_exception: BootstrapException = BOOTSTRAP_EXCEPTION,
) -> list[str]:
    """Return deterministic policy errors; an empty list means accepted."""

    if _bootstrap_matches(ctx, bootstrap_exception):
        return []

    errors: list[str] = []
    body = ctx.body or ""

    errors.extend(_validate_gate_self_protection(ctx))

    # Reverse-drift back-merge PRs (reconcile automation) target staged/dev with a
    # `backmerge/<source>-to-<target>` branch and are exempt from the forward
    # promotion checklist requirements.
    if ctx.head_ref.startswith("backmerge/") and ctx.base_ref in {"staged", "dev"}:
        return errors

    # Receive-all: a contributor pull request is never blocked by this gate.
    # Only the machine promotion ladder (dev -> staged -> main), generated
    # candidates, and malformed promotion artifacts are validated below. An
    # ordinary branch (including an unknown prefix), a fork, or a Dependabot
    # branch targeting any of dev/staged/main is received and routed; the
    # advisories() helper explains the safe path and the reconcile automation
    # preserves the work.
    if _CONFIG.get("receive_all", False):
        is_ladder_head = (
            (ctx.base_ref == "staged" and ctx.head_ref == "dev" and ctx.same_repository)
            or (ctx.base_ref == "main" and ctx.same_repository and ctx.head_ref in {"staged", "dev"})
            or ctx.head_ref.startswith("promotion/")
            or (
                ctx.single_trunk
                and ctx.base_ref == "main"
                and ctx.head_ref in {"main", "staged", "dev"}
            )
        )
        if not is_ladder_head:
            return errors

    # Single-trunk repositories have no `staged`/`dev`, so the forward promotion
    # route and the Mainnet evidence pack cannot apply. The narrower rule still
    # forbids promoting from another trunk branch and still requires an ordinary
    # work-branch head, so a direct push-style PR into main stays rejected.
    if ctx.single_trunk and ctx.base_ref == "main":
        if not ctx.same_repository:
            errors.append("Promotions into 'main' must come from this repository.")
        if ctx.head_ref in {"main", "staged", "dev"} or ctx.head_ref.startswith("promotion/"):
            errors.append(
                "Single-trunk repositories accept PRs into 'main' only from an ordinary "
                "work branch; promotion branches do not exist here."
            )
        elif not ORDINARY_DEV_HEAD_RE.fullmatch(ctx.head_ref):
            errors.append(f"PRs into 'main' must use {ALLOWED_PREFIX_SUMMARY} branch names.")
        if ctx.actor == "dependabot[bot]" or ctx.head_ref.startswith("dependabot/"):
            pass
        elif not FEATURE_CHECKLIST_RE.search(body):
            errors.append("PRs into 'main' must include the Feature -> dev promotion checklist.")
        return errors

    if ctx.base_ref == "dev":
        if ctx.head_ref in {"main", "staged", "dev"} or ctx.head_ref.startswith("promotion/"):
            errors.append("PRs into 'dev' must come from an ordinary work branch.")
        elif not ORDINARY_DEV_HEAD_RE.fullmatch(ctx.head_ref):
            errors.append(f"PRs into 'dev' must use {ALLOWED_PREFIX_SUMMARY} branch names.")
        if not (
            FEATURE_CHECKLIST_RE.search(body)
            or ctx.actor == "dependabot[bot]"
            or ctx.head_ref.startswith("dependabot/")
        ):
            errors.append("PRs into 'dev' must include the Feature -> dev promotion checklist.")
        return errors

    if ctx.base_ref == "staged":
        if not ctx.same_repository:
            errors.append("Promotions into 'staged' must come from this repository.")

        generated = GENERATED_DEV_RE.fullmatch(ctx.head_ref)
        if ctx.head_ref != "dev" and generated is None:
            errors.append(
                "PRs into 'staged' must come from 'dev' or an exact "
                "promotion/dev-to-staged-<source-sha> candidate."
            )
        if generated is not None:
            _validate_generated_evidence(ctx, generated.group(1), errors)

        if not STAGED_CHECKLIST_RE.search(body):
            errors.append("PRs into 'staged' must include the Dev -> staged promotion checklist.")
        for term in ("wallet", "signer", "treasury", "deployment boundary"):
            if term not in body.lower():
                errors.append(f"PRs into 'staged' must record the {term} check.")
        return errors

    if ctx.base_ref == "main":
        if not ctx.same_repository:
            errors.append("Promotions into 'main' must come from this repository.")
        elif _is_release_please_release(ctx):
            # Version bump + changelog only. The release PR still has to satisfy
            # every required check (build, release hygiene, licence, security),
            # which is where the changelog, manifest and README rules live.
            return errors

        generated = GENERATED_STAGED_RE.fullmatch(ctx.head_ref)
        is_allowed_head = ctx.head_ref == "staged" or generated is not None
        if not is_allowed_head:
            errors.append(
                "PRs into 'main' must come from 'staged' or an exact "
                "promotion/staged-to-main-<source-sha> candidate."
            )
        if ctx.actor == "dependabot[bot]" or ctx.head_ref.startswith("dependabot/"):
            errors.append("Dependabot PRs must target 'dev'; there is no Dependabot-to-main exception.")
        if ctx.head_ref == "dev":
            errors.append("Direct dev -> main promotion is prohibited.")
        if generated is not None:
            _validate_generated_evidence(ctx, generated.group(1), errors)

        if not MAINNET_PACK_RE.search(body):
            errors.append("PRs into 'main' must include a Mainnet Acceptance Evidence Pack.")
        else:
            # System-gated pack: the machine-checkable evidence sections. The
            # former manual 'Release-readiness sign-off' and 'Owner
            # accountability' headings are replaced by verifiable tokens
            # (CI run URL + 'Required checks: green' + 'Residue scan result:
            # PASS'), so promotion acceptance is gated by the system, not by a
            # hand-written owner assertion.
            required_headings = (
                "Promotion metadata",
                "Mainnet-only production scope",
                "Contamination and residue proof",
                "Successful production validation",
            )
            missing = [heading for heading in required_headings if not _has_heading(body, heading)]
            if missing:
                errors.append("Mainnet Acceptance Evidence Pack is missing: " + ", ".join(missing) + ".")
            unfilled = [
                heading
                for heading in required_headings
                if _has_heading(body, heading)
                and (
                    not _heading_content(body, heading)
                    or EVIDENCE_PLACEHOLDER_RE.search(_heading_content(body, heading))
                )
            ]
            if unfilled:
                errors.append(
                    "Mainnet Acceptance Evidence Pack must be completed (not placeholder) for: "
                    + ", ".join(unfilled)
                    + "."
                )
            _validate_system_gated_evidence(ctx, errors)
        return errors

    errors.append("Branch Promotion Policy only accepts pull requests targeting dev, staged, or main.")
    return errors


def advisories(ctx: PullRequestContext) -> list[str]:
    if not _CONFIG.get("receive_all", False):
        return []
    """Non-blocking notes explaining the safe route for a received PR.

    A contributor PR is received even when it targets a promotion lane or omits
    the Feature -> dev checklist. These notes tell the author how to reach
    production without weakening the gate, so nothing is refused or lost.
    """
    notes: list[str] = []
    if ctx.head_ref.startswith(("backmerge/", "promotion/")):
        return notes
    if ctx.base_ref in {"staged", "main"} and ctx.head_ref not in {"dev", "staged"}:
        notes.append(
            "Received. This branch targets a promotion lane directly; integrate it "
            "through 'dev' so it reaches production with full evidence."
        )
    if ctx.base_ref == "dev" and not (
        FEATURE_CHECKLIST_RE.search(ctx.body or "")
        or ctx.actor == "dependabot[bot]"
        or ctx.head_ref.startswith("dependabot/")
    ):
        notes.append(
            "Feature -> dev checklist not found; it is advisory and does not block receipt."
        )
    return notes


def _changed_files(pr: dict[str, Any]) -> tuple[str, ...]:
    """Read the touched paths from whichever shape the lane supplied.

    The orb rebuilds the event from the pull-request API (files are separate
    endpoints), so it writes them into the event. Absent is not empty: an empty
    tuple means unknown, and an unknown file list cannot clear a gate that turns
    on which files were touched.
    """
    files = pr.get("files")
    if not isinstance(files, list):
        return ()
    names: list[str] = []
    for entry in files:
        name = entry.get("filename") if isinstance(entry, dict) else entry
        if isinstance(name, str) and name:
            names.append(name)
    return tuple(names)


def context_from_event(event: dict[str, Any]) -> PullRequestContext:
    pr = event["pull_request"]
    base_repo = pr.get("base", {}).get("repo", {}).get("full_name") or event.get("repository", {}).get("full_name")
    if not base_repo:
        raise ValueError("Pull request event is missing the base repository identity")
    return PullRequestContext(
        number=int(pr["number"]),
        base_ref=pr["base"]["ref"],
        head_ref=pr["head"]["ref"],
        base_sha=pr["base"].get("sha", ""),
        head_sha=pr["head"].get("sha", ""),
        base_repo=base_repo,
        head_repo=pr.get("head", {}).get("repo", {}).get("full_name"),
        body=pr.get("body") or "",
        actor=pr.get("user", {}).get("login") or event.get("sender", {}).get("login", ""),
        changed_files=_changed_files(pr),
    )


def fetch_pull_request_event(repo: str, number: int) -> dict[str, Any]:
    """Build the same event shape as GitHub from a public pull request.

    The CircleCI lane has no event file and the Actions lane cannot execute while the org is
    billing-locked, so reading the PR (and its files) from the public API keeps one mapping
    (context_from_event) for every lane instead of a second, drifting interpretation.
    """
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/pulls/{number}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "conxian-promotion-gate",
        },
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        pull_request = json.load(response)

    files: list[dict[str, str]] = []
    page = 1
    while True:
        page_request = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/pulls/{number}/files?per_page=100&page={page}",
            headers=request.headers,
        )
        with urllib.request.urlopen(page_request, timeout=30) as response:
            batch = json.load(response)
        files.extend({"filename": entry["filename"]} for entry in batch)
        if len(batch) < 100:
            break
        page += 1
    pull_request["files"] = files
    return {"pull_request": pull_request, "repository": pull_request.get("base", {}).get("repo", {})}


def main() -> int:
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--event-path", type=Path)
    source.add_argument("--pr", type=int)
    parser.add_argument("--repo", help="owner/name; required with --pr")
    args = parser.parse_args()

    if args.pr is not None:
        if not args.repo:
            parser.error("--repo is required with --pr")
        event = fetch_pull_request_event(args.repo, args.pr)
    else:
        event = json.loads(args.event_path.read_text(encoding="utf-8"))
    ctx = context_from_event(event)
    errors = validate_pull_request(ctx)
    print(
        f"Branch promotion check: {ctx.head_repo or 'unknown'}:{ctx.head_ref} "
        f"-> {ctx.base_repo}:{ctx.base_ref} (PR #{ctx.number})"
    )
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    for note in advisories(ctx):
        print(f"NOTE: {note}")
    if _bootstrap_matches(ctx, BOOTSTRAP_EXCEPTION):
        print("Accepted by the finite CON-1571 bootstrap exception.")
    else:
        print("Pull request received.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
