#!/usr/bin/env python3
"""Refuse to publish an offer artifact that disagrees with the derivation.

Customer-facing surfaces read `platform/derived-offers.json` instead of calling
this repository. A stale file therefore reaches customers as a claim the system
cannot currently prove, so the file is a gate, not a build output.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from derive_offers import derive  # noqa: E402

CATALOG = ROOT / "platform/offers.catalog.json"
REGISTRY = ROOT / "schemas/capabilities.json"
ARTIFACT = ROOT / "platform/derived-offers.json"


def fail(message: str) -> None:
    print(f"derived-offers-artifact: {message}", file=sys.stderr)
    raise SystemExit(1)


def compare(derived: dict, published: dict) -> None:
    # observedAt records when the derivation ran, not what it concluded.
    fresh = {k: v for k, v in derived.items() if k != "observedAt"}
    stored = {k: v for k, v in published.items() if k != "observedAt"}
    if fresh == stored:
        return
    published_available = sorted(
        o["id"] for o in published.get("offers", []) if o.get("availability") == "available"
    )
    fresh_available = sorted(o["id"] for o in derived["offers"] if o["availability"] == "available")
    fail(
        "platform/derived-offers.json does not match the current derivation "
        f"(published available={published_available}, current available={fresh_available}); "
        "run scripts/derive_offers.py --write"
    )


def check(derived: dict, artifact: Path) -> None:
    try:
        published = json.loads(artifact.read_text())
    except FileNotFoundError:
        fail(f"{artifact} is missing; run scripts/derive_offers.py --write")
    except json.JSONDecodeError as exc:
        fail(f"{artifact} is not valid JSON: {exc}")
    compare(derived, published)


def main() -> int:
    try:
        catalog = json.loads(CATALOG.read_text())
        registry = json.loads(REGISTRY.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read derivation inputs: {exc}")

    derived = derive(catalog, registry)
    check(derived, ARTIFACT)
    print(
        f"derived-offers-artifact: matches derivation "
        f"({derived['summary']['available']} of {derived['summary']['total']} offers available)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
