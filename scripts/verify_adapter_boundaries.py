#!/usr/bin/env python3
"""Reject synthetic data and fake bridge state in protocol adapters."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ADAPTER_DIR = Path("src/conxian_nexus/adapters")

FORBIDDEN_PATTERNS = (
    (re.compile(r"\b_[A-Z0-9_]*DEFAULTS\b"), "synthetic defaults table"),
    (re.compile(r"hashlib\.sha256"), "SHA-256 used as an EVM selector"),
    (re.compile(r"^\s*return\s+0\s*$", re.MULTILINE), "constant-zero stub"),
    (re.compile(r"^\s*return\s+\[\]\s*$", re.MULTILINE), "empty-list stub"),
    (re.compile(r"is_active\s*=\s*True"), "declared metrics marked active"),
)


def violations(root: Path = ADAPTER_DIR) -> list[str]:
    errors: list[str] = []
    for path in sorted(root.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for pattern, reason in FORBIDDEN_PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                errors.append(f"{path}:{line}: {reason}")
    return errors


def main() -> int:
    errors = violations()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Adapter boundary guard: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
