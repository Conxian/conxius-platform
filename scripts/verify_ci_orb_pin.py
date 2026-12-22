#!/usr/bin/env python3
"""Verify that every Conxian repository builds from the pinned conxian/ci orb.

On 2026-12-22 the same broken CircleCI job existed in six repositories and had to be
fixed five times, because each repository carried its own copy of the config. Those
copies had drifted into seven distinct variants across thirteen repositories.

The orb removes the duplication. This gate is what keeps it removed: without it, the
first repository to hand-edit its config reintroduces the drift silently.

Offline (default) it validates the pin record and the orb source. With --live it also
fetches each repository's config and compares it against the pin.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIN_PATH = ROOT / "platform" / "ci" / "circleci-orb.json"
ORG = "Conxian"
CONFIG_PATH = ".circleci/config.yml"


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)


def load_pin() -> dict:
    if not PIN_PATH.exists():
        raise SystemExit(f"ERROR: pin record not found at {PIN_PATH}")
    pin = json.loads(PIN_PATH.read_text())
    for key in ("orb", "version", "source", "exempt"):
        if key not in pin:
            raise SystemExit(f"ERROR: pin record is missing '{key}'")
    if not re.fullmatch(r"\d+\.\d+\.\d+", pin["version"]):
        raise SystemExit(
            f"ERROR: version '{pin['version']}' is not a released semver. "
            "A dev version must not be pinned; prove it first, then publish."
        )
    return pin


def check_source(pin: dict) -> list[str]:
    """The orb source must exist and must not be pinned to a dev version of itself."""
    problems = []
    source = ROOT / pin["source"]
    if not source.exists():
        problems.append(f"orb source {pin['source']} does not exist")
    else:
        text = source.read_text()
        if "version: 2.1" not in text:
            problems.append(f"{pin['source']} does not declare 'version: 2.1'")
        for job in ("lane-check", "node-verify", "node-test", "rust-test"):
            if f"\n  {job}:" not in text:
                problems.append(f"{pin['source']} is missing the '{job}' job")
    return problems


def gh(path: str) -> dict | None:
    token = os.environ.get("GITHUB_PAT") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit(
            "ERROR: --live needs GITHUB_PAT or GITHUB_TOKEN. "
            "Refusing to report a pass without checking."
        )
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "conxius-platform-ci-orb-pin",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise SystemExit(f"ERROR: GitHub API {path} returned {exc.code}")


def list_repositories() -> list[str]:
    repos = gh(f"/orgs/{ORG}/repos?per_page=100&type=all")
    if repos is None:
        raise SystemExit(f"ERROR: cannot list repositories for {ORG}")
    return sorted(r["name"] for r in repos if not r.get("archived"))


def read_config(repo: str) -> str | None:
    payload = gh(f"/repos/{ORG}/{repo}/contents/{CONFIG_PATH}")
    if payload is None:
        return None
    import base64

    return base64.b64decode(payload["content"]).decode()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true",
                        help="also check each repository against GitHub")
    args = parser.parse_args()

    pin = load_pin()
    problems = check_source(pin)

    print(f"  orb:     {pin['orb']}@{pin['version']}")
    print(f"  source:  {pin['source']}")
    print(f"  exempt:  {', '.join(sorted(pin['exempt'])) or 'none'}")

    if args.live:
        # The reference appears as an alias mapping (`conxian: conxian/ci@0.1.1`), so
        # anchor on the orb token itself rather than on the whole line.
        expected = re.compile(
            rf"\b{re.escape(pin['orb'])}@{re.escape(pin['version'])}(?![\w.-])"
        )
        any_orb = re.compile(rf"\b{re.escape(pin['orb'])}@([\w.:-]+)")
        referenced = 0
        for repo in list_repositories():
            config = read_config(repo)
            if config is None:
                if repo not in pin["exempt"]:
                    print(f"  {repo:24} no {CONFIG_PATH}")
                continue
            if repo in pin["exempt"]:
                print(f"  {repo:24} exempt")
                continue
            if expected.search(config):
                referenced += 1
                print(f"  {repo:24} ok")
                continue
            found = any_orb.search(config)
            problems.append(
                f"{repo} does not pin {pin['orb']}@{pin['version']}"
                + (f" (found {found.group(0).strip()})" if found else " (no orb reference)")
            )
            print(f"  {repo:24} DRIFT")
        print(f"  pinned and current: {referenced}")

    if problems:
        print()
        for problem in problems:
            fail(problem)
        print("\n**Result:** FAIL")
        return 1

    print("\n**Result:** PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
