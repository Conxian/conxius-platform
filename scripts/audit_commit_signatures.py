#!/usr/bin/env python3
"""Audit commit signature verification on protected branch tips.

The branch tip is the governance-relevant commit: GitHub signs merge commits,
so a verified tip proves the branch accepted a signed merge. PR head commits
pushed by automation may be unsigned; ``--all`` reports them without failing
the audit.

Exit codes: 0 = all tips verified, 1 = at least one tip is unsigned, 2 = usage
or API error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com"


def _get(url: str, token: str) -> list[dict]:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "conxian-commit-signature-audit",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"expected a commit list from {url}")
    return payload


def _rows(commits: list[dict]) -> list[dict]:
    rows = []
    for commit in commits:
        verification = (commit.get("commit") or {}).get("verification") or {}
        rows.append(
            {
                "sha": commit.get("sha"),
                "verified": bool(verification.get("verified")),
                "reason": verification.get("reason"),
                "message": ((commit.get("commit") or {}).get("message") or "").split("\n")[0],
            }
        )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"))
    parser.add_argument("--branch", action="append")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--all", action="store_true", help="also report unsigned commits below the tip")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args(argv)

    token = os.environ.get("GITHUB_TOKEN")
    if not args.repo or not token:
        print("audit-commit-signatures: --repo and GITHUB_TOKEN are required", file=sys.stderr)
        return 2

    branches = args.branch or ["dev", "staged", "main"]
    report: dict = {"repo": args.repo, "branches": {}, "ok": True}
    for branch in branches:
        url = f"{API}/repos/{args.repo}/commits?sha={branch}&per_page={args.limit}"
        try:
            rows = _rows(_get(url, token))
        except (urllib.error.URLError, ValueError, json.JSONDecodeError) as exc:
            report["branches"][branch] = {"error": str(exc)}
            report["ok"] = False
            print(f"{branch}: ERROR {exc}", file=sys.stderr)
            continue
        tip = rows[0] if rows else None
        unsigned = [row for row in rows if not row["verified"]]
        report["branches"][branch] = {
            "tip": tip,
            "unsigned_count": len(unsigned),
            "unsigned": unsigned if args.all else [],
        }
        if not tip or not tip["verified"]:
            report["ok"] = False
        tip_text = (
            f"{tip['sha'][:8]} verified={tip['verified']} reason={tip['reason']}"
            if tip
            else "no commits"
        )
        print(f"{branch}: {tip_text}")
        if args.all:
            for row in unsigned:
                print(f"  unsigned {row['sha'][:8]} {row['reason']}: {row['message'][:90]}")

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
