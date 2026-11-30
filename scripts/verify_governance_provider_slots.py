#!/usr/bin/env python3
"""Validate the bounded governance provider slot registry.

Slots are a platform architecture bound (3 to 5 governance providers), not a
policy. The platform never selects a winner: a slot may only be assigned once a
governance taxonomy version is pinned and a community- or owner-recorded
selection reference exists.

Fails closed on: a malformed registry, a slot count outside the bound, a vacant
slot that carries assignment data, an assigned slot without conformance,
evidence or a recorded selection, duplicate providers, and any assignment while
no governance taxonomy version is pinned.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLOTS = ROOT / "platform" / "governance-provider-slots.json"
TAXONOMY_LOCK = ROOT / "platform" / "provider-taxonomy.lock.json"
MANIFEST_DIR = ROOT / "platform" / "provider-manifests"

MIN_ALLOWED = 3
MAX_ALLOWED = 5
STATUSES = {"vacant", "candidate", "assigned", "suspended", "retired"}
CONFORMANCE_RESULTS = {"pass", "fail"}
SLOT_ID_RE = re.compile(r"^slot-[1-9][0-9]?$")
PROVIDER_ID_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
HTTPS_RE = re.compile(r"^https://\S+$")
CAPABILITY_PREFIX = "governance."

ASSIGNMENT_FIELDS = (
    "providerId",
    "taxonomyVersion",
    "capabilityIds",
    "conformance",
    "evidence",
    "selectionEvidence",
)


def load(path: Path) -> tuple[object | None, str | None]:
    try:
        return json.loads(path.read_text("utf-8")), None
    except FileNotFoundError:
        return None, f"{path.relative_to(ROOT)} is missing"
    except json.JSONDecodeError as exc:
        return None, f"{path.relative_to(ROOT)} is not valid JSON: {exc}"


def governance_taxonomy_pinned(lock: object) -> bool:
    """A governance version is pinned only when the lock lists a usable version.

    The key is `acceptedTaxonomyVersions` — the same key `verify_provider_capabilities.py`
    reads. A missing key, an empty list, or a list of blanks all count as unpinned, so a
    malformed lock can never silently unblock a slot.
    """
    if not isinstance(lock, dict):
        return False
    providers = lock.get("providers")
    if not isinstance(providers, dict):
        return False
    entry = providers.get("governance")
    if not isinstance(entry, dict):
        return False
    accepted = entry.get("acceptedTaxonomyVersions")
    if not isinstance(accepted, list):
        return False
    return any(isinstance(version, str) and version.strip() for version in accepted)


def published_manifests() -> set[str]:
    if not MANIFEST_DIR.is_dir():
        return set()
    ids: set[str] = set()
    for path in MANIFEST_DIR.glob("*.json"):
        try:
            document = json.loads(path.read_text("utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        provider = document.get("provider") if isinstance(document, dict) else None
        if isinstance(provider, dict) and isinstance(provider.get("id"), str):
            ids.add(provider["id"])
    return ids


def validate(document: object, *, pinned: bool, manifests: set[str]) -> list[str]:
    if not isinstance(document, dict):
        return ["registry must be a JSON object"]

    reasons: list[str] = []
    if not isinstance(document.get("schemaVersion"), str):
        reasons.append("schemaVersion must be a string")

    min_slots = document.get("minSlots")
    max_slots = document.get("maxSlots")
    for name, value in (("minSlots", min_slots), ("maxSlots", max_slots)):
        if not isinstance(value, int) or isinstance(value, bool):
            reasons.append(f"{name} must be an integer")
        elif not MIN_ALLOWED <= value <= MAX_ALLOWED:
            reasons.append(f"{name} must be between {MIN_ALLOWED} and {MAX_ALLOWED}, found {value}")
    if isinstance(min_slots, int) and isinstance(max_slots, int) and min_slots > max_slots:
        reasons.append(f"minSlots {min_slots} exceeds maxSlots {max_slots}")

    model = document.get("selectionModel")
    if not isinstance(model, dict):
        reasons.append("selectionModel must be an object")
    else:
        if model.get("basis") != "community-recorded-evidence":
            reasons.append(
                "selectionModel.basis must be 'community-recorded-evidence'; the platform does not rank providers"
            )
        criteria = model.get("criteria")
        if not isinstance(criteria, list) or not criteria:
            reasons.append("selectionModel.criteria must be a non-empty array")
        else:
            for index, criterion in enumerate(criteria):
                if not isinstance(criterion, dict) or not isinstance(criterion.get("id"), str):
                    reasons.append(f"selectionModel.criteria[{index}] must be an object with an id")

    slots = document.get("slots")
    if not isinstance(slots, list):
        return reasons + ["slots must be an array"]

    limit = max_slots if isinstance(max_slots, int) and not isinstance(max_slots, bool) else MAX_ALLOWED
    if len(slots) > limit:
        reasons.append(f"{len(slots)} slots declared but maxSlots is {limit}")

    seen_ids: set[str] = set()
    seen_providers: dict[str, str] = {}

    for index, slot in enumerate(slots):
        label = f"slots[{index}]"
        if not isinstance(slot, dict):
            reasons.append(f"{label} must be an object")
            continue

        slot_id = slot.get("slotId")
        if not isinstance(slot_id, str) or not SLOT_ID_RE.match(slot_id):
            reasons.append(f"{label}.slotId must match slot-<n>")
            continue
        if slot_id in seen_ids:
            reasons.append(f"{label}.slotId {slot_id!r} is duplicated")
        seen_ids.add(slot_id)

        status = slot.get("status")
        if status not in STATUSES:
            reasons.append(f"{label}.status {status!r} must be one of {sorted(STATUSES)}")
            continue

        if status == "vacant":
            carried = [field for field in ASSIGNMENT_FIELDS if slot.get(field) not in (None, [], "")]
            if carried:
                reasons.append(f"{label} is vacant but carries assignment data: {', '.join(carried)}")
            continue

        if not pinned:
            reasons.append(
                f"{label} is {status} but no governance taxonomy version is pinned; every slot must be vacant"
            )
            continue

        provider_id = slot.get("providerId")
        if not isinstance(provider_id, str) or not PROVIDER_ID_RE.match(provider_id):
            reasons.append(f"{label}.providerId must match {PROVIDER_ID_RE.pattern}")
        else:
            if provider_id in seen_providers:
                reasons.append(
                    f"{label}.providerId {provider_id!r} already occupies {seen_providers[provider_id]}"
                )
            else:
                seen_providers[provider_id] = slot_id
            if status == "assigned" and provider_id not in manifests:
                reasons.append(
                    f"{label}.providerId {provider_id!r} has no manifest under platform/provider-manifests/"
                )

        if not isinstance(slot.get("taxonomyVersion"), str) or not slot["taxonomyVersion"].strip():
            reasons.append(f"{label}.taxonomyVersion must be a non-empty string")

        capability_ids = slot.get("capabilityIds")
        if not isinstance(capability_ids, list) or not capability_ids:
            reasons.append(f"{label}.capabilityIds must be a non-empty array")
        else:
            for capability_id in capability_ids:
                if not isinstance(capability_id, str) or not capability_id.startswith(CAPABILITY_PREFIX):
                    reasons.append(
                        f"{label}.capabilityIds entry {capability_id!r} is not in the {CAPABILITY_PREFIX} namespace"
                    )

        conformance = slot.get("conformance")
        if not isinstance(conformance, dict) or conformance.get("result") not in CONFORMANCE_RESULTS:
            reasons.append(
                f"{label}.conformance.result must be one of {sorted(CONFORMANCE_RESULTS)}"
            )
        elif status == "assigned" and conformance["result"] != "pass":
            reasons.append(f"{label} is assigned but conformance.result is {conformance['result']!r}")

        evidence = slot.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            reasons.append(f"{label}.evidence must be a non-empty array")
        else:
            for reference in evidence:
                if not isinstance(reference, str) or not HTTPS_RE.match(reference):
                    reasons.append(f"{label}.evidence entry {reference!r} must be an https URL")

        if status == "assigned":
            selection = slot.get("selectionEvidence")
            if not isinstance(selection, dict):
                reasons.append(f"{label}.selectionEvidence must be an object for an assigned slot")
            else:
                if not isinstance(selection.get("recordedBy"), str) or not selection["recordedBy"].strip():
                    reasons.append(f"{label}.selectionEvidence.recordedBy must be a non-empty string")
                reference = selection.get("reference")
                if not isinstance(reference, str) or not HTTPS_RE.match(reference):
                    reasons.append(f"{label}.selectionEvidence.reference must be an https URL")
                recorded_at = selection.get("recordedAt")
                if not isinstance(recorded_at, str):
                    reasons.append(f"{label}.selectionEvidence.recordedAt must be an ISO timestamp")
                else:
                    try:
                        datetime.fromisoformat(recorded_at.replace("Z", "+00:00"))
                    except ValueError:
                        reasons.append(f"{label}.selectionEvidence.recordedAt is not a valid timestamp")

    return reasons


def main() -> int:
    document, error = load(SLOTS)
    if error:
        print(f"governance-provider-slots: {error}", file=sys.stderr)
        return 1

    lock, lock_error = load(TAXONOMY_LOCK)
    if lock_error:
        print(f"governance-provider-slots: {lock_error}", file=sys.stderr)
        return 1

    reasons = validate(
        document,
        pinned=governance_taxonomy_pinned(lock),
        manifests=published_manifests(),
    )
    if reasons:
        print("governance-provider-slots: validation failed", file=sys.stderr)
        for reason in reasons:
            print(f"  - {reason}", file=sys.stderr)
        return 1

    slots = document.get("slots") or []
    assigned = sum(1 for slot in slots if slot.get("status") == "assigned")
    limit = document.get("maxSlots")
    print(
        f"governance-provider-slots: PASS ({len(slots)}/{limit} slots declared, "
        f"{assigned} assigned, taxonomy pinned={'yes' if governance_taxonomy_pinned(lock) else 'no'})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
