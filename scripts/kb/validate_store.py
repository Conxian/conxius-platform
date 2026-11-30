#!/usr/bin/env python3
"""Validate the checked-in knowledge store artifact.

The TypeScript module in `knowledge-store.ts` owns reading and writing the
store. This gate independently validates the committed artifact, so a corrupt
store fails CI even if the writer regresses, and the lifecycle gate keeps no
Node dependency.

Fails closed on: malformed entries, key/id disagreement, dangling relationships,
and entries that assert the same claim more than once.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / ".knowledge-store.json"

CATEGORIES = {"pattern", "gap", "insight", "metric", "research"}
SOURCES = {"internal", "external", "agent", "synthesis"}


def logical_key(entry: dict) -> str:
    """Identity used to decide whether two entries assert the same claim."""
    data = entry.get("data") or {}
    if isinstance(data, dict):
        kind = data.get("type")
        if isinstance(kind, str) and kind.strip():
            return f"{entry['category']}:{kind}"
        title = data.get("title")
        if isinstance(title, str) and title.strip():
            return f"{entry['category']}:{entry['source']}:{title}"
    return f"{entry['category']}:{entry['source']}"


def validate_entry(entry: object) -> list[str]:
    if not isinstance(entry, dict):
        return ["entry must be an object"]
    reasons: list[str] = []
    if not isinstance(entry.get("id"), str) or not entry["id"].strip():
        reasons.append("missing id")
    if entry.get("category") not in CATEGORIES:
        reasons.append(f"invalid category {entry.get('category')!r} (expected one of {sorted(CATEGORIES)})")
    if entry.get("source") not in SOURCES:
        reasons.append(f"invalid source {entry.get('source')!r} (expected one of {sorted(SOURCES)})")
    confidence = entry.get("confidence")
    if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not 0 <= confidence <= 1:
        reasons.append(f"invalid confidence {confidence!r} (expected a number in [0, 1])")
    if not isinstance(entry.get("data"), dict):
        reasons.append("data must be an object")
    last_updated = entry.get("lastUpdated")
    if not isinstance(last_updated, str):
        reasons.append("invalid lastUpdated timestamp")
    else:
        try:
            datetime.fromisoformat(last_updated.replace("Z", "+00:00"))
        except ValueError:
            reasons.append("invalid lastUpdated timestamp")
    for field in ("tags", "evidence"):
        value = entry.get(field)
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            reasons.append(f"{field} must be a string array")
    return reasons


def main() -> int:
    try:
        graph = json.loads(STORE.read_text())
    except FileNotFoundError:
        print(f"knowledge-store: {STORE.name} is missing", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"knowledge-store: {STORE.name} is not valid JSON: {exc}", file=sys.stderr)
        return 1

    if not isinstance(graph, dict):
        print("knowledge-store: store must be a JSON object", file=sys.stderr)
        return 1

    raw_entries = graph.get("entries")
    if not isinstance(raw_entries, dict):
        print("knowledge-store: entries must be an object", file=sys.stderr)
        return 1

    errors: list[str] = []
    entries: dict[str, dict] = {}
    for key, value in raw_entries.items():
        reasons = validate_entry(value)
        if reasons:
            errors.append(f"{key}: {', '.join(reasons)}")
            continue
        if value["id"] != key:
            errors.append(f"{key}: entry id {value['id']!r} does not match its key")
            continue
        entries[key] = value

    relationships = graph.get("relationships") or {}
    if not isinstance(relationships, dict):
        errors.append("relationships must be an object")
        relationships = {}
    for key, targets in relationships.items():
        if not isinstance(targets, list) or any(not isinstance(item, str) for item in targets):
            errors.append(f"relationships[{key}]: must be a string array")
            continue
        for target in targets:
            if target not in entries:
                errors.append(f"relationships[{key}]: dangling reference to {target!r}")

    groups: dict[str, list[str]] = {}
    for key, entry in entries.items():
        groups.setdefault(logical_key(entry), []).append(key)
    for claim, keys in sorted(groups.items()):
        if len(keys) > 1:
            errors.append(f"conflicting entries assert {claim!r} more than once: {', '.join(keys)}")

    if not entries:
        errors.append("store contains no valid entries")

    if errors:
        print("knowledge-store: validation failed", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        if any("conflicting entries" in error for error in errors):
            print("  Resolve with: pnpm run kb:compact", file=sys.stderr)
        return 1

    by_category: dict[str, int] = {}
    for entry in entries.values():
        by_category[entry["category"]] = by_category.get(entry["category"], 0) + 1
    average = sum(entry["confidence"] for entry in entries.values()) / len(entries)
    summary = ", ".join(f"{category}={count}" for category, count in sorted(by_category.items()))
    print(f"knowledge-store: PASS ({len(entries)} entries, {summary}, avgConfidence={average:.3f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
