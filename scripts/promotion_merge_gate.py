#!/usr/bin/env python3
"""Decide whether a promotion pull request may be merged, from its check runs.

The Auto-Promotion workflow used to call `gh pr merge --admin` in a retry loop on
the assumption that an admin bypass could not skip required status checks. That
assumption was false: the `main` ruleset carried both the review rule and the
required-status-check rule together with an `OrganizationAdmin` bypass actor, so
one `--admin` call skipped both. PR #1880 merged to `main` at 04:05:54Z with
`Enforce branch promotion rules` already red and `All required checks complete`
still running.

This module makes the merge decision from the check-run rollup itself, so a merge
is attempted only when every check run has completed and none failed. States:

    ready   — every check run completed successfully and every mandatory
              context reported
    pending — a check is still running, or a mandatory context has not reported
    failed  — at least one check run concluded unsuccessfully

`cancelled` and `stale` are treated as failures, not as passes: a cancelled run
proves nothing about the commit. Only the newest run per name is judged, because
a PR-body edit re-runs a check and leaves the superseded run attached to the same
SHA.

The driver's own check run is excluded. It is `in_progress` for as long as the
driver waits, so judging it makes the gate wait on itself until it times out -
which is exactly what happened to promotion PRs #1886, #1891 and #1893 (the log
read `running: Create immutable promotion candidate` until the 25-minute limit).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Iterable

PASSING_CONCLUSIONS = frozenset({"success", "neutral", "skipped"})

READY = "ready"
PENDING = "pending"
FAILED = "failed"


def newest_per_name(check_runs: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    newest: dict[str, dict[str, Any]] = {}
    for run in check_runs:
        name = run.get("name") or ""
        current = newest.get(name)
        if current is None or run.get("id", 0) > current.get("id", 0):
            newest[name] = run
    return list(newest.values())


def belongs_to_run(run: dict[str, Any], run_id: str | None) -> bool:
    """True when this check run was produced by the workflow run ``run_id``."""
    if not run_id:
        return False
    return f"/runs/{run_id}/" in (run.get("details_url") or "")


def classify(
    check_runs: Iterable[dict[str, Any]],
    mandatory: Iterable[str] = (),
    own_run_id: str | None = None,
) -> tuple[str, list[str]]:
    """Return (state, reasons) for a set of check runs.

    ``own_run_id`` is the workflow run doing the judging; its own check run is
    dropped so the gate cannot wait on itself.
    """
    runs = [
        run
        for run in newest_per_name(check_runs)
        if not belongs_to_run(run, own_run_id)
    ]
    reasons: list[str] = []

    failed = [
        f"{run.get('name')}:{run.get('conclusion')}"
        for run in runs
        if run.get("status") == "completed"
        and run.get("conclusion") not in PASSING_CONCLUSIONS
    ]
    if failed:
        return FAILED, sorted(failed)

    pending = [
        str(run.get("name")) for run in runs if run.get("status") != "completed"
    ]
    present = {run.get("name") for run in runs}
    absent = [name for name in mandatory if name not in present]
    if pending:
        reasons.append("running: " + ", ".join(sorted(pending)))
    if absent:
        reasons.append("not reported: " + ", ".join(absent))
    if reasons:
        return PENDING, reasons
    return READY, []


def fetch_check_runs(repo: str, sha: str, token: str) -> list[dict[str, Any]]:
    url = f"https://api.github.com/repos/{repo}/commits/{sha}/check-runs?per_page=100"
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response).get("check_runs", [])


def pull_request_head(repo: str, number: int, token: str) -> str:
    url = f"https://api.github.com/repos/{repo}/pulls/{number}"
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["head"]["sha"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument(
        "--require",
        action="append",
        default=[],
        help="A check-run name that must be present and passing (repeatable).",
    )
    parser.add_argument(
        "--sha", help="Judge this commit instead of the PR head (default: PR head)."
    )
    parser.add_argument(
        "--own-run-id",
        default=os.environ.get("GITHUB_RUN_ID"),
        help="Workflow run id whose own check run must be ignored (default: GITHUB_RUN_ID).",
    )
    args = parser.parse_args()

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GH_TOKEN or GITHUB_TOKEN is required.", file=sys.stderr)
        return 3

    try:
        sha = args.sha or pull_request_head(args.repo, args.pr, token)
        runs = fetch_check_runs(args.repo, sha, token)
    except urllib.error.HTTPError as error:
        print(f"GitHub API error {error.code}: {error.reason}", file=sys.stderr)
        return 3
    except urllib.error.URLError as error:
        print(f"GitHub API unreachable: {error.reason}", file=sys.stderr)
        return 3

    state, reasons = classify(runs, args.require, args.own_run_id)
    for reason in reasons:
        print(reason, file=sys.stderr)
    print(state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
