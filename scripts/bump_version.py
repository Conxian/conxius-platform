#!/usr/bin/env python3
"""Bump package.json and pyproject.toml to a release version."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def bump_version(root: Path, version: str) -> list[str]:
    changed: list[str] = []
    package = root / "package.json"
    if package.is_file():
        data = json.loads(package.read_text(encoding="utf-8"))
        data["version"] = version
        package.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        changed.append(str(package))
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        text = pyproject.read_text(encoding="utf-8")
        updated, count = re.subn(
            r'(?m)^version\s*=\s*"[^"]+"',
            f'version = "{version}"',
            text,
            count=1,
        )
        if count == 0:
            raise SystemExit("pyproject.toml is missing a project version")
        pyproject.write_text(updated, encoding="utf-8")
        changed.append(str(pyproject))
    if not changed:
        raise SystemExit("no package.json or pyproject.toml found")
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    for path in bump_version(args.root, args.version):
        print(f"updated {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
