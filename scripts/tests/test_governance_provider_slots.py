from __future__ import annotations

import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "verify_governance_provider_slots.py"
REGISTRY = ROOT / "platform" / "governance-provider-slots.json"

_spec = importlib.util.spec_from_file_location("verify_governance_provider_slots", SCRIPT)
assert _spec and _spec.loader
slots_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(slots_module)


def base() -> dict:
    return copy.deepcopy(json.loads(REGISTRY.read_text("utf-8")))


def assigned_slot(**overrides) -> dict:
    slot = {
        "slotId": "slot-1",
        "status": "assigned",
        "providerId": "clarity-executor-dao",
        "taxonomyVersion": "2026.11.1",
        "capabilityIds": ["governance.proposal-observe", "governance.tally-observe"],
        "conformance": {"result": "pass", "reference": "https://example.org/conformance"},
        "evidence": ["https://example.org/evidence"],
        "selectionEvidence": {
            "recordedBy": "conxian-business",
            "reference": "https://example.org/selection",
            "recordedAt": "2026-11-30T00:00:00Z",
        },
    }
    slot.update(overrides)
    return slot


class ValidateTests(unittest.TestCase):
    def check(self, document: dict, *, pinned: bool, manifests: set[str] | None = None) -> list[str]:
        return slots_module.validate(document, pinned=pinned, manifests=manifests or set())

    def test_shipped_registry_is_valid_and_vacant(self) -> None:
        document = base()
        self.assertEqual(document["slots"], [])
        self.assertEqual(self.check(document, pinned=False), [])

    def test_slot_count_below_three_is_rejected(self) -> None:
        document = base()
        document["minSlots"] = 2
        document["maxSlots"] = 2
        reasons = self.check(document, pinned=False)
        self.assertTrue(any("minSlots must be between 3 and 5" in reason for reason in reasons))

    def test_slot_count_above_five_is_rejected(self) -> None:
        document = base()
        document["maxSlots"] = 6
        reasons = self.check(document, pinned=False)
        self.assertTrue(any("maxSlots must be between 3 and 5" in reason for reason in reasons))

    def test_min_slots_above_max_slots_is_rejected(self) -> None:
        document = base()
        document["minSlots"] = 5
        document["maxSlots"] = 3
        reasons = self.check(document, pinned=False)
        self.assertTrue(any("exceeds maxSlots" in reason for reason in reasons))

    def test_declared_slots_above_max_slots_is_rejected(self) -> None:
        document = base()
        document["maxSlots"] = 3
        document["slots"] = [{"slotId": f"slot-{i}", "status": "vacant"} for i in range(1, 5)]
        reasons = self.check(document, pinned=False)
        self.assertTrue(any("slots declared but maxSlots is 3" in reason for reason in reasons))

    def test_vacant_slot_carrying_assignment_data_is_rejected(self) -> None:
        document = base()
        document["slots"] = [{"slotId": "slot-1", "status": "vacant", "providerId": "snapshot"}]
        reasons = self.check(document, pinned=False)
        self.assertTrue(any("is vacant but carries assignment data" in reason for reason in reasons))

    def test_assignment_without_pinned_taxonomy_is_rejected(self) -> None:
        document = base()
        document["slots"] = [assigned_slot()]
        reasons = self.check(document, pinned=False, manifests={"clarity-executor-dao"})
        self.assertTrue(
            any("no governance taxonomy version is pinned" in reason for reason in reasons)
        )

    def test_assigned_slot_requires_passing_conformance(self) -> None:
        document = base()
        document["slots"] = [assigned_slot(conformance={"result": "fail"})]
        reasons = self.check(document, pinned=True, manifests={"clarity-executor-dao"})
        self.assertTrue(any("conformance.result is 'fail'" in reason for reason in reasons))

    def test_assigned_slot_requires_selection_evidence(self) -> None:
        document = base()
        document["slots"] = [assigned_slot(selectionEvidence=None)]
        reasons = self.check(document, pinned=True, manifests={"clarity-executor-dao"})
        self.assertTrue(any("selectionEvidence must be an object" in reason for reason in reasons))

    def test_selection_evidence_requires_https_reference(self) -> None:
        document = base()
        document["slots"] = [
            assigned_slot(
                selectionEvidence={
                    "recordedBy": "conxian-business",
                    "reference": "not-a-url",
                    "recordedAt": "2026-11-30T00:00:00Z",
                }
            )
        ]
        reasons = self.check(document, pinned=True, manifests={"clarity-executor-dao"})
        self.assertTrue(any("reference must be an https URL" in reason for reason in reasons))

    def test_duplicate_provider_across_slots_is_rejected(self) -> None:
        document = base()
        document["slots"] = [assigned_slot(), assigned_slot(slotId="slot-2")]
        reasons = self.check(document, pinned=True, manifests={"clarity-executor-dao"})
        self.assertTrue(any("already occupies slot-1" in reason for reason in reasons))

    def test_capability_outside_governance_namespace_is_rejected(self) -> None:
        document = base()
        document["slots"] = [assigned_slot(capabilityIds=["governance.tally-observe", "payments.route"])]
        reasons = self.check(document, pinned=True, manifests={"clarity-executor-dao"})
        self.assertTrue(any("is not in the governance. namespace" in reason for reason in reasons))

    def test_assigned_provider_requires_a_published_manifest(self) -> None:
        document = base()
        document["slots"] = [assigned_slot()]
        reasons = self.check(document, pinned=True, manifests=set())
        self.assertTrue(any("has no manifest under platform/provider-manifests/" in reason for reason in reasons))

    def test_platform_must_not_rank_providers(self) -> None:
        document = base()
        document["selectionModel"]["basis"] = "platform-score"
        reasons = self.check(document, pinned=False)
        self.assertTrue(any("selectionModel.basis must be" in reason for reason in reasons))

    def test_unknown_status_is_rejected(self) -> None:
        document = base()
        document["slots"] = [{"slotId": "slot-1", "status": "winner"}]
        reasons = self.check(document, pinned=False)
        self.assertTrue(any("must be one of" in reason for reason in reasons))

    def test_happy_path_assignment_passes_once_pinned(self) -> None:
        document = base()
        document["slots"] = [assigned_slot()]
        self.assertEqual(self.check(document, pinned=True, manifests={"clarity-executor-dao"}), [])


class TaxonomyPinnedTests(unittest.TestCase):
    def test_missing_lock_is_not_pinned(self) -> None:
        self.assertFalse(slots_module.governance_taxonomy_pinned({}))

    def test_empty_accepted_versions_is_not_pinned(self) -> None:
        lock = {"providers": {"governance": {"acceptedTaxonomyVersions": []}}}
        self.assertFalse(slots_module.governance_taxonomy_pinned(lock))

    def test_accepted_version_is_pinned(self) -> None:
        lock = {"providers": {"governance": {"acceptedTaxonomyVersions": ["2026.11.1"]}}}
        self.assertTrue(slots_module.governance_taxonomy_pinned(lock))

    def test_blank_versions_are_not_pinned(self) -> None:
        lock = {"providers": {"governance": {"acceptedTaxonomyVersions": ["", "  "]}}}
        self.assertFalse(slots_module.governance_taxonomy_pinned(lock))

    def test_non_list_versions_are_not_pinned(self) -> None:
        lock = {"providers": {"governance": {"acceptedTaxonomyVersions": "2026.11.1"}}}
        self.assertFalse(slots_module.governance_taxonomy_pinned(lock))

    def test_wrong_key_name_is_not_pinned(self) -> None:
        # Guards the defect this suite originally shipped with: reading a key the lock does
        # not use makes a pinned taxonomy look unpinned forever.
        lock = {"providers": {"governance": {"acceptedVersions": ["2026.11.1"]}}}
        self.assertFalse(slots_module.governance_taxonomy_pinned(lock))

    def test_reads_the_same_lock_key_as_the_provider_capability_gate(self) -> None:
        live = json.loads(slots_module.TAXONOMY_LOCK.read_text("utf-8"))
        entry = live["providers"]["governance"]
        self.assertIn("acceptedTaxonomyVersions", entry)
        provider_gate = (ROOT / "scripts" / "verify_provider_capabilities.py").read_text("utf-8")
        self.assertIn('pinned.get("acceptedTaxonomyVersions")', provider_gate)
        self.assertFalse(slots_module.governance_taxonomy_pinned(live))

    def test_pinning_a_version_unblocks_assignment(self) -> None:
        lock = {"providers": {"governance": {"acceptedTaxonomyVersions": ["2026.11.1"]}}}
        pinned = slots_module.governance_taxonomy_pinned(lock)
        document = base()
        document["slots"] = [assigned_slot()]
        self.assertTrue(pinned)
        self.assertEqual(
            slots_module.validate(document, pinned=pinned, manifests={"clarity-executor-dao"}), []
        )


if __name__ == "__main__":
    unittest.main()
