#!/usr/bin/env python3

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SERVICE_PACKAGE_JSONS = [
    REPO_ROOT / "package.json",
    REPO_ROOT / "services" / "admin-dashboard" / "package.json",
    REPO_ROOT / "services" / "admin-pulse-bos" / "package.json",
    REPO_ROOT / "services" / "elizaos-plugin-conxian" / "package.json",
]

_VERSION_RE = re.compile(r"^(\d+\.\d+\.\d+)$")


def _package_json_version(path: Path) -> str | None:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f).get("version")


def _pyproject_version(path: Path) -> str | None:
    text = path.read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    return m.group(1) if m else None


def _readme_baseline_version(path: Path) -> str | None:
    text = path.read_text(encoding="utf-8")
    m = re.search(r"Synchronized platform baseline:\s*`v(\d+\.\d+\.\d+)`", text)
    return m.group(1) if m else None


def _changelog_latest_version(path: Path) -> str | None:
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"^##\s*\[(\d+\.\d+\.\d+)\]", line.strip())
        if m:
            return m.group(1)
    return None


def main() -> int:
    failures: list[str] = []

    # 1. Check Root CHANGELOG.md exists and is non-empty
    changelog = REPO_ROOT / "CHANGELOG.md"
    if not changelog.exists() or changelog.stat().st_size == 0:
        failures.append("Root CHANGELOG.md is missing or empty.")

    # 2. Check Service Package Versions Synchronized
    versions: dict[str, str] = {}
    for p in SERVICE_PACKAGE_JSONS:
        if not p.exists():
            failures.append(f"Missing package.json file: {p.relative_to(REPO_ROOT)}")
            continue
        try:
            ver = _package_json_version(p)
            if not ver:
                failures.append(f"No version field in {p.relative_to(REPO_ROOT)}")
            else:
                versions[str(p.relative_to(REPO_ROOT))] = ver
        except Exception as e:
            failures.append(f"Error reading {p.relative_to(REPO_ROOT)}: {e}")

    # 3. Check the other release manifests agree with package.json (#1726).
    #    A tag is not read here: PR checkouts are shallow and tag absence would
    #    produce a false failure. The release workflow validates the tag.
    manifests = {
        "pyproject.toml": (_pyproject_version, REPO_ROOT / "pyproject.toml"),
        "README.md": (_readme_baseline_version, REPO_ROOT / "README.md"),
        "CHANGELOG.md": (_changelog_latest_version, REPO_ROOT / "CHANGELOG.md"),
    }
    for label, (reader, path) in manifests.items():
        if not path.exists():
            failures.append(f"Missing release manifest: {label}")
            continue
        try:
            ver = reader(path)
        except Exception as e:
            failures.append(f"Error reading {label}: {e}")
            continue
        if not ver:
            failures.append(f"Could not find a release version in {label}")
        elif not _VERSION_RE.match(ver):
            failures.append(f"{label} version is not plain x.y.z: {ver!r}")
        else:
            versions[label] = ver

    unique_versions = set(versions.values())
    if len(unique_versions) > 1:
        failures.append(f"Release versions disagree across manifests: {versions}")

    if failures:
        print("[FAIL] Release hygiene verification failed!")
        for f in failures:
            print(f"  - {f}")
        return 1

    common_ver = list(unique_versions)[0] if unique_versions else "unknown"
    print(
        "[PASS] Release hygiene verification passed. "
        f"All release manifests synchronized at v{common_ver}."
    )
    return 0

if __name__ == "__main__":
    sys.exit(main())
