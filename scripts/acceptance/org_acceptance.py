#!/usr/bin/env python3
"""Org-wide acceptance gate.

Reads platform/acceptance-matrix.json and enforces one rule: a service may only
be reported as `proven` if a command actually ran and passed. Everything else
must carry a named blocker.

Usage:
  python3 scripts/acceptance/org_acceptance.py            # print the truth table
  python3 scripts/acceptance/org_acceptance.py --run      # execute proof commands
  python3 scripts/acceptance/org_acceptance.py --check    # CI: fail on dishonest claims

Exit codes: 0 consistent, 1 a claim is unsupported or a proof failed, 2 bad input.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "platform" / "acceptance-matrix.json"
VALID = {"proven", "failed", "unproven", "blocked", "not-serving"}


def load() -> dict:
    try:
        return json.loads(MATRIX.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot read {MATRIX}: {exc}", file=sys.stderr)
        sys.exit(2)


def validate(matrix: dict) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for svc in matrix.get("services", []):
        sid = svc.get("id")
        if not sid:
            problems.append("service without an id")
            continue
        if sid in seen:
            problems.append(f"{sid}: duplicate id")
        seen.add(sid)

        status = svc.get("status")
        if status not in VALID:
            problems.append(f"{sid}: unknown status {status!r}")
            continue

        if status == "proven":
            if not svc.get("proof"):
                problems.append(f"{sid}: marked proven without a proof command")
            if not svc.get("evidence"):
                problems.append(f"{sid}: marked proven without recorded evidence")
        elif status in {"blocked", "not-serving"}:
            if not (svc.get("blocked_by") or svc.get("evidence")):
                problems.append(f"{sid}: {status} without a named reason")
    return problems


def truth_table(matrix: dict) -> None:
    rows = matrix.get("services", [])
    width = max((len(s["id"]) for s in rows), default=10)
    print(f"{'SERVICE'.ljust(width)}  STATUS        CLAIM")
    print(f"{'-' * width}  {'-' * 12}  {'-' * 60}")
    for s in rows:
        print(f"{s['id'].ljust(width)}  {s['status'].ljust(12)}  {s.get('claim','')[:60]}")

    counts: dict[str, int] = {}
    for s in rows:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    total = len(rows)
    print()
    print(
        f"{counts.get('proven', 0)}/{total} services proven  |  "
        + "  ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    )


def run_proofs(matrix: dict) -> list[str]:
    failures: list[str] = []
    for svc in matrix.get("services", []):
        proof = svc.get("proof")
        if not proof or svc.get("status") in {"blocked", "not-serving"}:
            continue
        repo_root = Path(os.environ.get("ACCEPT_REPO_ROOT", str(ROOT.parent)))
        cwd = repo_root / svc["workdir"] if svc.get("workdir") else ROOT
        print(f"\n>>> {svc['id']}: {proof}   (cwd={cwd})")
        if not cwd.is_dir():
            failures.append(svc["id"])
            print(f"    MISSING workdir {cwd}")
            continue
        proc = subprocess.run(
            proof, shell=True, cwd=cwd, capture_output=True, text=True
        )
        for line in (proc.stdout or proc.stderr).strip().splitlines()[-3:]:
            print(f"    {line}")
        if proc.returncode != 0:
            failures.append(svc["id"])
            print(f"    FAILED (exit {proc.returncode})")
        else:
            print("    passed")
    return failures


def main(argv: list[str]) -> int:
    matrix = load()
    problems = validate(matrix)
    truth_table(matrix)

    if problems:
        print("\nUnsupported claims:")
        for p in problems:
            print(f"  - {p}")

    if "--run" in argv:
        failures = run_proofs(matrix)
        if failures:
            problems.append(f"proof failed: {', '.join(failures)}")

    if problems and ("--check" in argv or "--run" in argv):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
